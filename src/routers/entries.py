# src/routers/entries.py
"""
Router Quản lý Bản ghi Tài sản Hạ tầng, Mật khẩu, Thuộc tính động & Kho Cá nhân.
Bao gồm:
- Spotlight Global Search toàn cục theo chuẩn macOS (tìm kiếm theo Host IP, User, Port, Tên, Ghi chú)
- CRUD Bản ghi (Tạo, Xem chi tiết, Cập nhật, Xóa)
- Kho tài khoản cá nhân (Personal Vault) cách ly theo từng kỹ thuật viên
"""

import uuid
import logging
from datetime import datetime, timezone
from typing import Optional, Dict, Any, List
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from src.core.vault_session import (
    vault_session,
    require_unlocked,
    classify_category,
    get_or_create_category_group,
    serialize_entry
)

logger = logging.getLogger("PassDesk.Router.Entries")
router = APIRouter(tags=["Asset & Credential Entries"])

class CreateEntryRequest(BaseModel):
    group_uuid: Optional[str] = None
    client_uuid: Optional[str] = None
    category_type: Optional[str] = None
    title: str
    username: Optional[str] = ""
    password: Optional[str] = ""
    url: Optional[str] = ""
    notes: Optional[str] = ""
    expiry_date: Optional[str] = None
    tags: Optional[List[str]] = []
    custom_properties: Optional[Dict[str, Any]] = {}

class UpdateEntryRequest(BaseModel):
    category_type: Optional[str] = None
    title: str
    username: Optional[str] = ""
    password: Optional[str] = ""
    url: Optional[str] = ""
    notes: Optional[str] = ""
    expiry_date: Optional[str] = None
    tags: Optional[List[str]] = []
    custom_properties: Optional[Dict[str, Any]] = {}

# ==========================================
# SPOTLIGHT GLOBAL SEARCH (MACOS STYLE)
# ==========================================
@router.get("/api/search")
async def global_search_entries(q: str = Query("", min_length=0)):
    require_unlocked()
    kp = vault_session.get_kp()
    query = q.strip().lower()
    if not query:
        return {"query": q, "total": 0, "results": []}

    results = []

    # 1. Search all enterprise client groups
    for client_group in kp.root_group.subgroups:
        g_name_lower = client_group.name.lower()
        if "template" in g_name_lower or "recycle" in g_name_lower or g_name_lower.startswith("canhan_") or "_personal" in g_name_lower:
            continue

        client_name = client_group.name.replace("KhachHang_", "").replace("_", " ")
        client_uuid_str = str(client_group.uuid).replace("-", "")

        for sub in client_group.subgroups:
            c_type = classify_category(sub.name, sub.notes or "")
            for entry in sub.entries:
                title = entry.title or ""
                user = entry.username or ""
                url = entry.url or ""
                notes = entry.notes or ""
                props = entry.custom_properties or {}

                in_title = query in title.lower()
                in_user = query in user.lower()
                in_url = query in url.lower()
                in_notes = query in notes.lower()
                in_client = query in client_name.lower()

                matched_prop = None
                for pk, pv in props.items():
                    if pv and (query in str(pv).lower() or query in str(pk).lower()):
                        matched_prop = f"{pk}: {pv}"
                        break

                if in_title or in_user or in_url or in_notes or in_client or matched_prop:
                    host_ip = props.get("management_ip") or props.get("server_ip") or props.get("vpn_server_host") or props.get("db_host") or url or ""
                    match_badge = ""
                    if in_title:
                        match_badge = "Tên tài sản"
                    elif in_user:
                        match_badge = f"User: {user}"
                    elif host_ip and query in host_ip.lower():
                        match_badge = f"IP/Host: {host_ip}"
                    elif matched_prop:
                        match_badge = matched_prop
                    elif in_notes:
                        match_badge = "Ghi chú"
                    elif in_client:
                        match_badge = f"Khách hàng: {client_name}"

                    results.append({
                        "uuid": str(entry.uuid).replace("-", ""),
                        "title": title,
                        "username": user,
                        "url": url,
                        "notes": notes,
                        "category": c_type,
                        "category_type": c_type,
                        "category_name": sub.name,
                        "client_name": client_name,
                        "client_uuid": client_uuid_str,
                        "host_ip": host_ip,
                        "match_badge": match_badge,
                        "is_personal": False,
                        "custom_properties": props
                    })

    # 2. Search personal vault of current user
    curr_user = vault_session.current_user.get("username", "admin") if vault_session.current_user else "admin"
    for client_group in kp.root_group.subgroups:
        if client_group.name.lower() == f"canhan_{curr_user}".lower() or client_group.name.lower() == f"{curr_user}_personal".lower():
            for sub in client_group.subgroups:
                c_type = classify_category(sub.name)
                for entry in sub.entries:
                    title = entry.title or ""
                    user = entry.username or ""
                    url = entry.url or ""
                    notes = entry.notes or ""
                    props = entry.custom_properties or {}

                    in_title = query in title.lower()
                    in_user = query in user.lower()
                    in_url = query in url.lower()
                    in_notes = query in notes.lower()

                    matched_prop = None
                    for pk, pv in props.items():
                        if pv and (query in str(pv).lower() or query in str(pk).lower()):
                            matched_prop = f"{pk}: {pv}"
                            break

                    if in_title or in_user or in_url or in_notes or matched_prop:
                        host_ip = props.get("management_ip") or props.get("server_ip") or props.get("vpn_server_host") or url or ""
                        results.append({
                            "uuid": str(entry.uuid).replace("-", ""),
                            "title": title,
                            "username": user,
                            "url": url,
                            "notes": notes,
                            "category": c_type,
                            "category_type": c_type,
                            "category_name": sub.name,
                            "client_name": "Kho Cá Nhân Của Tôi",
                            "client_uuid": "personal",
                            "host_ip": host_ip,
                            "match_badge": "Kho cá nhân",
                            "is_personal": True,
                            "custom_properties": props
                        })

    return {"query": q, "total": len(results), "results": results[:60]}

