# src/routers/clients.py
"""
Router Quản lý Nhóm Khách hàng Doanh nghiệp, Phân loại Hạ tầng & Bảng điều khiển (Dashboard).
Bao gồm:
- Thống kê Dashboard toàn diện (Security Health Score, 8 phân nhóm hạ tầng, cảnh báo mật khẩu yếu/hết hạn)
- Danh sách và chi tiết các Khách hàng Doanh nghiệp
- Tự động gieo 8 phân nhóm hạ tầng chuẩn hóa khi khởi tạo khách hàng mới
"""

import os
import uuid
import re
import logging
from urllib.parse import quote
from typing import Optional, Dict, Any, List
from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel

from src.core.config import load_schemas
from src.core.vault_session import (
    vault_session,
    require_unlocked,
    classify_category,
    get_or_create_category_group,
    serialize_entry,
    get_desktop_window
)
from src.excel_manager import export_client_to_book1_excel

logger = logging.getLogger("PassDesk.Router.Clients")
router = APIRouter(tags=["Client Management"])

class CreateClientRequest(BaseModel):
    name: str
    notes: Optional[str] = ""

@router.get("/api/dashboard")
async def get_dashboard():
    """Tổng hợp chỉ số an ninh hệ thống và phân bố tài sản hạ tầng."""
    require_unlocked()
    kp = vault_session.get_kp()
    can_view = vault_session.current_user.get("can_view_secrets", True) if vault_session.current_user else True

    total_clients = 0
    total_entries = 0
    stats_by_type = {
        "network": 0, "vpn": 0, "server": 0, "admin": 0, "database": 0,
        "webapp": 0, "license": 0, "certificate": 0
    }

    expired_items = []
    expiring_soon_items = []
    weak_items = []
    clients_summary = []

    for client_group in kp.root_group.subgroups:
        g_name_lower = client_group.name.lower()
        if "template" in g_name_lower or "recycle" in g_name_lower or g_name_lower.startswith("canhan_") or "_personal" in g_name_lower:
            continue
        total_clients += 1

        c_counts = {
            "network": 0, "vpn": 0, "server": 0, "admin": 0, "database": 0,
            "webapp": 0, "license": 0, "certificate": 0, "total": 0
        }
        c_weak = 0
        c_expiring = 0
        c_expired = 0

        for sub in client_group.subgroups:
            c_type = classify_category(sub.name, sub.notes or "")
            cnt = len(sub.entries)
            c_counts[c_type] = c_counts.get(c_type, 0) + cnt
            c_counts["total"] += cnt

            for entry in sub.entries:
                total_entries += 1
                e_data = serialize_entry(entry, can_view_secrets=can_view)
                client_disp = client_group.name.replace("KhachHang_", "").replace("_", " ")
                e_data["client_name"] = client_disp
                e_data["client_uuid"] = client_group.uuid.hex
                stats_by_type[c_type] = stats_by_type.get(c_type, 0) + 1

                if e_data["is_expired"]:
                    expired_items.append(e_data)
                    c_expired += 1
                elif e_data["is_expiring_soon"]:
                    expiring_soon_items.append(e_data)
                    c_expiring += 1
                if e_data["strength_level"] in ("CRITICAL", "WEAK"):
                    weak_items.append(e_data)
                    c_weak += 1

        c_health = "good"
        if c_weak > 0 or c_expired > 0:
            c_health = "danger"
        elif c_expiring > 0:
            c_health = "warning"

        clients_summary.append({
            "uuid": client_group.uuid.hex,
            "raw_name": client_group.name,
            "display_name": client_group.name.replace("KhachHang_", "").replace("_", " "),
            "notes": client_group.notes or "",
            "counts": c_counts,
            "weak_count": c_weak,
            "expiring_count": c_expiring,
            "expired_count": c_expired,
            "health_status": c_health
        })

    security_score = 100
    if total_entries > 0:
        penalty = (len(weak_items) * 15 + len(expired_items) * 10 + len(expiring_soon_items) * 4) / total_entries * 100
        security_score = max(15, min(100, int(100 - penalty)))

    return {
        "stats": {
            "total_clients": total_clients,
            "total_entries": total_entries,
            "network_count": stats_by_type.get("network", 0),
            "vpn_count": stats_by_type.get("vpn", 0),
            "server_count": stats_by_type.get("server", 0),
            "admin_count": stats_by_type["admin"],
            "database_count": stats_by_type["database"],
            "webapp_count": stats_by_type["webapp"],
            "license_count": stats_by_type["license"],
            "certificate_count": stats_by_type["certificate"],
            "expired_count": len(expired_items),
            "expiring_soon_count": len(expiring_soon_items),
            "weak_count": len(weak_items),
            "security_score": security_score
        },
        "clients_summary": clients_summary,
        "expired_items": expired_items,
        "expiring_soon_items": expiring_soon_items,
        "weak_items": weak_items
    }

