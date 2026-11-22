# src/routers/auth.py
"""
Router Xác thực, Mở khóa CSDL, Quản lý Phiên làm việc & Trình tạo Mật khẩu.
Hỗ trợ:
- Zero-Knowledge Envelope Encryption cho Kỹ thuật viên
- Mở khóa trực tiếp bằng Master Key
- Xác thực 2 lớp qua Hardware Keyfile USB
- Tạo mật khẩu ngẫu nhiên độ an toàn cao kèm tính toán Entropy
"""

import string
import secrets
import logging
from typing import Optional, Dict, Any
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from src.core.vault_session import vault_session, require_unlocked
from src.core.security import (
    load_users,
    save_users,
    verify_password,
    hash_password,
    unwrap_vault_key,
    wrap_vault_key,
    calculate_entropy,
    check_password_expiration,
    validate_user_password_policy
)
from src.core.config import load_security_settings

logger = logging.getLogger("PassDesk.Router.Auth")
router = APIRouter(tags=["Authentication"])

class UnlockRequest(BaseModel):
    # Cách 1: Đăng nhập cá nhân hóa
    username: Optional[str] = None
    user_password: Optional[str] = None
    # Cách 2: Master Password trực tiếp
    vault_password: Optional[str] = None
    # Cách 3: Keyfile bảo mật phần cứng
    keyfile_path: Optional[str] = None

class ChangeOwnPasswordRequest(BaseModel):
    current_password: str
    new_password: str
    confirm_password: str

@router.get("/api/status")
async def get_status():
    """Kiểm tra trạng thái mở khóa và phiên đăng nhập hiện tại kèm thông tin xoay vòng mật khẩu."""
    import os
    cur_user = None
    if vault_session.is_unlocked and vault_session.current_user:
        cur_user = dict(vault_session.current_user)
        # Tự động tính toán lại thời hạn mật khẩu (180 ngày)
        exp_info = check_password_expiration(cur_user)
        cur_user.update(exp_info)
        vault_session.current_user.update(exp_info)
        if "password_hash" in cur_user:
            cur_user["password_hash"] = "••••••••••••"
        if "key_envelope" in cur_user:
            del cur_user["key_envelope"]

    return {
        "is_unlocked": vault_session.is_unlocked,
        "unlocked": vault_session.is_unlocked,
        "vault_path": vault_session.vault_path,
        "vault_exists": os.path.exists(vault_session.vault_path),
        "current_user": cur_user
    }

@router.post("/api/unlock")
async def unlock_vault(req: UnlockRequest):
    # Cách 1: Đăng nhập bằng tài khoản Kỹ thuật viên cá nhân (Zero-Knowledge Envelope Encryption)
    if req.username and req.user_password:
        users = load_users()
        matched_user = None
        for u in users:
            if u["username"].lower() == req.username.strip().lower():
                if verify_password(u.get("password_hash", ""), req.user_password):
                    matched_user = u
                    # Tự động nâng cấp hash sang Argon2id nếu đang dùng hash cũ
                    if not u.get("password_hash", "").startswith("$argon2"):
                        u["password_hash"] = hash_password(req.user_password)
                        save_users(users)
                break
        if not matched_user:
            raise HTTPException(status_code=401, detail="Tên đăng nhập hoặc mật khẩu nhân viên không chính xác")

        # Giải mã KDBX Master Key từ Key Envelope của user trong RAM
        vault_key = None
        envelope = matched_user.get("key_envelope")
        if envelope:
            vault_key = unwrap_vault_key(envelope, req.user_password)

        if not vault_key and (req.vault_password or "").strip():
            vault_key = req.vault_password.strip()

        if not vault_key:
            raise HTTPException(
                status_code=403,
                detail="Tài khoản hợp lệ nhưng chưa được đồng bộ Khóa CSDL (Key Envelope). Vui lòng yêu cầu Super Admin cấp phát lại hoặc mở bằng Master Key."
            )

        # Đánh giá hạn dùng mật khẩu 180 ngày và cờ đổi mật khẩu lần đầu
        exp_info = check_password_expiration(matched_user)
        user_for_session = dict(matched_user)
        user_for_session.update(exp_info)

        success = vault_session.unlock(
            master_password=vault_key,
            user_info=user_for_session,
            keyfile_path=req.keyfile_path
        )
        if success:
            logger.info(f"[AUTH] Kỹ thuật viên '{matched_user['username']}' ({matched_user.get('role_label')}) đã mở khóa thành công.")
            safe_user = dict(vault_session.current_user)
            if "password_hash" in safe_user:
                safe_user["password_hash"] = "••••••••••••"
            if "key_envelope" in safe_user:
                del safe_user["key_envelope"]
            return {"success": True, "message": "Mở khóa kho dữ liệu thành công", "user": safe_user}
        else:
            raise HTTPException(status_code=401, detail="Mật khẩu CSDL được giải mã từ Envelope không khớp hoặc Keyfile không đúng")

    # Cách 2: Mở trực tiếp bằng Master Key (Dành cho Super Admin)
    elif req.vault_password:
        admin_info = None
        users = load_users()
        for u in users:
            if u.get("username") == "admin":
                admin_info = dict(u)
                admin_info.update(check_password_expiration(admin_info))
                break

        success = vault_session.unlock(
            master_password=req.vault_password,
            user_info=admin_info,
            keyfile_path=req.keyfile_path
        )
        if success:
            logger.info("[AUTH] Mở khóa CSDL trực tiếp bằng Master Key thành công (Super Admin).")
            safe_user = dict(vault_session.current_user)
            if "password_hash" in safe_user:
                safe_user["password_hash"] = "••••••••••••"
            if "key_envelope" in safe_user:
                del safe_user["key_envelope"]
            return {"success": True, "message": "Mở khóa kho dữ liệu thành công", "user": safe_user}
        else:
            raise HTTPException(status_code=401, detail="Mật khẩu Master Key hoặc Keyfile CSDL không chính xác")

    raise HTTPException(status_code=400, detail="Vui lòng nhập thông tin xác thực (Tài khoản nhân viên hoặc Master Key)")

