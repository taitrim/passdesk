# src/routers/vault.py
"""
Router Quản lý Kho CSDL KDBX, Vòng đời Mã hóa, Bản sao lưu & Khôi phục Thảm họa.
Bao gồm:
- Mở hộp thoại chọn vị trí lưu snapshot hoặc vị trí tệp khôi phục bất kỳ (Native File Dialogs)
- Khôi phục CSDL từ tệp snapshot hoặc đường dẫn tùy chọn từ ổ đĩa/USB/LAN
- Chức năng ĐỔI MẬT KHẨU MASTER KEY CSDL (AES-256 Root of Trust) kèm tự động Re-wrap Envelope
- Sao lưu tức thì & Tự động mở thư mục Explorer
- Cấu hình Bảo mật & Chống Ransomware
"""

import os
import json
import shutil
import secrets
import logging
from datetime import datetime
from typing import Optional, Dict, Any, List

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from pykeepass import create_database, PyKeePass

from src.core.config import (
    EXE_DIR,
    BACKUP_DIR,
    load_security_settings,
    save_security_settings,
    load_vault_config,
    save_vault_config,
    ensure_pykeepass_blank_database
)
from src.core.vault_session import (
    vault_session,
    require_admin,
    require_unlocked,
    get_desktop_window
)
from src.core.security import (
    calculate_entropy,
    validate_user_password_policy,
    load_users,
    save_users,
    wrap_vault_key,
    hash_password,
    check_password_expiration
)

logger = logging.getLogger("PassDesk.Router.Vault")
router = APIRouter(tags=["Vault Management"])

# ==========================================
# PYDANTIC SCHEMAS
# ==========================================
class SwitchVaultRequest(BaseModel):
    vault_path: str

class BackupVaultRequest(BaseModel):
    destination_path: Optional[str] = None
    open_folder: Optional[bool] = True

class CreateVaultRequest(BaseModel):
    vault_path: str
    master_password: str

class InitializeNewVaultRequest(BaseModel):
    vault_path: Optional[str] = ""
    master_password: str
    confirm_master_password: str
    admin_password: str
    confirm_admin_password: str
    admin_full_name: Optional[str] = "Quản Trị Viên Tối Cao"
    clean_slate: Optional[bool] = True

class SecuritySettingsRequest(BaseModel):
    auto_lock_minutes: Optional[int] = 10
    enforce_strong_password: Optional[bool] = True
    keyfile_enabled: Optional[bool] = False
    keyfile_path: Optional[str] = ""
    auto_snapshot_enabled: Optional[bool] = True
    max_snapshot_retention: Optional[int] = 30
    secondary_backup_path: Optional[str] = ""

class RestoreSnapshotRequest(BaseModel):
    filename: Optional[str] = None
    source_path: Optional[str] = None

class ChangeMasterKeyRequest(BaseModel):
    current_master_password: Optional[str] = None
    new_master_password: str
    confirm_master_password: str
    admin_login_password: Optional[str] = None
    new_keyfile_path: Optional[str] = None

class GenerateKeyfileRequest(BaseModel):
    destination_path: Optional[str] = None

# ==========================================
# VAULT LIFECYCLE APIS
# ==========================================
@router.get("/api/vault/info")
async def get_vault_info():
    """Lấy thông tin tổng quan về CSDL KDBX đang hoạt động."""
    import os
    p = vault_session.vault_path
    exists = os.path.exists(p)
    sz = os.path.getsize(p) if exists else 0
    mtime = datetime.fromtimestamp(os.path.getmtime(p)).strftime("%Y-%m-%d %H:%M:%S") if exists else None
    return {
        "vault_path": p,
        "vault_filename": os.path.basename(p),
        "exists": exists,
        "size_bytes": sz,
        "size_formatted": f"{sz / 1024:.1f} KB" if sz < 1024*1024 else f"{sz / (1024*1024):.2f} MB",
        "last_modified": mtime,
        "is_unlocked": vault_session.is_unlocked,
        "backup_directory": BACKUP_DIR
    }