@router.get("/api/clients")
async def list_clients():
    require_unlocked()
    kp = vault_session.get_kp()
    clients = []

    for g in kp.root_group.subgroups:
        if "template" in g.name.lower() or "recycle" in g.name.lower() or g.name.lower().startswith("canhan_") or "_personal" in g.name.lower():
            continue

        counts = {
            "network": 0, "vpn": 0, "server": 0, "admin": 0, "database": 0,
            "webapp": 0, "license": 0, "certificate": 0, "total": 0
        }

        for sub in g.subgroups:
            c_type = classify_category(sub.name, sub.notes or "")
            cnt = len(sub.entries)
            counts[c_type] = counts.get(c_type, 0) + cnt
            counts["total"] += cnt

        d_name = g.name.replace("KhachHang_", "").replace("_", " ")

        clients.append({
            "uuid": g.uuid.hex,
            "raw_name": g.name,
            "display_name": d_name,
            "notes": g.notes or "",
            "counts": counts
        })
    return clients

@router.post("/api/clients")
async def create_client(req: CreateClientRequest):
    require_unlocked()
    if vault_session.current_user and not vault_session.current_user.get("can_edit", True):
        raise HTTPException(status_code=403, detail="Tài khoản của bạn chỉ có quyền Xem (Read-Only)")

    kp = vault_session.get_kp()
    safe_name = "KhachHang_" + req.name.strip().replace(" ", "_")

    for g in kp.root_group.subgroups:
        if g.name.lower() == safe_name.lower():
            raise HTTPException(status_code=400, detail="Khách hàng này đã tồn tại!")

    new_client = kp.add_group(kp.root_group, safe_name, notes=req.notes)
    schemas = load_schemas()
    for skey in schemas.keys():
        get_or_create_category_group(kp, new_client, skey)

    vault_session.save_kp(kp)
    return {"success": True, "uuid": new_client.uuid.hex, "name": new_client.name}

