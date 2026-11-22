# src/routers/users.py
"""
Router Quản lý Người dùng & Phân quyền RBAC Doanh nghiệp.
Bao gồm:
- Danh sách tài khoản nhân viên (ẩn hash và envelope)
- Tạo tài khoản mới: Cưỡng chế chính sách mật khẩu, sinh Key Envelope tự động từ Master Key hiện hành
- Cập nhật thông tin & phân quyền, đồng bộ tức thì vào KDBX Root of Trust (__SYSTEM_RBAC__)
- Xóa tài khoản nhân viên an toàn
"""

import logging
from datetime import datetime
from typing import Optional, List
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from src.core.vault_session import (
    vault_session,
    require_admin,
    sync_vault_rbac
)
from src.core.security import (
    load_users,
    save_users,
    hash_password,
    validate_user_password_policy,
    wrap_vault_key
)
from src.core.config import load_security_settings

logger = logging.getLogger("PassDesk.Router.Users")
router = APIRouter(tags=["User Management"])

class UserRequest(BaseModel):
    username: str
    full_name: str
    password: Optional[str] = None
    role: str
    allowed_clients: Optional[List[str]] = ["*"]
    can_view_secrets: Optional[bool] = True
    can_edit: Optional[bool] = True
    can_manage_users: Optional[bool] = False
    must_change_password: Optional[bool] = None

class AdminResetPasswordRequest(BaseModel):
    new_password: str
    must_change_on_login: Optional[bool] = True

@router.get("/api/users")
async def list_users():
    require_admin()
    users = load_users()
    sanitized = []
    for u in users:
        u_copy = dict(u)
        u_copy["password_hash"] = "••••••••••••"
        if "key_envelope" in u_copy:
            del u_copy["key_envelope"]
        sanitized.append(u_copy)
    return sanitized

@router.post("/api/users")
async def create_user(req: UserRequest):
    require_admin()

    users = load_users()
    for u in users:
        if u["username"].lower() == req.username.strip().lower():
            raise HTTPException(status_code=400, detail="Tên người dùng này đã tồn tại")

    role_labels = {
        "admin": "Super Admin (Toàn Quyền)",
        "operator": "IT Operator (Vận Hành)",
        "readonly": "Auditor (Chỉ Xem - Ẩn Pass)"
    }

    raw_pwd = req.password or ""
    sec = load_security_settings()
    if sec.get("enforce_strong_password", True):
        is_valid, msg = validate_user_password_policy(raw_pwd)
        if not is_valid:
            raise HTTPException(status_code=400, detail=f"Chính sách bảo mật: {msg}")

    hashed_pwd = hash_password(raw_pwd)

    envelope = None
    if vault_session.master_password:
        envelope = wrap_vault_key(vault_session.master_password, raw_pwd)

    now_iso = datetime.now().isoformat()
    new_u = {
        "username": req.username.strip().lower(),
        "full_name": req.full_name.strip(),
        "password_hash": hashed_pwd,
        "key_envelope": envelope,
        "role": req.role,
        "role_label": role_labels.get(req.role, req.role),
        "allowed_clients": req.allowed_clients or ["*"],
        "can_view_secrets": req.can_view_secrets if req.role != "readonly" else False,
        "can_edit": req.can_edit if req.role != "readonly" else False,
        "can_manage_users": req.can_manage_users if req.role == "admin" else False,
        "must_change_password": True if req.must_change_password is None else req.must_change_password,
        "created_at": datetime.now().strftime("%Y-%m-%d"),
        "password_changed_at": now_iso
    }
    users.append(new_u)
    save_users(users)
    sync_vault_rbac(new_u["username"], {
        "role": new_u["role"],
        "role_label": new_u["role_label"],
        "can_view_secrets": new_u["can_view_secrets"],
        "can_edit": new_u["can_edit"],
        "can_manage_users": new_u["can_manage_users"],
        "allowed_clients": new_u["allowed_clients"]
    })
    logger.info(f"[USER] Đã tạo tài khoản mới: {new_u['username']} ({new_u['role']})")
    return {"success": True, "message": "Đã tạo tài khoản thành công với mã hóa Argon2id & Key Envelope!"}