@router.post("/api/vault/switch")
async def switch_vault(req: SwitchVaultRequest):
    if vault_session.is_unlocked:
        require_admin()
    p = req.vault_path.strip().strip('"').strip("'")
    if not os.path.exists(p):
        raise HTTPException(status_code=404, detail="File CSDL được chỉ định không tồn tại trên hệ thống")
    if not os.path.isfile(p):
        raise HTTPException(status_code=400, detail="Đường dẫn chỉ định không phải là một tệp CSDL hợp lệ")
    if not p.lower().endswith(".kdbx"):
        raise HTTPException(status_code=400, detail="Tệp CSDL phải có định dạng .kdbx")
    vault_session.switch_vault(p)
    save_vault_config({"vault_path": p})
    logger.info(f"[VAULT] Đã chuyển kho CSDL sang: {p}")
    return {"success": True, "message": f"Đã chuyển sang CSDL: {p}", "vault_path": p}

@router.post("/api/vault/create")
async def create_new_vault(req: CreateVaultRequest):
    require_admin()
    target_path = req.vault_path.strip()
    if os.path.exists(target_path):
        raise HTTPException(status_code=400, detail="File CSDL này đã tồn tại, vui lòng chọn tên khác")

    is_valid, reason = validate_user_password_policy(req.master_password)
    if not is_valid:
        raise HTTPException(status_code=400, detail=f"Mật khẩu Master Key không đạt chuẩn: {reason}")

    os.makedirs(os.path.dirname(os.path.abspath(target_path)), exist_ok=True)
    ensure_pykeepass_blank_database()
    kp = create_database(target_path, password=req.master_password)

    sample_client = kp.add_group(kp.root_group, "KhachHang_DoanhNghiep_Mau", notes="Khách hàng mẫu khởi tạo")
    kp.add_group(sample_client, "01_Thiet_Bi_Mang", notes="Router, Firewall, Core Switch, WiFi, Gateway")
    kp.add_group(sample_client, "02_May_Chu_Va_Ao_Hoa", notes="Dell/HP iDRAC, VMware ESXi, Proxmox, Hyper-V")
    kp.add_group(sample_client, "03_Quan_Tri_He_Thong", notes="Domain Admin, Root Linux, Cloud AWS/Azure/GCP")
    kp.add_group(sample_client, "04_Co_So_Du_Lieu", notes="Oracle, MS SQL, PostgreSQL, MySQL, Redis")
    kp.add_group(sample_client, "05_Dich_Vu_Va_Web_App", notes="Portal HRM, ERP, CRM, Email, VPN")
    kp.add_group(sample_client, "06_Key_Ban_Quyen_Phan_Mem", notes="Windows Server, VMware CALs, Antivirus Keys")
    kp.add_group(sample_client, "07_Chung_Thu_Va_Ten_Mien", notes="SSL Wildcard Certs, Domain Registrar, DNS")

    kp.save()
    vault_session.switch_vault(target_path)
    save_vault_config({"vault_path": target_path})
    return {"success": True, "message": "Đã tạo kho dữ liệu mới thành công", "vault_path": target_path}