@router.get("/api/clients/{client_uuid}")
async def get_client_details(client_uuid: str):
    require_unlocked()
    kp = vault_session.get_kp()
    can_view = vault_session.current_user.get("can_view_secrets", True) if vault_session.current_user else True
    can_edit = vault_session.current_user.get("can_edit", True) if vault_session.current_user else True

    try:
        u_obj = uuid.UUID(client_uuid)
    except Exception:
        raise HTTPException(status_code=400, detail="UUID không hợp lệ")

    client_group = kp.find_groups(uuid=u_obj, first=True)
    if not client_group:
        raise HTTPException(status_code=404, detail="Không tìm thấy khách hàng")

    schemas = load_schemas()

    # Tự động đảm bảo mỗi khách hàng đều có đủ phân nhóm VPN và các loại tài khoản mới trong Schema
    existing_types = {classify_category(s.name, s.notes or "") for s in client_group.subgroups}
    schema_added = False
    if client_group.subgroups and can_edit:
        for skey in schemas.keys():
            if skey not in existing_types and (skey == "vpn" or skey not in ("network", "server", "admin", "database", "webapp", "license", "certificate")):
                try:
                    get_or_create_category_group(kp, client_group, skey)
                    schema_added = True
                except Exception:
                    pass
    if schema_added:
        try:
            vault_session.save_kp(kp)
        except Exception:
            pass

    # Tự động phát hiện và hợp nhất các phân nhóm trùng lặp (ví dụ do lỗi import tạo nhiều '03_Quan_Tri_He_Thong')
    groups_by_name = {}
    for sub in list(client_group.subgroups):
        norm_key = sub.name.strip().lower()
        if norm_key not in groups_by_name:
            groups_by_name[norm_key] = []
        groups_by_name[norm_key].append(sub)

    needs_save = False
    for norm_key, glist in groups_by_name.items():
        if len(glist) > 1:
            primary_grp = glist[0]
            for dup_grp in glist[1:]:
                for e in list(dup_grp.entries):
                    kp.move_entry(e, primary_grp)
                    needs_save = True
                try:
                    kp.delete_group(dup_grp)
                    needs_save = True
                except Exception as ex:
                    logger.warning(f"Lỗi xóa nhóm trùng lặp: {ex}")

    if needs_save:
        vault_session.save_kp(kp)

    categories = []
    type_counts = {}
    raw_cats = []
    for sub in sorted(client_group.subgroups, key=lambda x: x.name):
        c_type = classify_category(sub.name, sub.notes or "")
        type_counts[c_type] = type_counts.get(c_type, 0) + 1
        raw_cats.append((sub, c_type))

    for sub, c_type in raw_cats:
        entries = [serialize_entry(e, can_view_secrets=can_view) for e in sub.entries]
        if c_type in schemas and schemas[c_type].get("name") and type_counts.get(c_type, 0) == 1:
            d_name = schemas[c_type]["name"]
        else:
            d_name = sub.name[3:].replace("_", " ") if sub.name[:2].isdigit() else sub.name.replace("_", " ")

        categories.append({
            "uuid": sub.uuid.hex,
            "name": sub.name,
            "display_name": d_name,
            "type": c_type,
            "notes": sub.notes or "",
            "entries": entries
        })

    return {
        "uuid": client_group.uuid.hex,
        "name": client_group.name,
        "display_name": client_group.name.replace("KhachHang_", "").replace("_", " "),
        "notes": client_group.notes or "",
        "categories": categories
    }