@router.put("/api/users/{username}")
async def update_user(username: str, req: UserRequest):
    require_admin()

    role_labels = {
        "admin": "Super Admin (Toàn Quyền)",
        "operator": "IT Operator (Vận Hành)",
        "readonly": "Auditor (Chỉ Xem - Ẩn Pass)"
    }

    users = load_users()
    found = False
    for u in users:
        if u["username"].lower() == username.lower():
            u["full_name"] = req.full_name.strip()
            u["role"] = req.role
            u["role_label"] = role_labels.get(req.role, u.get("role_label", req.role))
            u["allowed_clients"] = req.allowed_clients or ["*"]
            u["can_view_secrets"] = req.can_view_secrets if req.role != "readonly" else False
            u["can_edit"] = req.can_edit if req.role != "readonly" else False
            u["can_manage_users"] = req.can_manage_users if req.role == "admin" else False
            if req.must_change_password is not None:
                u["must_change_password"] = req.must_change_password

            if req.password and req.password != "••••••••••••":
                sec = load_security_settings()
                if sec.get("enforce_strong_password", True):
                    is_valid, msg = validate_user_password_policy(req.password)
                    if not is_valid:
                        raise HTTPException(status_code=400, detail=f"Chính sách bảo mật: {msg}")
                u["password_hash"] = hash_password(req.password)
                if vault_session.master_password:
                    u["key_envelope"] = wrap_vault_key(vault_session.master_password, req.password)
                u["password_changed_at"] = datetime.now().isoformat()
            found = True
            sync_vault_rbac(u["username"], {
                "role": u["role"],
                "role_label": u.get("role_label", u["role"]),
                "can_view_secrets": u["can_view_secrets"],
                "can_edit": u["can_edit"],
                "can_manage_users": u["can_manage_users"],
                "allowed_clients": u["allowed_clients"]
            })
            break
    if not found:
        raise HTTPException(status_code=404, detail="Không tìm thấy người dùng")

    save_users(users)
    logger.info(f"[USER] Cập nhật thông tin tài khoản: {username}")
    return {"success": True, "message": "Đã cập nhật thông tin người dùng với mã hóa Argon2id!"}

@router.post("/api/users/{username}/reset-password")
async def reset_user_password(username: str, req: AdminResetPasswordRequest):
    """
    Super Admin đặt lại mật khẩu cho người dùng khi quên mật khẩu.
    Tự động mã hóa lại Key Envelope từ KDBX Master Key trong RAM và đánh dấu
    cờ bắt buộc đổi mật khẩu khi đăng nhập lần đầu (must_change_password).
    """
    require_admin()
    if not vault_session.master_password:
        raise HTTPException(status_code=500, detail="Kho CSDL đang bị khóa hoặc không có Master Key trong RAM")

    target_uname = username.strip().lower()
    users = load_users()
    target_user = None
    for u in users:
        if u.get("username", "").strip().lower() == target_uname:
            target_user = u
            break

    if not target_user:
        raise HTTPException(status_code=404, detail="Không tìm thấy người dùng cần đặt lại mật khẩu")

    raw_pwd = req.new_password.strip()
    sec = load_security_settings()
    if sec.get("enforce_strong_password", True):
        is_valid, msg = validate_user_password_policy(raw_pwd)
        if not is_valid:
            raise HTTPException(status_code=400, detail=f"Chính sách bảo mật: {msg}")

    # 1. Băm bằng Argon2id
    new_hash = hash_password(raw_pwd)

    # 2. Re-wrap envelope bằng KDBX Master Key trong RAM
    new_envelope = wrap_vault_key(vault_session.master_password, raw_pwd)
    if not new_envelope:
        raise HTTPException(status_code=500, detail="Lỗi khi tạo Key Envelope mới cho tài khoản")

    now_iso = datetime.now().isoformat()
    target_user["password_hash"] = new_hash
    target_user["key_envelope"] = new_envelope
    target_user["must_change_password"] = bool(req.must_change_on_login)
    target_user["password_changed_at"] = now_iso

    save_users(users)
    logger.info(f"[USER] Super Admin đã đặt lại mật khẩu cho '{target_uname}' (must_change={req.must_change_on_login})")
    return {
        "success": True,
        "message": f"Đã đặt lại mật khẩu thành công cho tài khoản '{target_uname}'! " + 
                   ("Nhân viên sẽ được yêu cầu đổi mật khẩu khi đăng nhập." if req.must_change_on_login else "")
    }

@router.delete("/api/users/{username}")
async def delete_user(username: str):
    require_admin()

    if username.lower() == "admin":
        raise HTTPException(status_code=400, detail="Không thể xóa tài khoản Quản trị viên tối cao (admin)")

    users = load_users()
    users = [u for u in users if u["username"].lower() != username.lower()]
    save_users(users)
    sync_vault_rbac(username, delete=True)
    logger.warning(f"[USER] Đã xóa tài khoản: {username}")
    return {"success": True, "message": "Đã xóa tài khoản"}