@router.post("/api/vault/initialize-new")
async def initialize_new_vault(req: InitializeNewVaultRequest):
    """
    Khởi tạo CSDL KDBX mới hoàn toàn cho triển khai Public hoặc Doanh nghiệp mới.
    Tạo Master Key mới, tạo tài khoản Super Admin với Argon2id + AES-256-GCM Envelope,
    khởi tạo uy quyền __SYSTEM_RBAC__ bên trong KDBX và tự động đăng nhập vào CSDL mới.
    """
    # 1. Kiểm tra quyền: nếu đang mở khóa và KHÔNG phải admin thì từ chối
    if vault_session.is_unlocked:
        require_admin()

    # 2. Kiểm tra mật khẩu khớp nhau
    if req.master_password != req.confirm_master_password:
        raise HTTPException(status_code=400, detail="Mật khẩu Master Key và xác nhận không khớp nhau")

    if req.admin_password != req.confirm_admin_password:
        raise HTTPException(status_code=400, detail="Mật khẩu Super Admin và xác nhận không khớp nhau")

    # 3. Kiểm tra chính sách độ mạnh
    is_valid_master, msg_m = validate_user_password_policy(req.master_password)
    if not is_valid_master:
        raise HTTPException(status_code=400, detail=f"Mật khẩu Master Key không đạt chuẩn: {msg_m}")

    is_valid_admin, msg_a = validate_user_password_policy(req.admin_password)
    if not is_valid_admin:
        raise HTTPException(status_code=400, detail=f"Mật khẩu Super Admin không đạt chuẩn: {msg_a}")

    # 4. Xác định đường dẫn file KDBX
    raw_path = (req.vault_path or "").strip()
    if not raw_path:
        raw_path = os.path.join(EXE_DIR, "vault", f"PassDesk_Vault_{datetime.now().strftime('%Y%m%d_%H%M%S')}.kdbx")
    elif not os.path.isabs(raw_path):
        raw_path = os.path.join(EXE_DIR, "vault", raw_path)

    if not raw_path.lower().endswith(".kdbx"):
        raw_path += ".kdbx"

    target_path = os.path.abspath(raw_path)
    if os.path.exists(target_path):
        raise HTTPException(status_code=400, detail=f"Tệp CSDL đã tồn tại tại: {target_path}. Vui lòng chọn tên hoặc đường dẫn khác.")

    os.makedirs(os.path.dirname(target_path), exist_ok=True)

    # 5. Tạo file KeePass KDBX mới
    try:
        ensure_pykeepass_blank_database()
        kp = create_database(target_path, password=req.master_password)
    except Exception as e:
        logger.error(f"[INIT-VAULT] Không thể tạo CSDL KDBX: {e}")
        raise HTTPException(status_code=500, detail=f"Không thể khởi tạo tệp KDBX: {str(e)}")

    # 6. Thiết lập cấu trúc cơ bản
    if not req.clean_slate:
        sample_client = kp.add_group(kp.root_group, "KhachHang_DoanhNghiep_Mau", notes="Khách hàng mẫu khởi tạo")
        kp.add_group(sample_client, "01_Thiet_Bi_Mang", notes="Router, Firewall, Core Switch, WiFi, Gateway")
        kp.add_group(sample_client, "02_May_Chu_Va_Ao_Hoa", notes="Dell/HP iDRAC, VMware ESXi, Proxmox, Hyper-V")
        kp.add_group(sample_client, "03_Quan_Tri_He_Thong", notes="Domain Admin, Root Linux, Cloud AWS/Azure/GCP")
        kp.add_group(sample_client, "04_Co_So_Du_Lieu", notes="Oracle, MS SQL, PostgreSQL, MySQL, Redis")
        kp.add_group(sample_client, "05_Dich_Vu_Va_Web_App", notes="Portal HRM, ERP, CRM, Email, VPN")
        kp.add_group(sample_client, "06_Key_Ban_Quyen_Phan_Mem", notes="Windows Server, VMware CALs, Antivirus Keys")
        kp.add_group(sample_client, "07_Chung_Thu_Va_Ten_Mien", notes="SSL Wildcard Certs, Domain Registrar, DNS")

    # 7. Khởi tạo __SYSTEM_RBAC__ độc quyền cho admin
    initial_rbac = {
        "admin": {
            "role": "admin",
            "role_label": "Super Admin (Toàn Quyền)",
            "can_view_secrets": True,
            "can_edit": True,
            "can_manage_users": True,
            "allowed_clients": ["*"]
        }
    }
    kp.add_entry(
        destination_group=kp.root_group,
        title="__SYSTEM_RBAC__",
        username="_authority_rbac_",
        password=secrets.token_hex(32),
        notes=json.dumps(initial_rbac, ensure_ascii=False, indent=2)
    )
    kp.save()

    # 8. Tạo tài khoản Super Admin với Envelope Encryption
    admin_envelope = wrap_vault_key(req.master_password, req.admin_password)
    now_iso = datetime.now().isoformat()
    fresh_admin_user = {
        "username": "admin",
        "full_name": (req.admin_full_name or "Quản Trị Viên Tối Cao").strip(),
        "password_hash": hash_password(req.admin_password),
        "role": "admin",
        "role_label": "Super Admin (Toàn Quyền)",
        "allowed_clients": ["*"],
        "can_view_secrets": True,
        "can_edit": True,
        "can_manage_users": True,
        "created_at": datetime.now().strftime("%Y-%m-%d"),
        "password_changed_at": now_iso,
        "must_change_password": False,
        "key_envelope": admin_envelope
    }

    # Niêm phong users.json với chữ ký HMAC + DPAPI
    save_users([fresh_admin_user])

    # 9. Cập nhật cấu hình CSDL hiện hành và chuyển session
    save_vault_config({"vault_path": target_path})
    vault_session.switch_vault(target_path)

    # 10. Tự động mở khóa session với CSDL mới
    vault_session.unlock(
        master_password=req.master_password,
        user_info=fresh_admin_user,
        keyfile_path=None
    )

    logger.info(f"[INIT-VAULT] Khởi tạo thành công CSDL mới: {target_path} với Admin mới.")
    safe_user = dict(vault_session.current_user)
    if "password_hash" in safe_user:
        safe_user["password_hash"] = "••••••••••••"
    if "key_envelope" in safe_user:
        del safe_user["key_envelope"]

    return {
        "success": True,
        "message": f"Đã khởi tạo thành công CSDL mới tại: {os.path.basename(target_path)} và đăng nhập thành công!",
        "vault_path": target_path,
        "user": safe_user
    }