@router.post("/api/clients/{client_uuid}/cleanup-duplicates")
async def cleanup_client_duplicates(client_uuid: str):
    """Dọn dẹp triệt để: Gộp các phân nhóm trùng lặp và loại bỏ dữ liệu mẫu demo khỏi khách hàng."""
    require_unlocked()
    if vault_session.current_user and not vault_session.current_user.get("can_edit", True):
        raise HTTPException(status_code=403, detail="Tài khoản của bạn chỉ có quyền Xem (Read-Only)")

    kp = vault_session.get_kp()
    try:
        u_obj = uuid.UUID(client_uuid)
    except Exception:
        raise HTTPException(status_code=400, detail="UUID không hợp lệ")

    client_group = kp.find_groups(uuid=u_obj, first=True)
    if not client_group:
        raise HTTPException(status_code=404, detail="Không tìm thấy khách hàng")

    from src.excel_manager import SAMPLE_TEMPLATE_MARKERS

    merged_groups_count = 0
    removed_samples_count = 0
    removed_duplicates_count = 0

    # 1. Gộp phân nhóm trùng tên
    groups_by_name = {}
    for sub in list(client_group.subgroups):
        norm_key = sub.name.strip().lower()
        if norm_key not in groups_by_name:
            groups_by_name[norm_key] = []
        groups_by_name[norm_key].append(sub)

    for norm_key, glist in groups_by_name.items():
        if len(glist) > 1:
            primary_grp = glist[0]
            for dup_grp in glist[1:]:
                for e in list(dup_grp.entries):
                    kp.move_entry(e, primary_grp)
                try:
                    kp.delete_group(dup_grp)
                    merged_groups_count += 1
                except Exception as ex:
                    logger.warning(f"Lỗi xóa nhóm trùng: {ex}")

    # 2. Xóa các tài sản là dữ liệu mẫu placeholder demo
    for sub in client_group.subgroups:
        for entry in list(sub.entries):
            entry_text = (
                (entry.title or "") + " " +
                (entry.username or "") + " " +
                (entry.url or "") + " " +
                (entry.password or "") + " " +
                str(entry.custom_properties)
            ).lower()
            if any(marker in entry_text for marker in SAMPLE_TEMPLATE_MARKERS):
                try:
                    kp.delete_entry(entry)
                    removed_samples_count += 1
                except Exception as ex:
                    logger.warning(f"Lỗi xóa entry mẫu: {ex}")

    # 3. Dọn dẹp các tài sản bị trùng lặp (Double Entries do import nhiều lần)
    for sub in client_group.subgroups:
        seen_entries = {}
        for entry in list(sub.entries):
            base_title = re.sub(r"\s*\(\d+\)$", "", (entry.title or "").strip()).lower()
            u_norm = (entry.username or "").strip().lower()
            p_val = entry.password or ""
            url_norm = (entry.url or "").strip().lower()

            dup_key = (base_title, u_norm, p_val, url_norm)
            if dup_key in seen_entries:
                try:
                    kp.delete_entry(entry)
                    removed_duplicates_count += 1
                except Exception as ex:
                    logger.warning(f"Lỗi xóa entry trùng lặp: {ex}")
            else:
                seen_entries[dup_key] = entry

    vault_session.save_kp(kp)

    details = []
    if merged_groups_count > 0:
        details.append(f"{merged_groups_count} nhóm trùng")
    if removed_duplicates_count > 0:
        details.append(f"{removed_duplicates_count} tài sản trùng lặp (double)")
    if removed_samples_count > 0:
        details.append(f"{removed_samples_count} bản ghi mẫu demo")

    msg = f"Đã dọn dẹp thành công: loại bỏ {', '.join(details)}!" if details else "CSDL đã sạch sẽ, không phát hiện dữ liệu trùng lặp hay mẫu demo nào!"

    return {
        "success": True,
        "merged_groups": merged_groups_count,
        "removed_samples": removed_samples_count,
        "removed_duplicates": removed_duplicates_count,
        "message": msg
    }

class ExportExcelRequest(BaseModel):
    password: Optional[str] = None

@router.get("/api/clients/{client_uuid}/export-excel")
async def export_client_excel(client_uuid: str, password: Optional[str] = None):
    """Xuất file Excel hạ tầng IT của khách hàng (chuẩn mẫu Book 1), mật khẩu giải mã, tùy chọn mật khẩu bảo vệ file Excel."""
    require_unlocked()
    if vault_session.current_user and not vault_session.current_user.get("can_view_secrets", True):
        raise HTTPException(status_code=403, detail="Tài khoản của bạn không có quyền xem hoặc xuất mật khẩu")

    kp = vault_session.get_kp()
    try:
        u_obj = uuid.UUID(client_uuid)
    except Exception:
        raise HTTPException(status_code=400, detail="UUID không hợp lệ")

    client_group = kp.find_groups(uuid=u_obj, first=True)
    if not client_group:
        raise HTTPException(status_code=404, detail="Không tìm thấy khách hàng")

    raw_name = client_group.name.replace("KhachHang_", "").replace("_", " ").strip()
    safe_filename = re.sub(r'[\\/*?:"<>| ]', '_', raw_name) + "_IT_Infrastructure.xlsx"

    # Mật khẩu file Excel: ưu tiên password người dùng chỉ định, nếu password="" thì không đặt pass, nếu None thì dùng master_password
    eff_password = password if password is not None else vault_session.master_password
    if eff_password == "":
        eff_password = None

    output_bio = export_client_to_book1_excel(
        client_group_or_records=client_group,
        master_password=eff_password,
        client_name=raw_name
    )

    encoded_name = quote(safe_filename)
    return Response(
        content=output_bio.getvalue(),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Content-Disposition": f"attachment; filename=\"{safe_filename}\"; filename*=UTF-8''{encoded_name}"
        }
    )