@router.post("/api/user/change-password")
async def change_own_password(req: ChangeOwnPasswordRequest):
    """
    Cho phép người dùng hiện tại chủ động đổi mật khẩu cá nhân hoặc đổi mật khẩu bắt buộc
    (lần đầu đăng nhập hoặc khi hết hạn 180 ngày).
    Tự động mã hóa lại Key Envelope với KDBX Master Key trong RAM và cập nhật mốc 180 ngày mới.
    """
    require_unlocked()
    if not vault_session.current_user:
        raise HTTPException(status_code=401, detail="Phiên làm việc không xác định")

    uname = vault_session.current_user.get("username", "").strip().lower()
    users = load_users()
    target_user = None
    for u in users:
        if u.get("username", "").strip().lower() == uname:
            target_user = u
            break

    if not target_user:
        raise HTTPException(status_code=404, detail="Không tìm thấy tài khoản người dùng trong cơ sở dữ liệu")

    # 1. Xác thực mật khẩu hiện tại
    if not verify_password(target_user.get("password_hash", ""), req.current_password):
        raise HTTPException(status_code=400, detail="Mật khẩu hiện tại không chính xác")

    # 2. Kiểm tra mật khẩu mới và xác nhận
    if req.new_password != req.confirm_password:
        raise HTTPException(status_code=400, detail="Mật khẩu mới và mật khẩu xác nhận không khớp")

    if req.new_password == req.current_password:
        raise HTTPException(status_code=400, detail="Mật khẩu mới không được trùng với mật khẩu hiện tại")

    # 3. Cưỡng chế chính sách mật khẩu
    sec = load_security_settings()
    if sec.get("enforce_strong_password", True):
        is_valid, msg = validate_user_password_policy(req.new_password)
        if not is_valid:
            raise HTTPException(status_code=400, detail=f"Chính sách bảo mật: {msg}")

    # 4. Hash bằng Argon2id
    new_hash = hash_password(req.new_password)

    # 5. Re-wrap envelope với KDBX master key trong RAM
    if not vault_session.master_password:
        raise HTTPException(status_code=500, detail="Khóa CSDL không có trong RAM để niêm phong lại Envelope")

    new_envelope = wrap_vault_key(vault_session.master_password, req.new_password)
    if not new_envelope:
        raise HTTPException(status_code=500, detail="Lỗi khi mã hóa lại Key Envelope")

    # 6. Cập nhật user trong users.json
    from datetime import datetime
    now_iso = datetime.now().isoformat()
    target_user["password_hash"] = new_hash
    target_user["key_envelope"] = new_envelope
    target_user["must_change_password"] = False
    target_user["password_changed_at"] = now_iso

    save_users(users)

    # 7. Cập nhật current_user trong RAM
    exp_info = check_password_expiration(target_user)
    vault_session.current_user.update(exp_info)
    vault_session.current_user["must_change_password"] = False
    vault_session.current_user["password_expired"] = False
    vault_session.current_user["password_days_left"] = 180
    vault_session.current_user["password_warning"] = None
    vault_session.current_user["password_expiry_reason"] = None
    vault_session.current_user["password_changed_at"] = now_iso

    logger.info(f"[AUTH] Người dùng '{uname}' đã đổi mật khẩu thành công. Đã cập nhật Key Envelope và mốc 180 ngày mới.")
    safe_user = dict(vault_session.current_user)
    if "password_hash" in safe_user:
        safe_user["password_hash"] = "••••••••••••"
    if "key_envelope" in safe_user:
        del safe_user["key_envelope"]

    return {
        "success": True,
        "message": "Đã đổi mật khẩu thành công! Mật khẩu mới có hiệu lực trong 180 ngày tiếp theo.",
        "user": safe_user
    }

@router.post("/api/lock")
async def lock_vault():
    vault_session.lock_vault()
    logger.info("[AUTH] Đã khóa kho dữ liệu an toàn. RAM đã được thu hồi.")
    return {"success": True, "message": "Đã khóa kho dữ liệu an toàn"}

@router.get("/api/session")
async def get_session():
    if not vault_session.is_unlocked:
        raise HTTPException(status_code=401, detail="Kho chưa được mở khóa")
    return {"user": vault_session.current_user}

@router.get("/api/generate-password")
@router.post("/api/generate-password")
async def generate_password(length: int = 20, special: bool = True):
    chars = string.ascii_letters + string.digits
    if special:
        chars += "!@#$%^&*()-_=+[]{}|;:,.<>?"
    pwd = "".join(secrets.choice(chars) for _ in range(max(12, min(64, length))))
    entropy = calculate_entropy(pwd)
    return {"password": pwd, "entropy": round(entropy, 1)}