# ==========================================
# FILE DIALOGS (SAVE & RESTORE)
# ==========================================
@router.post("/api/vault/dialog/choose-save-path")
async def choose_backup_save_path():
    """Mở hộp thoại chọn vị trí lưu tệp sao lưu KDBX trên máy trạm Windows hoặc trả về đường dẫn gợi ý."""
    win = get_desktop_window()
    default_filename = f"Backup_Vault_{datetime.now().strftime('%Y%m%d_%H%M%S')}.kdbx"
    default_dir = os.path.expanduser("~/Downloads")
    if not os.path.exists(default_dir):
        default_dir = os.path.join(EXE_DIR, "vault", "backups")

    if win:
        try:
            import webview
            res = win.create_file_dialog(
                dialog_type=webview.SAVE_DIALOG,
                directory=default_dir,
                save_filename=default_filename,
                file_types=("KeePass KDBX (*.kdbx)", "All files (*.*)")
            )
            if res:
                chosen = res[0] if isinstance(res, (list, tuple)) else str(res)
                if chosen:
                    if not chosen.lower().endswith(".kdbx"):
                        chosen += ".kdbx"
                    return {"success": True, "path": chosen, "mode": "native_dialog"}
        except Exception as e:
            logger.warning(f"[DIALOG] Lỗi mở file dialog webview: {e}")

    suggested = os.path.abspath(os.path.join(default_dir, default_filename))
    return {"success": True, "path": suggested, "mode": "manual"}

@router.post("/api/vault/dialog/choose-restore-path")
async def choose_restore_path():
    """Mở hộp thoại chọn tệp sao lưu KDBX/BAK từ bất kỳ ổ đĩa USB, LAN hay thư mục cục bộ."""
    win = get_desktop_window()
    default_dir = os.path.expanduser("~/Downloads")
    if not os.path.exists(default_dir):
        default_dir = os.path.join(EXE_DIR, "vault", "backups")

    if win:
        try:
            import webview
            res = win.create_file_dialog(
                dialog_type=webview.OPEN_DIALOG,
                directory=default_dir,
                file_types=("KeePass Vault (*.kdbx;*.bak)", "All files (*.*)")
            )
            if res:
                chosen = res[0] if isinstance(res, (list, tuple)) else str(res)
                if chosen and os.path.exists(chosen):
                    sz = os.path.getsize(chosen)
                    return {
                        "success": True,
                        "path": chosen,
                        "filename": os.path.basename(chosen),
                        "size_formatted": f"{sz / 1024:.1f} KB" if sz < 1024*1024 else f"{sz / (1024*1024):.2f} MB",
                        "mode": "native_dialog"
                    }
        except Exception as e:
            logger.warning(f"[DIALOG] Lỗi mở file dialog open webview: {e}")

    return {
        "success": False,
        "mode": "manual",
        "message": "Vui lòng nhập đường dẫn tệp sao lưu hoặc chọn tệp từ danh sách snapshot có sẵn."
    }