@router.post("/api/clients/{client_uuid}/export-excel-save")
async def export_client_excel_save(client_uuid: str, req: Optional[ExportExcelRequest] = None):
    """Xuất file Excel hạ tầng IT và mở hộp thoại Lưu File (Save File Dialog) trên Desktop, tùy chọn mật khẩu bảo vệ."""
    require_unlocked()
    if vault_session.current_user and not vault_session.current_user.get("can_view_secrets", True):
        raise HTTPException(status_code=403, detail="Tài khoản của bạn không có quyền xem hoặc xuất mật khẩu")

    kp = vault_session.get_kp()
    try:
        u_obj = uuid.UUID(client_uuid)
    except Exception:
        raise HTTPException(status_code=400, detail="UUID không hợp lệ")

    client_group = kp.find_groups(uuid=u_obj, first=True)
    if not client_group:
        raise HTTPException(status_code=404, detail="Không tìm thấy khách hàng")

    raw_name = client_group.name.replace("KhachHang_", "").replace("_", " ").strip()
    clean_tag = re.sub(r'[\\/*?:"<>| ]', '_', raw_name)
    default_filename = f"{clean_tag}_IT_Infrastructure.xlsx"

    user_pwd = req.password if req else None
    if user_pwd is not None:
        eff_password = user_pwd.strip() if user_pwd.strip() else None
    else:
        eff_password = vault_session.master_password

    output_bio = export_client_to_book1_excel(
        client_group_or_records=client_group,
        master_password=eff_password,
        client_name=raw_name
    )
    file_bytes = output_bio.getvalue()

    win = get_desktop_window()
    default_dir = os.path.expanduser("~/Downloads")
    if not os.path.exists(default_dir):
        default_dir = os.path.expanduser("~")

    chosen_path = None
    if win:
        try:
            import webview
            res = win.create_file_dialog(
                dialog_type=webview.SAVE_DIALOG,
                directory=default_dir,
                save_filename=default_filename,
                file_types=("Excel Workbook (*.xlsx)", "All files (*.*)")
            )
            if res:
                chosen = res[0] if isinstance(res, (list, tuple)) else str(res)
                if chosen:
                    if not chosen.lower().endswith(".xlsx"):
                        chosen += ".xlsx"
                    chosen_path = chosen
            else:
                return {"success": False, "cancelled": True, "message": "Người dùng đã hủy lưu tệp"}
        except Exception as e:
            logger.warning(f"[DIALOG] Lỗi mở hộp thoại lưu tệp Excel: {e}")

    if not chosen_path:
        chosen_path = os.path.abspath(os.path.join(default_dir, default_filename))

    try:
        with open(chosen_path, "wb") as f:
            f.write(file_bytes)
        logger.info(f"Đã xuất tệp Excel thành công: {chosen_path}")
        return {
            "success": True,
            "saved_path": chosen_path,
            "filename": os.path.basename(chosen_path),
            "size": len(file_bytes),
            "password_used": eff_password or "",
            "message": f"Đã xuất file Excel thành công tại: {chosen_path}"
        }
    except Exception as e:
        logger.error(f"Lỗi ghi tệp Excel: {e}")
        raise HTTPException(status_code=500, detail=f"Không thể lưu tệp Excel: {str(e)}")

