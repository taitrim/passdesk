# src/routers/system.py
"""
Router Điều khiển Cửa sổ Desktop, Giao diện DWM & Nhập Dữ liệu Hàng loạt (Batch Import Excel).
Bao gồm:
- Điều khiển cửa sổ PyWebView (Thu nhỏ, Phóng to/Khôi phục, Đóng app)
- Đồng bộ Dark/Light Theme với Windows DWM API & Icon Taskbar
- Mở Windows Explorer làm nổi bật tệp (Highlight file)
- Sinh file mẫu Excel chuẩn 8 phân nhóm hạ tầng
- Preview & Nhập hàng loạt bản ghi Excel/CSV với giao dịch đơn nguyên khối (Atomic Transaction)
"""

import os
import sys
import uuid
import logging
from datetime import datetime, timezone
from typing import Optional, Dict, Any, List

from fastapi import APIRouter, HTTPException, UploadFile, File, Response
from pydantic import BaseModel

from src.core.vault_session import (
    vault_session,
    require_unlocked,
    classify_category,
    get_desktop_window
)
from src.core.config import EXE_DIR
from src.excel_manager import (
    generate_excel_template,
    parse_excel_or_csv,
    detect_category
)

logger = logging.getLogger("PassDesk.Router.System")
router = APIRouter(tags=["System Controls & Batch Import"])

class BatchImportRequest(BaseModel):
    client_uuid: Optional[str] = None
    new_client_name: Optional[str] = None
    items: List[Dict[str, Any]]
    duplicate_mode: Optional[str] = "rename"  # "rename", "overwrite", "skip"

class ParsePathRequest(BaseModel):
    file_path: str

def update_window_theme(theme: str = "dark"):
    try:
        import ctypes
        user32 = ctypes.windll.user32
        dwmapi = ctypes.windll.dwmapi

        title = "PassDesk - Quản Lý Mật Khẩu & Tài Sản Doanh Nghiệp"
        hwnd = user32.FindWindowW(None, title)
        if not hwnd:
            return False

        DWMWA_USE_IMMERSIVE_DARK_MODE_BEFORE_20H1 = 19
        DWMWA_USE_IMMERSIVE_DARK_MODE = 20
        DWMWA_CAPTION_COLOR = 35
        DWMWA_TEXT_COLOR = 36

        is_dark = (theme == "dark")
        val = ctypes.c_int(1 if is_dark else 0)

        res = dwmapi.DwmSetWindowAttribute(hwnd, DWMWA_USE_IMMERSIVE_DARK_MODE, ctypes.byref(val), ctypes.sizeof(val))
        if res != 0:
            dwmapi.DwmSetWindowAttribute(hwnd, DWMWA_USE_IMMERSIVE_DARK_MODE_BEFORE_20H1, ctypes.byref(val), ctypes.sizeof(val))

        caption_color = ctypes.c_int(0x0018110F if is_dark else 0x00F8F6F5)
        dwmapi.DwmSetWindowAttribute(hwnd, DWMWA_CAPTION_COLOR, ctypes.byref(caption_color), ctypes.sizeof(caption_color))

        text_color = ctypes.c_int(0x00FCFAF8 if is_dark else 0x0018110F)
        dwmapi.DwmSetWindowAttribute(hwnd, DWMWA_TEXT_COLOR, ctypes.byref(text_color), ctypes.sizeof(text_color))

        ico_path = os.path.join(EXE_DIR, "passdesk.ico")
        if os.path.exists(ico_path):
            hicon = user32.LoadImageW(0, os.path.abspath(ico_path), 1, 0, 0, 0x00000010 | 0x00008000)
            if hicon:
                user32.SendMessageW(hwnd, 0x0080, 0, hicon)
                user32.SendMessageW(hwnd, 0x0080, 1, hicon)
        return True
    except Exception:
        return False

@router.post("/api/system/theme")
async def set_system_theme(req: Dict[str, Any]):
    theme = req.get("theme", "dark")
    update_window_theme(theme)
    return {"status": "ok", "theme": theme}

@router.post("/api/system/window/{action}")
async def control_desktop_window(action: str):
    """Điều khiển cửa sổ desktop (minimize, maximize, close) qua pywebview."""
    win = get_desktop_window()
    if not win:
        return {"success": True, "mode": "web", "action": action}
    try:
        if action == "close":
            win.destroy()
        elif action == "minimize":
            win.minimize()
        elif action == "maximize":
            is_max = getattr(win, "_is_custom_maximized", False)
            if is_max:
                win.restore()
                win._is_custom_maximized = False
            else:
                win.maximize()
                win._is_custom_maximized = True
        return {"success": True, "action": action}
    except Exception as e:
        return {"success": False, "error": str(e)}