@router.post("/api/vault/dialog/choose-new-vault-path")
async def choose_new_vault_path():
    """Mở hộp thoại Save File Dialog để người dùng chỉ định nơi lưu tệp CSDL KDBX mới."""
    win = get_desktop_window()
    default_filename = f"PassDesk_Vault_{datetime.now().strftime('%Y%m%d')}.kdbx"
    default_dir = os.path.join(EXE_DIR, "vault")
    if not os.path.exists(default_dir):
        os.makedirs(default_dir, exist_ok=True)

    if win:
        try:
            import webview
            res = win.create_file_dialog(
                dialog_type=webview.SAVE_DIALOG,
                directory=default_dir,
                save_filename=default_filename,
                file_types=("KeePass KDBX (*.kdbx)", "All files (*.*)")
            )
            if res:
                chosen = res[0] if isinstance(res, (list, tuple)) else str(res)
                if chosen:
                    if not chosen.lower().endswith(".kdbx"):
                        chosen += ".kdbx"
                    return {"success": True, "path": chosen, "mode": "native_dialog"}
        except Exception as e:
            logger.warning(f"[DIALOG] Lỗi mở file dialog webview: {e}")

    suggested = os.path.abspath(os.path.join(default_dir, default_filename))
    return {"success": True, "path": suggested, "mode": "manual"}

@router.post("/api/vault/dialog/choose-vault-path")
async def choose_vault_path():
    """Mở hộp thoại chọn tệp CSDL KeePass KDBX từ bất kỳ ổ đĩa, USB, mạng LAN."""
    win = get_desktop_window()
    cur_path = vault_session.vault_path
    default_dir = os.path.dirname(os.path.abspath(cur_path)) if (cur_path and os.path.exists(os.path.dirname(os.path.abspath(cur_path)))) else os.path.join(EXE_DIR, "vault")
    if not os.path.exists(default_dir):
        default_dir = os.path.expanduser("~")

    chosen = None
    if win:
        try:
            import webview
            res = win.create_file_dialog(
                dialog_type=webview.OPEN_DIALOG,
                directory=default_dir,
                file_types=("KeePass KDBX (*.kdbx)", "All files (*.*)")
            )
            if res:
                chosen = res[0] if isinstance(res, (list, tuple)) else str(res)
        except Exception as e:
            logger.warning(f"[DIALOG] Lỗi mở file dialog webview: {e}")

    if chosen and os.path.exists(chosen):
        sz = os.path.getsize(chosen)
        return {
            "success": True,
            "path": chosen,
            "filename": os.path.basename(chosen),
            "size_formatted": f"{sz / 1024:.1f} KB" if sz < 1024*1024 else f"{sz / (1024*1024):.2f} MB",
            "mode": "native_dialog"
        }

    return {"success": False, "canceled": True, "message": "Chưa chọn tệp CSDL hoặc đã hủy bỏ"}