# ==========================================
# ASSET DETAIL & CRUD ENDPOINTS
# ==========================================
@router.get("/api/entries/{entry_uuid}")
async def get_entry_detail(entry_uuid: str):
    require_unlocked()
    kp = vault_session.get_kp()
    can_view = vault_session.current_user.get("can_view_secrets", True) if vault_session.current_user else True

    try:
        e_uuid = uuid.UUID(entry_uuid)
    except Exception:
        raise HTTPException(status_code=400, detail="UUID bản ghi không hợp lệ")

    entry = kp.find_entries(uuid=e_uuid, first=True)
    if not entry:
        raise HTTPException(status_code=404, detail="Không tìm thấy bản ghi")

    res = serialize_entry(entry, can_view_secrets=can_view)
    if entry.group and entry.group.parentgroup:
        res["client_name"] = entry.group.parentgroup.name.replace("KhachHang_", "").replace("CaNhan_", "Cá Nhân: ").replace("_", " ")
        res["client_uuid"] = entry.group.parentgroup.uuid.hex
    return res

@router.get("/api/personal/vault")
async def get_personal_vault():
    require_unlocked()
    kp = vault_session.get_kp()
    username = vault_session.current_user.get("username", "master") if vault_session.current_user else "master"
    safe_name = f"CaNhan_{username}"
    personal_group = None
    for g in kp.root_group.subgroups:
        if g.name.lower() == safe_name.lower():
            personal_group = g
            break

    if not personal_group:
        personal_group = kp.add_group(kp.root_group, safe_name, notes=f"Kho tài khoản & mật khẩu cá nhân của {username}")
        kp.add_group(personal_group, "01_Tai_Khoan_Email_Va_Web", notes="Email cá nhân, web app, tài khoản riêng")
        kp.add_group(personal_group, "02_Mat_Khau_Thiet_Bi", notes="Laptop, smartphone, máy trạm cá nhân")
        kp.add_group(personal_group, "03_Key_Va_Ghi_Chu_Bao_Mat", notes="Key phần mềm cá nhân, mã PIN, ghi chú riêng tư")
        vault_session.save_kp(kp)

    categories = []
    for sub in sorted(personal_group.subgroups, key=lambda x: x.name):
        entries = []
        for e in sub.entries:
            entries.append(serialize_entry(e, can_view_secrets=True))
        c_type = "webapp"
        if "thiet_bi" in sub.name.lower(): c_type = "server"
        elif "key" in sub.name.lower(): c_type = "license"
        categories.append({
            "uuid": sub.uuid.hex,
            "name": sub.name,
            "display_name": sub.name[3:].replace("_", " ") if sub.name[:2].isdigit() else sub.name.replace("_", " "),
            "type": c_type,
            "notes": sub.notes or "",
            "entries": entries
        })

    all_entries = []
    for c in categories:
        all_entries.extend(c["entries"])

    return {
        "uuid": personal_group.uuid.hex,
        "name": personal_group.name,
        "display_name": f"Kho Cá Nhân ({username})",
        "username": username,
        "notes": personal_group.notes,
        "categories": categories,
        "all_entries": all_entries,
        "counts": {
            "total": len(all_entries)
        }
    }