@router.post("/api/system/open-file-location")
async def open_file_location(req: Dict[str, str]):
    path = req.get("path", "").strip()
    if path and os.path.exists(path):
        try:
            import subprocess
            subprocess.Popen(f'explorer.exe /select,"{os.path.abspath(path)}"', shell=True)
            return {"success": True, "message": f"Đã mở vị trí tệp: {path}"}
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))
    raise HTTPException(status_code=404, detail="Đường dẫn tệp không tồn tại trên hệ thống")

# ==========================================
# BATCH IMPORT APIS (EXCEL .XLSX & CSV)
# ==========================================
@router.get("/api/import/template")
async def download_import_template():
    """Tải file Excel mẫu (.xlsx) 8 nhóm hạ tầng chuẩn macOS 27."""
    buf = generate_excel_template()
    return Response(
        content=buf.getvalue(),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Content-Disposition": 'attachment; filename="PassDesk_Import_Template.xlsx"'
        }
    )

@router.post("/api/import/save-template")
@router.get("/api/import/save-template")
async def save_template_to_downloads():
    """Tự động xuất file mẫu .xlsx trực tiếp vào thư mục Downloads của người dùng và mở thư mục chọn file."""
    import subprocess
    try:
        downloads_dir = os.path.expanduser("~/Downloads")
        os.makedirs(downloads_dir, exist_ok=True)
        filename = "PassDesk_Import_Template.xlsx"
        target_path = os.path.join(downloads_dir, filename)

        buf = generate_excel_template()
        try:
            with open(target_path, "wb") as f:
                f.write(buf.getvalue())
        except PermissionError:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"PassDesk_Import_Template_Full10Sheets_{timestamp}.xlsx"
            target_path = os.path.join(downloads_dir, filename)
            with open(target_path, "wb") as f:
                f.write(buf.getvalue())

        try:
            if sys.platform.startswith("win"):
                abs_path = os.path.abspath(target_path)
                subprocess.Popen(f'explorer /select,"{abs_path}"')
        except Exception:
            pass

        return {
            "success": True,
            "path": target_path,
            "filename": filename,
            "message": f"Đã lưu file mẫu vào Downloads: {filename} và mở thư mục thành công!"
        }
    except Exception as e:
        return {"success": False, "error": str(e)}

@router.post("/api/import/browse-file")
async def browse_file_for_import():
    """Mở hộp thoại Open File Dialog của Windows để chọn trực tiếp tệp Excel / CSV từ đĩa."""
    win = get_desktop_window()
    default_dir = os.path.expanduser("~/Downloads")
    chosen = None
    if win:
        try:
            import webview
            res = win.create_file_dialog(
                dialog_type=webview.OPEN_DIALOG,
                directory=default_dir,
                file_types=("Excel & CSV Files (*.xlsx;*.csv;*.xls)", "All Files (*.*)")
            )
            if res:
                chosen = res[0] if isinstance(res, (list, tuple)) else str(res)
        except Exception as e:
            logger.warning(f"[IMPORT] Lỗi mở file dialog webview: {e}")

    if not chosen or not os.path.exists(chosen):
        return {"success": False, "canceled": True, "message": "Chưa chọn tệp tin hoặc đã hủy"}

    try:
        with open(chosen, "rb") as f:
            content = f.read()
        filename = os.path.basename(chosen)
        items = parse_excel_or_csv(content, filename, filter_samples=True)
        if not items:
            return {"success": False, "error": "Không tìm thấy bản ghi hợp lệ nào trong tệp tin được chọn (cần có cột Tiêu đề/Tên thiết bị)"}

        sz = len(content)
        categories_breakdown = {}
        for item in items:
            cat = item.get("category_type", "network")
            categories_breakdown[cat] = categories_breakdown.get(cat, 0) + 1

        return {
            "success": True,
            "filename": filename,
            "file_path": chosen,
            "file_size": f"{sz / 1024:.1f} KB" if sz < 1024*1024 else f"{sz / (1024*1024):.2f} MB",
            "total_rows": len(items),
            "breakdown": categories_breakdown,
            "items": items
        }
    except Exception as e:
        logger.error(f"[IMPORT] Lỗi đọc tệp {chosen}: {e}")
        return {"success": False, "error": f"Lỗi đọc file: {str(e)}"}