# ==========================================
# BACKUP & RESTORE APIS
# ==========================================
@router.post("/api/vault/backup")
async def backup_vault(req: Optional[BackupVaultRequest] = None):
    require_admin()
    src = vault_session.vault_path
    if not os.path.exists(src):
        raise HTTPException(status_code=404, detail="File CSDL nguồn không tồn tại")

    target = req.destination_path.strip() if (req and req.destination_path) else ""
    if not target:
        downloads_dir = os.path.expanduser("~/Downloads")
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        target = os.path.join(downloads_dir, f"Backup_Vault_{timestamp}.kdbx")

    if not target.lower().endswith(".kdbx"):
        target += ".kdbx"

    dst = os.path.abspath(target)
    if os.path.abspath(src).lower() == dst.lower():
        raise HTTPException(status_code=400, detail="Không thể sao lưu đè lên chính tệp CSDL đang hoạt động")

    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copy2(src, dst)
    logger.info(f"[BACKUP] Đã sao lưu snapshot thành công ra tệp: {dst}")

    if req and req.open_folder:
        try:
            import subprocess
            subprocess.Popen(f'explorer.exe /select,"{dst}"', shell=True)
        except Exception as e:
            logger.warning(f"Không thể mở thư mục Explorer: {e}")

    return {
        "success": True,
        "message": f"Đã sao lưu snapshot thành công!",
        "backup_path": dst,
        "directory": os.path.dirname(dst),
        "filename": os.path.basename(dst),
        "size_kb": round(os.path.getsize(dst) / 1024, 1)
    }

@router.post("/api/security/restore_snapshot")
async def restore_snapshot(req: RestoreSnapshotRequest):
    """Khôi phục CSDL an toàn từ một snapshot trong vault/backups hoặc từ tệp tùy chọn từ bất kỳ đường dẫn nào."""
    require_admin()

    target_backup = None
    display_name = ""

    # 1. Trường hợp người dùng chọn đường dẫn tệp tùy chọn (USB, ổ mạng, thư mục Downloads...)
    if req.source_path and req.source_path.strip():
        chosen_path = os.path.abspath(req.source_path.strip())
        if not os.path.exists(chosen_path):
            raise HTTPException(status_code=404, detail=f"Không tìm thấy tệp khôi phục tại: {chosen_path}")
        target_backup = chosen_path
        display_name = os.path.basename(chosen_path)

    # 2. Trường hợp người dùng chọn từ danh sách snapshot lưu sẵn
    elif req.filename and req.filename.strip():
        fname = req.filename.strip()
        local_target = os.path.join(BACKUP_DIR, fname)
        if not os.path.exists(local_target):
            raise HTTPException(status_code=404, detail=f"Không tìm thấy snapshot '{fname}' trong thư mục sao lưu")
        target_backup = local_target
        display_name = fname
    else:
        raise HTTPException(status_code=400, detail="Vui lòng cung cấp tên snapshot hoặc đường dẫn tệp khôi phục")

    # Xác thực định dạng tệp và kích thước tệp
    if not (target_backup.lower().endswith(".kdbx") or target_backup.lower().endswith(".bak")):
        raise HTTPException(status_code=400, detail="Tệp khôi phục phải có phần mở rộng .kdbx hoặc .bak")

    if os.path.getsize(target_backup) < 512:
        raise HTTPException(status_code=400, detail="Tệp sao lưu bị rỗng hoặc dung lượng bất thường (< 512 bytes)")

    # Kiểm tra Magic Header của KeePass KDBX (0x03d9a29a hoặc 0xb54bfb67)
    try:
        with open(target_backup, "rb") as bf:
            header = bf.read(4)
            if header not in (b"\x03\xd9\xa2\x9a", b"\xb5\x4b\xfb\x67"):
                raise HTTPException(status_code=400, detail="Tệp không có định dạng hợp lệ của KeePass KDBX Database")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Không thể đọc kiểm tra tệp sao lưu: {e}")

    # Bảo vệ an toàn tuyệt đối: Tạo bản sao lưu an toàn trước khi khôi phục (Pre-Restore Snapshot)
    os.makedirs(BACKUP_DIR, exist_ok=True)
    safety_ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    safety_name = f"pre_restore_{safety_ts}.kdbx.bak"
    safety_path = os.path.join(BACKUP_DIR, safety_name)
    try:
        if os.path.exists(vault_session.vault_path):
            shutil.copy2(vault_session.vault_path, safety_path)
    except Exception as e:
        logger.warning(f"[RESTORE] Không thể tạo pre-restore backup: {e}")

    # Đè tệp khôi phục lên vault hiện tại
    try:
        shutil.copy2(target_backup, vault_session.vault_path)
        logger.warning(f"[RESTORE] Super Admin đã khôi phục CSDL từ: {target_backup}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Lỗi ghi đè CSDL khi khôi phục: {str(e)}")

    # Khóa kho ngay lập tức để người dùng xác thực lại
    vault_session.lock_vault()

    return {
        "success": True,
        "message": f"Đã khôi phục CSDL thành công từ '{display_name}'! Bản lưu an toàn dự phòng đã được tạo tại '{safety_name}'. Kho đã được khóa lại để bảo đảm an toàn. Vui lòng mở khóa lại!",
        "restored_from": target_backup,
        "safety_backup": safety_name
    }