@router.post("/api/entries")
async def create_entry(req: CreateEntryRequest):
    require_unlocked()
    kp = vault_session.get_kp()

    target_group = None
    if req.group_uuid:
        try:
            g_uuid = uuid.UUID(req.group_uuid)
            target_group = kp.find_groups(uuid=g_uuid, first=True)
        except Exception:
            raise HTTPException(status_code=400, detail="UUID nhóm không hợp lệ")

    if req.client_uuid and req.category_type:
        try:
            c_uuid = uuid.UUID(req.client_uuid)
            client_group = kp.find_groups(uuid=c_uuid, first=True)
            if client_group:
                target_group = get_or_create_category_group(kp, client_group, req.category_type)
        except Exception:
            pass
    elif target_group and req.category_type:
        is_personal_target = "canhan_" in target_group.name.lower() or (target_group.parentgroup and "canhan_" in target_group.parentgroup.name.lower())
        if not is_personal_target and target_group.parentgroup and classify_category(target_group.name, target_group.notes or "") != req.category_type:
            target_group = get_or_create_category_group(kp, target_group.parentgroup, req.category_type)

    if not target_group:
        raise HTTPException(status_code=404, detail="Không tìm thấy nhóm mục tiêu")

    is_personal_target = "canhan_" in target_group.name.lower() or (target_group.parentgroup and "canhan_" in target_group.parentgroup.name.lower())
    if not is_personal_target and vault_session.current_user and not vault_session.current_user.get("can_edit", True):
        raise HTTPException(status_code=403, detail="Tài khoản của bạn chỉ có quyền Xem (Read-Only)")

    exp_time = None
    if req.expiry_date:
        try:
            exp_date = datetime.strptime(req.expiry_date, "%Y-%m-%d")
            exp_time = exp_date.replace(tzinfo=timezone.utc)
        except Exception:
            raise HTTPException(status_code=400, detail="Định dạng ngày hết hạn không hợp lệ (cần YYYY-MM-DD)")

    try:
        entry = kp.add_entry(
            destination_group=target_group,
            title=req.title,
            username=req.username or "",
            password=req.password or "",
            url=req.url or "",
            notes=req.notes or "",
            expiry_time=exp_time,
            tags=req.tags or []
        )
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Không thể tạo bản ghi: {str(e)}")

    if req.custom_properties:
        for k, v in req.custom_properties.items():
            if k and v is not None and str(v).strip() != "":
                is_protect = any(sec in k.lower() for sec in ["secret", "key", "password", "token", "private", "psk"])
                entry.set_custom_property(k, str(v), protect=is_protect)

    vault_session.save_kp(kp)
    return {"success": True, "entry": serialize_entry(entry)}

@router.put("/api/entries/{entry_uuid}")
async def update_entry(entry_uuid: str, req: UpdateEntryRequest):
    require_unlocked()
    kp = vault_session.get_kp()
    try:
        e_uuid = uuid.UUID(entry_uuid)
    except Exception:
        raise HTTPException(status_code=400, detail="UUID bản ghi không hợp lệ")

    entry = kp.find_entries(uuid=e_uuid, first=True)
    if not entry:
        raise HTTPException(status_code=404, detail="Không tìm thấy bản ghi")

    is_personal_entry = entry.group and ("canhan_" in entry.group.name.lower() or (entry.group.parentgroup and "canhan_" in entry.group.parentgroup.name.lower()))
    if not is_personal_entry and vault_session.current_user and not vault_session.current_user.get("can_edit", True):
        raise HTTPException(status_code=403, detail="Tài khoản của bạn chỉ có quyền Xem (Read-Only)")

    if not is_personal_entry and req.category_type and entry.group and entry.group.parentgroup:
        cur_type = classify_category(entry.group.name, entry.group.notes or "")
        if req.category_type != cur_type:
            new_group = get_or_create_category_group(kp, entry.group.parentgroup, req.category_type)
            if new_group and new_group.uuid != entry.group.uuid:
                kp.move_entry(entry, new_group)

    entry.title = req.title
    entry.username = req.username or ""
    if req.password != "••••••••••••":
        entry.password = req.password or ""
    entry.url = req.url or ""
    entry.notes = req.notes or ""

    if req.expiry_date:
        try:
            exp_date = datetime.strptime(req.expiry_date, "%Y-%m-%d")
            entry.expiry_time = exp_date.replace(tzinfo=timezone.utc)
            entry.expires = True
        except Exception:
            pass
    else:
        entry.expires = False

    existing_keys = list(entry.custom_properties.keys())
    for ek in existing_keys:
        entry.delete_custom_property(ek)

    if req.custom_properties:
        for k, v in req.custom_properties.items():
            if k and v is not None and v != "••••••••••••" and str(v).strip() != "":
                is_protect = any(sec in k.lower() for sec in ["secret", "key", "password", "token", "private", "psk"])
                entry.set_custom_property(k, str(v), protect=is_protect)

    vault_session.save_kp(kp)
    return {"success": True, "entry": serialize_entry(entry)}

@router.delete("/api/entries/{entry_uuid}")
async def delete_entry(entry_uuid: str):
    require_unlocked()
    kp = vault_session.get_kp()
    try:
        e_uuid = uuid.UUID(entry_uuid)
    except Exception:
        raise HTTPException(status_code=400, detail="UUID bản ghi không hợp lệ")

    entry = kp.find_entries(uuid=e_uuid, first=True)
    if not entry:
        raise HTTPException(status_code=404, detail="Không tìm thấy bản ghi")

    is_personal_entry = entry.group and ("canhan_" in entry.group.name.lower() or (entry.group.parentgroup and "canhan_" in entry.group.parentgroup.name.lower()))
    if not is_personal_entry and vault_session.current_user and not vault_session.current_user.get("can_edit", True):
        raise HTTPException(status_code=403, detail="Tài khoản của bạn chỉ có quyền Xem (Read-Only)")

    kp.delete_entry(entry)
    vault_session.save_kp(kp)
    return {"success": True, "message": "Đã xóa bản ghi thành công"}