@router.post("/api/import/parse-path")
async def parse_file_from_path(req: ParsePathRequest):
    """Phân tích tệp tin Excel/CSV theo đường dẫn cụ thể trên máy."""
    p = req.file_path.strip()
    if not os.path.exists(p):
        raise HTTPException(status_code=404, detail="Đường dẫn tệp tin không tồn tại trên hệ thống")
    try:
        with open(p, "rb") as f:
            content = f.read()
        filename = os.path.basename(p)
        items = parse_excel_or_csv(content, filename, filter_samples=True)
        if not items:
            raise HTTPException(status_code=400, detail="Không tìm thấy bản ghi hợp lệ nào trong tệp tin (cần có cột Tiêu đề/Tên thiết bị)")
        sz = len(content)
        categories_breakdown = {}
        for item in items:
            cat = item.get("category_type", "network")
            categories_breakdown[cat] = categories_breakdown.get(cat, 0) + 1

        return {
            "success": True,
            "filename": filename,
            "file_path": p,
            "file_size": f"{sz / 1024:.1f} KB" if sz < 1024*1024 else f"{sz / (1024*1024):.2f} MB",
            "total_rows": len(items),
            "breakdown": categories_breakdown,
            "items": items
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Lỗi đọc file: {str(e)}")

@router.post("/api/import/preview")
async def preview_import_file(file: UploadFile = File(...)):
    """Phân tích và xem trước nội dung file Excel / CSV tải lên qua HTTP multipart."""
    filename = file.filename or "upload.xlsx"
    if not filename.lower().endswith((".xlsx", ".csv", ".xls")):
        raise HTTPException(status_code=400, detail="Chỉ hỗ trợ file Excel (.xlsx) hoặc CSV (.csv)")

    content = await file.read()
    try:
        items = parse_excel_or_csv(content, filename, filter_samples=True)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Lỗi đọc file: {str(e)}")

    if not items:
        raise HTTPException(status_code=400, detail="Không tìm thấy bản ghi hợp lệ nào trong file (cần có cột Tiêu đề/Tên thiết bị)")

    categories_breakdown = {}
    for item in items:
        cat = item.get("category_type", "network")
        categories_breakdown[cat] = categories_breakdown.get(cat, 0) + 1

    return {
        "success": True,
        "filename": filename,
        "total_rows": len(items),
        "breakdown": categories_breakdown,
        "items": items
    }

@router.post("/api/import/execute")
async def execute_batch_import(req: BatchImportRequest):
    """Nạp dữ liệu hàng loạt vào CSDL KDBX với giao dịch đơn nguyên khối (Atomic Transaction)."""
    require_unlocked()
    if vault_session.current_user and not vault_session.current_user.get("can_edit", True):
        raise HTTPException(status_code=403, detail="Tài khoản của bạn chỉ có quyền Xem (Read-Only)")

    if not req.items or len(req.items) == 0:
        raise HTTPException(status_code=400, detail="Danh sách tài sản cần nạp đang trống")

    kp = vault_session.get_kp()
    client_group = None

    # Cách A: Người dùng yêu cầu tạo khách hàng mới ngay khi import
    if req.new_client_name and req.new_client_name.strip():
        safe_name = "KhachHang_" + req.new_client_name.strip().replace(" ", "_")
        for g in kp.root_group.subgroups:
            if g.name.lower() == safe_name.lower():
                client_group = g
                break
        if not client_group:
            client_group = kp.add_group(kp.root_group, safe_name, notes=f"Tạo tự động từ Batch Import ({datetime.now().strftime('%Y-%m-%d')})")
            kp.add_group(client_group, "01_Thiet_Bi_Mang", notes="Router, Firewall, Core Switch, Access Switch, WiFi AP")
            kp.add_group(client_group, "02_Tai_Khoan_VPN", notes="SSL-VPN, OpenVPN, WireGuard, IPsec, Tailscale, Remote Access")
            kp.add_group(client_group, "03_May_Chu_Va_Ao_Hoa", notes="Dell/HP iDRAC, VMware ESXi, Proxmox, Hyper-V")
            kp.add_group(client_group, "03_Quan_Tri_He_Thong", notes="Domain Admin, Root Linux, Cloud AWS/Azure/GCP")
            kp.add_group(client_group, "04_Co_So_Du_Lieu", notes="Oracle, MS SQL, PostgreSQL, MySQL, Redis")
            kp.add_group(client_group, "05_Dich_Vu_Va_Web_App", notes="Portal HRM, ERP, CRM, Email, VPN")
            kp.add_group(client_group, "06_Key_Ban_Quyen_Phan_Mem", notes="Windows Server, VMware CALs, Antivirus Keys")
            kp.add_group(client_group, "07_Chung_Thu_Va_Ten_Mien", notes="SSL Wildcard Certs, Domain Registrar, DNS")

    # Cách B: Dùng client_uuid đã chọn
    elif req.client_uuid and req.client_uuid.strip():
        try:
            c_uuid = uuid.UUID(req.client_uuid.strip())
            client_group = kp.find_groups(uuid=c_uuid, first=True)
        except Exception:
            pass

    # Cách C: Fallback tự động nếu chưa có
    if not client_group:
        valid_clients = [g for g in kp.root_group.subgroups if not ("template" in g.name.lower() or "recycle" in g.name.lower() or g.name.lower().startswith("canhan_"))]
        if valid_clients:
            client_group = valid_clients[0]
        else:
            client_group = kp.add_group(kp.root_group, "KhachHang_DoanhNghiep", notes="Khách hàng tạo tự động khi Import")
            kp.add_group(client_group, "01_Thiet_Bi_Mang", notes="Router, Firewall, Core Switch, Access Switch, WiFi AP")
            kp.add_group(client_group, "02_Tai_Khoan_VPN", notes="SSL-VPN, OpenVPN, WireGuard, IPsec, Tailscale, Remote Access")
            kp.add_group(client_group, "03_May_Chu_Va_Ao_Hoa", notes="Dell/HP iDRAC, VMware ESXi, Proxmox, Hyper-V")
            kp.add_group(client_group, "03_Quan_Tri_He_Thong", notes="Domain Admin, Root Linux, Cloud AWS/Azure/GCP")
            kp.add_group(client_group, "04_Co_So_Du_Lieu", notes="Oracle, MS SQL, PostgreSQL, MySQL, Redis")
            kp.add_group(client_group, "05_Dich_Vu_Va_Web_App", notes="Portal HRM, ERP, CRM, Email, VPN")
            kp.add_group(client_group, "06_Key_Ban_Quyen_Phan_Mem", notes="Windows Server, VMware CALs, Antivirus Keys")
            kp.add_group(client_group, "07_Chung_Thu_Va_Ten_Mien", notes="SSL Wildcard Certs, Domain Registrar, DNS")

    CATEGORY_GROUP_CONFIG = {
        "network": ("01_Thiet_Bi_Mang", "Router, Firewall, Core Switch, Access Switch, WiFi AP"),
        "vpn": ("02_Tai_Khoan_VPN", "SSL-VPN, OpenVPN, WireGuard, IPsec, Tailscale, Remote Access"),
        "server": ("03_May_Chu_Va_Ao_Hoa", "Dell/HP iDRAC, VMware ESXi, Proxmox, Hyper-V"),
        "admin": ("03_Quan_Tri_He_Thong", "Domain Admin, Root Linux, Cloud AWS/Azure/GCP"),
        "database": ("04_Co_So_Du_Lieu", "Oracle, MS SQL, PostgreSQL, MySQL, Redis"),
        "webapp": ("05_Dich_Vu_Va_Web_App", "Portal HRM, ERP, CRM, Email Doanh Nghiệp, Web App"),
        "license": ("06_Key_Ban_Quyen_Phan_Mem", "Windows Server, VMware CALs, Office, Antivirus Keys"),
        "certificate": ("07_Chung_Thu_Va_Ten_Mien", "SSL Wildcard Certs, Domain Registrar, DNS"),
    }

    def get_or_create_target_group(cat: str):
        # 1. Tìm theo phân loại ngữ nghĩa classify_category trước (tái sử dụng nhóm hiện có)
        for sub in client_group.subgroups:
            if classify_category(sub.name) == cat:
                return sub

        cfg = CATEGORY_GROUP_CONFIG.get(cat, ("01_Thiet_Bi_Mang", "Hạ tầng kỹ thuật"))
        target_name = cfg[0]

        # 2. Tìm chính xác theo tên nhóm
        for sub in client_group.subgroups:
            if sub.name.lower() == target_name.lower():
                return sub

        # 3. Tạo mới nếu chưa có bất kỳ nhóm nào phù hợp
        return kp.add_group(client_group, target_name, notes=cfg[1])

    imported_count = 0
    updated_count = 0
    skipped_count = 0

    group_entries_map = {}

    for item in req.items:
        raw_title = (item.get("title") or "").strip()
        if not raw_title:
            skipped_count += 1
            continue

        cat = item.get("category_type") or item.get("category") or "network"
        target_group = get_or_create_target_group(cat)

        if target_group not in group_entries_map:
            group_entries_map[target_group] = {e.title.lower(): e for e in target_group.entries if e.title}

        entries_in_group = group_entries_map[target_group]
        existing_entry = entries_in_group.get(raw_title.lower())

        final_title = raw_title
        if existing_entry:
            if req.duplicate_mode == "skip":
                skipped_count += 1
                continue
            elif req.duplicate_mode == "overwrite":
                existing_entry.username = item.get("username") or existing_entry.username or ""
                if item.get("password"):
                    existing_entry.password = item.get("password")
                if item.get("url"):
                    existing_entry.url = item.get("url")
                if item.get("notes"):
                    existing_entry.notes = item.get("notes")
                if item.get("expiry_date"):
                    try:
                        exp_date = datetime.strptime(item["expiry_date"], "%Y-%m-%d")
                        existing_entry.expiry_time = exp_date.replace(tzinfo=timezone.utc)
                    except Exception:
                        pass
                if item.get("custom_properties"):
                    for k, v in item["custom_properties"].items():
                        if k and v is not None:
                            is_protect = any(sec in k.lower() for sec in ["secret", "key", "password", "token", "private"])
                            existing_entry.set_custom_property(k, str(v), protect=is_protect)
                updated_count += 1
                continue
            else:  # "rename"
                counter = 1
                while f"{raw_title} ({counter})".lower() in entries_in_group:
                    counter += 1
                final_title = f"{raw_title} ({counter})"

        exp_time = None
        if item.get("expiry_date"):
            try:
                exp_date = datetime.strptime(item["expiry_date"], "%Y-%m-%d")
                exp_time = exp_date.replace(tzinfo=timezone.utc)
            except Exception:
                pass

        try:
            new_entry = kp.add_entry(
                destination_group=target_group,
                title=final_title,
                username=item.get("username") or "",
                password=item.get("password") or "",
                url=item.get("url") or "",
                notes=item.get("notes") or "",
                expiry_time=exp_time,
                tags=[cat]
            )
            if item.get("custom_properties"):
                for k, v in item["custom_properties"].items():
                    if k and v is not None:
                        is_protect = any(sec in k.lower() for sec in ["secret", "key", "password", "token", "private"])
                        new_entry.set_custom_property(k, str(v), protect=is_protect)

            entries_in_group[final_title.lower()] = new_entry
            imported_count += 1
        except Exception as e:
            logger.warning(f"[IMPORT] Thử lại với tên phân biệt cho '{final_title}': {e}")
            try:
                unique_title = f"{final_title} ({uuid.uuid4().hex[:4]})"
                new_entry = kp.add_entry(
                    destination_group=target_group,
                    title=unique_title,
                    username=item.get("username") or "",
                    password=item.get("password") or "",
                    url=item.get("url") or "",
                    notes=item.get("notes") or "",
                    expiry_time=exp_time,
                    tags=[cat]
                )
                if item.get("custom_properties"):
                    for k, v in item["custom_properties"].items():
                        if k and v is not None:
                            is_protect = any(sec in k.lower() for sec in ["secret", "key", "password", "token", "private"])
                            new_entry.set_custom_property(k, str(v), protect=is_protect)
                entries_in_group[unique_title.lower()] = new_entry
                imported_count += 1
            except Exception as e2:
                logger.error(f"[IMPORT] Thất bại khi thêm entry '{final_title}': {e2}")
                skipped_count += 1

    vault_session.save_kp(kp)

    return {
        "success": True,
        "imported": imported_count,
        "updated": updated_count,
        "skipped": skipped_count,
        "total": len(req.items),
        "target_client_uuid": client_group.uuid.hex,
        "target_client_name": client_group.name.replace("KhachHang_", "").replace("_", " "),
        "message": f"Đã nạp thành công {imported_count} tài sản vào nhóm khách hàng '{client_group.name.replace('KhachHang_', '').replace('_', ' ')}'!"
    }