# ==========================================
# CHANGE MASTER KEY API
# ==========================================
@router.post("/api/vault/change-master-key")
async def change_master_key(req: ChangeMasterKeyRequest):
    """Đổi Mật Khẩu Master Key CSDL KDBX (AES-256 Root of Trust) & Tự động Re-wrap Envelope."""
    require_admin()

    if not vault_session.is_unlocked:
        raise HTTPException(status_code=401, detail="Kho CSDL đang bị khóa, vui lòng mở khóa trước khi đổi mật khẩu")

    new_pwd = req.new_master_password.strip()
    confirm_pwd = req.confirm_master_password.strip()

    if new_pwd != confirm_pwd:
        raise HTTPException(status_code=400, detail="Mật khẩu Master Key mới và xác nhận mật khẩu không trùng khớp")

    is_valid, reason = validate_user_password_policy(new_pwd)
    if not is_valid:
        raise HTTPException(status_code=400, detail=f"Mật khẩu Master Key mới không đạt chuẩn an toàn: {reason}")

    # Xác thực mật khẩu cũ nếu được cung cấp
    if req.current_master_password:
        if req.current_master_password != vault_session.master_password:
            raise HTTPException(status_code=401, detail="Mật khẩu Master Key hiện tại không chính xác")

    # 1. Tạo bản sao lưu Snapshot khẩn cấp trước khi đổi Master Key
    os.makedirs(BACKUP_DIR, exist_ok=True)
    pre_ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    pre_backup = os.path.join(BACKUP_DIR, f"Pre_MasterKey_Change_{pre_ts}.kdbx.bak")
    try:
        shutil.copy2(vault_session.vault_path, pre_backup)
        logger.info(f"[MASTER-KEY] Đã tạo snapshot dự phòng trước khi đổi khóa: {pre_backup}")
    except Exception as e:
        logger.error(f"[MASTER-KEY] Lỗi tạo snapshot dự phòng: {e}")

    # 2. Thay đổi credentials trong PyKeePass
    try:
        kp = vault_session.get_kp()
        kp.password = new_pwd
        if req.new_keyfile_path is not None:
            kp.keyfile = req.new_keyfile_path.strip() or None
        kp.save()
        vault_session.master_password = new_pwd
        logger.warning("[MASTER-KEY] Super Admin đã đổi Master Key CSDL KDBX thành công!")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Lỗi cập nhật mật khẩu CSDL KeePass: {str(e)}")

    # 3. Đồng bộ lại Key Envelope trong users.json cho Admin
    re_wrapped_users = []
    users = load_users()
    admin_login_pwd = req.admin_login_password or req.current_master_password or new_pwd
    for u in users:
        if u.get("role") == "admin":
            env = wrap_vault_key(new_pwd, admin_login_pwd)
            if env:
                u["key_envelope"] = env
                re_wrapped_users.append(u.get("username"))

    if re_wrapped_users:
        save_users(users)
        logger.info(f"[ENVELOPE-REWRAP] Đã re-wrap Key Envelope mới cho Super Admin ({re_wrapped_users})")

    entropy = calculate_entropy(new_pwd)

    return {
        "success": True,
        "message": "Đã đổi Mật Khẩu Master Key CSDL thành công! Toàn bộ CSDL đã được mã hóa lại bằng khóa mới.",
        "entropy": round(entropy, 1),
        "pre_backup": os.path.basename(pre_backup),
        "rewrapped_users": re_wrapped_users
    }

@router.get("/api/vault/current-master-key")
async def get_current_master_key():
    """Lấy khóa Master Key hiện tại của kho dữ liệu (chỉ dành cho tài khoản có quyền xem bí mật)."""
    require_unlocked()
    if not vault_session.current_user or not vault_session.current_user.get("can_view_secrets", True):
        raise HTTPException(status_code=403, detail="Bạn không có quyền xem khóa Master Key")
    return {
        "success": True,
        "master_key": vault_session.master_password or ""
    }

# ==========================================
# SECURITY SETTINGS & SNAPSHOT LIST APIS
# ==========================================
@router.get("/api/security/settings")
async def get_security_settings():
    require_unlocked()
    return load_security_settings()

@router.post("/api/security/settings")
async def update_security_settings(req: SecuritySettingsRequest):
    require_admin()
    current = load_security_settings()
    current["auto_lock_minutes"] = max(0, req.auto_lock_minutes if req.auto_lock_minutes is not None else current.get("auto_lock_minutes", 10))
    current["enforce_strong_password"] = bool(req.enforce_strong_password)
    current["keyfile_enabled"] = bool(req.keyfile_enabled)
    if req.keyfile_path is not None:
        current["keyfile_path"] = req.keyfile_path.strip()
    current["auto_snapshot_enabled"] = bool(req.auto_snapshot_enabled)
    current["max_snapshot_retention"] = max(5, req.max_snapshot_retention or 30)
    if req.secondary_backup_path is not None:
        current["secondary_backup_path"] = req.secondary_backup_path.strip()

    save_security_settings(current)
    return {"success": True, "message": "Đã lưu cài đặt bảo mật và chống Ransomware thành công!", "settings": current}

@router.get("/api/security/snapshots")
async def list_security_snapshots():
    require_admin()
    os.makedirs(BACKUP_DIR, exist_ok=True)
    snapshots = []
    sec = load_security_settings()
    sec_path = sec.get("secondary_backup_path", "").strip()

    try:
        files = [f for f in os.listdir(BACKUP_DIR) if f.endswith(".kdbx.bak")]
        files.sort(key=lambda x: os.path.getmtime(os.path.join(BACKUP_DIR, x)), reverse=True)
        for f in files:
            p = os.path.join(BACKUP_DIR, f)
            sz = os.path.getsize(p)
            mtime = datetime.fromtimestamp(os.path.getmtime(p)).strftime("%Y-%m-%d %H:%M:%S")
            is_secondary = bool(sec_path and os.path.exists(os.path.join(sec_path, f)))
            snapshots.append({
                "filename": f,
                "size_bytes": sz,
                "size_formatted": f"{sz / 1024:.1f} KB" if sz < 1024*1024 else f"{sz / (1024*1024):.2f} MB",
                "created_at": mtime,
                "is_secondary_synced": is_secondary
            })
    except Exception as e:
        logger.error(f"[SNAPSHOTS] Lỗi đọc danh sách: {e}")

    return {
        "snapshots": snapshots,
        "total": len(snapshots),
        "backup_dir": BACKUP_DIR,
        "secondary_dir": sec_path if (sec_path and os.path.exists(sec_path)) else None
    }

@router.post("/api/security/generate_keyfile")
async def generate_keyfile(req: GenerateKeyfileRequest):
    require_admin()
    dest = (req.destination_path or "").strip()
    if not dest:
        os.makedirs(os.path.join(EXE_DIR, "vault"), exist_ok=True)
        dest = os.path.join(EXE_DIR, "vault", "PassDesk_Hardware_Master.key")

    os.makedirs(os.path.dirname(os.path.abspath(dest)), exist_ok=True)
    key_bytes = secrets.token_bytes(32)
    with open(dest, "wb") as f:
        f.write(key_bytes)

    return {
        "success": True,
        "keyfile_path": dest,
        "message": f"Đã sinh Keyfile 256-bit thành công tại: {dest}"
    }
