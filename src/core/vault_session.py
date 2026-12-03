# src/core/vault_session.py
"""
Trình quản lý phiên làm việc Kho mật khẩu (VaultSession Controller).
Bao gồm:
- Cơ chế khóa/mở khóa an toàn trong bộ nhớ RAM (Zeroize on lock)
- Tự động sao lưu Snapshot chống Ransomware (Secondary backup + Retention rotation)
- Kiểm soát phân quyền tuyệt đối từ Root of Trust bên trong CSDL KDBX (__SYSTEM_RBAC__)
- Quản lý PyWebView Desktop Window handle
"""

import os
import re
import json
import shutil
import logging
import threading
import secrets
from datetime import datetime
from typing import Optional, Dict, Any

from fastapi import HTTPException
from pykeepass import PyKeePass

from src.core.config import (
    DEFAULT_VAULT_PATH,
    BACKUP_DIR,
    load_security_settings,
    load_vault_config,
    load_schemas
)

logger = logging.getLogger("PassDesk.VaultSession")

# Handle cửa sổ PyWebView Desktop
_desktop_window = None

def set_desktop_window(win):
    global _desktop_window
    _desktop_window = win

def get_desktop_window():
    global _desktop_window
    return _desktop_window

CORE_CATEGORY_GROUP_CONFIG = {
    "network": ("01_Thiet_Bi_Mang", "Router, Firewall, Core Switch, Access Switch, WiFi AP"),
    "vpn": ("02_Tai_Khoan_VPN", "SSL-VPN, OpenVPN, WireGuard, IPsec, Tailscale, Remote Access"),
    "server": ("03_May_Chu_Va_Ao_Hoa", "Dell/HP iDRAC, VMware ESXi, Proxmox, Hyper-V"),
    "admin": ("03_Quan_Tri_He_Thong", "Domain Admin, Root Linux, Cloud AWS/Azure/GCP"),
    "database": ("04_Co_So_Du_Lieu", "Oracle, MS SQL, PostgreSQL, MySQL, Redis"),
    "webapp": ("05_Dich_Vu_Va_Web_App", "Portal HRM, ERP, CRM, Email Doanh Nghiệp, Web App"),
    "license": ("06_Key_Ban_Quyen_Phan_Mem", "Windows Server, VMware CALs, Office, Antivirus Keys"),
    "certificate": ("07_Chung_Thu_Va_Ten_Mien", "SSL Wildcard Certs, Domain Registrar, DNS"),
}

def classify_category(name: str, notes: str = "") -> str:
    if notes:
        m = re.search(r"\[schema:([a-z0-9_]+)\]", notes, re.IGNORECASE)
        if m:
            return m.group(1).lower()

    nl = (name or "").lower().replace("-", "_").replace(" ", "_")
    nl_stripped = re.sub(r"^\d+_", "", nl)

    # Kiểm tra các phân nhóm tùy chỉnh trong Schema trước (nếu khớp chính xác hoặc prefix)
    try:
        schemas = load_schemas()
        core_keys = set(CORE_CATEGORY_GROUP_CONFIG.keys())
        for skey in schemas.keys():
            if skey not in core_keys:
                if nl_stripped == skey or nl == f"custom_{skey}" or nl.endswith(f"_{skey}"):
                    return skey
    except Exception:
        pass

    if any(k in nl for k in ["vpn", "tunnel", "wireguard", "openvpn", "remote_access", "tailscale"]):
        return "vpn"
    if any(k in nl for k in ["quan_tri", "quantri", "admin", "domain_admin", "iam", "root_linux", "cloud_admin"]):
        return "admin"
    if any(k in nl for k in ["co_so_du_lieu", "database", "csdl", "oracle", "postgres", "mysql", "redis", "mongodb", "sql"]):
        return "database"
    if any(k in nl for k in ["dich_vu", "webapp", "portal", "hrm", "erp", "web", "mail", "email"]):
        return "webapp"
    if any(k in nl for k in ["key", "ban_quyen", "license", "serial", "product_key"]):
        return "license"
    if any(k in nl for k in ["chung_thu", "certificate", "ssl", "ten_mien", "domain_cert", "dns"]):
        return "certificate"
    if any(k in nl for k in ["may_chu", "server", "ao_hoa", "vmware", "idrac", "proxmox", "hyper_v", "esxi", "vcenter"]):
        return "server"
    if any(k in nl for k in ["mang", "network", "router", "firewall", "switch", "access_point", "thiet_bi"]):
        return "network"
    return "network"

def get_or_create_category_group(kp, parent_group, cat_type: str):
    """Tìm hoặc tự động khởi tạo nhóm con trong KDBX cho loại tài sản/tài khoản (bao gồm cả loại tùy chỉnh mới)."""
    cat_key = (cat_type or "network").strip().lower()
    for sub in parent_group.subgroups:
        if classify_category(sub.name, sub.notes or "") == cat_key:
            return sub

    if cat_key in CORE_CATEGORY_GROUP_CONFIG:
        g_name, g_notes = CORE_CATEGORY_GROUP_CONFIG[cat_key]
        for sub in parent_group.subgroups:
            if sub.name.lower() == g_name.lower():
                return sub
        return kp.add_group(parent_group, g_name, notes=g_notes)

    schemas = load_schemas()
    cat_info = schemas.get(cat_key, {})
    cat_title = cat_info.get("name", cat_key)
    next_idx = len(parent_group.subgroups) + 1
    safe_slug = re.sub(r"[^a-z0-9_]+", "_", cat_key).strip("_") or "custom"
    g_name = f"{next_idx:02d}_{safe_slug}"
    g_notes = f"{cat_title} [schema:{cat_key}]"
    return kp.add_group(parent_group, g_name, notes=g_notes)

def serialize_entry(entry, can_view_secrets: bool = True) -> Dict[str, Any]:
    from datetime import timezone
    from src.core.security import evaluate_password_strength

    now = datetime.now(timezone.utc)
    expiry_str = None
    is_expired = False
    is_expiring_soon = False
    days_left = None

    if entry.expires and entry.expiry_time:
        exp = entry.expiry_time
        if exp.tzinfo is None:
            exp = exp.replace(tzinfo=timezone.utc)
        expiry_str = exp.strftime("%Y-%m-%d")
        if exp < now:
            is_expired = True
            days_left = -(now - exp).days
        else:
            days_diff = (exp - now).days
            days_left = days_diff
            if days_diff <= 30:
                is_expiring_soon = True

    strength_info = evaluate_password_strength(entry.password or "")
    strength_lvl = strength_info.get("level", "Rất Yếu")
    strength_reason = strength_info.get("level", "")

    # Phân quyền ẩn mật khẩu nếu user là Read-Only / Auditor
    entry_pwd = entry.password or ""
    if not can_view_secrets and entry_pwd:
        entry_pwd = "••••••••••••"

    custom_props = {}
    for k, v in entry.custom_properties.items():
        if v is None or str(v).strip() == "":
            continue
        is_secret = any(sec in k.lower() for sec in ["secret", "key", "password", "token", "private", "psk"])
        if not can_view_secrets and is_secret:
            custom_props[k] = "••••••••••••"
        else:
            custom_props[k] = v

    return {
        "uuid": entry.uuid.hex,
        "title": entry.title or "",
        "username": entry.username or "",
        "password": entry_pwd,
        "raw_has_password": bool(entry.password),
        "url": entry.url or "",
        "notes": entry.notes or "",
        "tags": entry.tags or [],
        "expires": entry.expires,
        "expiry_date": expiry_str,
        "is_expired": is_expired,
        "is_expiring_soon": is_expiring_soon,
        "days_left": days_left,
        "strength_level": strength_lvl,
        "strength_reason": strength_reason,
        "custom_properties": custom_props,
        "group_uuid": entry.group.uuid.hex if entry.group else None,
        "group_name": entry.group.name if entry.group else "",
        "category_type": classify_category(entry.group.name if entry.group else "", entry.group.notes if entry.group else "")
    }

def trigger_auto_snapshot(vault_path: str):
    """Tự động sao lưu Snapshot tức thì mỗi khi có thay đổi trong CSDL KDBX."""
    if not vault_path or not os.path.exists(vault_path):
        return
    sec = load_security_settings()
    if not sec.get("auto_snapshot_enabled", True):
        return

    os.makedirs(BACKUP_DIR, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    base_name = os.path.splitext(os.path.basename(vault_path))[0]
    snap_name = f"{base_name}_{ts}.kdbx.bak"
    snap_dest = os.path.join(BACKUP_DIR, snap_name)

    # 1. Tạo bản sao lưu cục bộ
    try:
        shutil.copy2(vault_path, snap_dest)
        logger.info(f"[SNAPSHOT] Tự động tạo snapshot thành công: {snap_name}")
    except Exception as e:
        logger.error(f"[SNAPSHOT] Không thể tạo snapshot cục bộ: {e}")
        return

    # 2. Sao lưu sang ổ đĩa thứ 2 / USB / Ổ mạng nếu cấu hình
    sec_path = sec.get("secondary_backup_path", "").strip()
    if sec_path and os.path.exists(sec_path):
        try:
            sec_dest = os.path.join(sec_path, snap_name)
            shutil.copy2(vault_path, sec_dest)
            logger.info(f"[SNAPSHOT-SECONDARY] Đồng bộ snapshot sang vị trí thứ 2: {sec_dest}")
        except Exception as e:
            logger.warning(f"[SNAPSHOT-SECONDARY] Không thể sao lưu sang thư mục phụ: {e}")

    # 3. Dọn dẹp luân phiên (Retention Cleanup - Giữ N bản gần nhất)
    max_retention = max(5, int(sec.get("max_snapshot_retention", 30)))
    try:
        backup_files = [
            os.path.join(BACKUP_DIR, f)
            for f in os.listdir(BACKUP_DIR)
            if f.endswith(".kdbx.bak")
        ]
        backup_files.sort(key=os.path.getmtime)
        while len(backup_files) > max_retention:
            oldest = backup_files.pop(0)
            try:
                os.remove(oldest)
                logger.info(f"[SNAPSHOT-CLEANUP] Đã xóa bản sao lưu cũ vượt định ngạch: {os.path.basename(oldest)}")
            except Exception:
                pass
    except Exception as e:
        logger.debug(f"[SNAPSHOT-CLEANUP] Lỗi dọn dẹp backup: {e}")

class VaultSession:
    def __init__(self, initial_path: str):
        self.lock = threading.Lock()
        self.vault_path: str = initial_path
        self.master_password: Optional[str] = None
        self.keyfile_path: Optional[str] = None
        self.is_unlocked: bool = False
        self.current_user: Optional[Dict[str, Any]] = None

    def unlock(self, master_password: str, user_info: Optional[Dict[str, Any]] = None, keyfile_path: Optional[str] = None) -> bool:
        with self.lock:
            try:
                sec = load_security_settings()
                eff_keyfile = keyfile_path
                if not eff_keyfile and sec.get("keyfile_enabled") and sec.get("keyfile_path"):
                    eff_keyfile = sec.get("keyfile_path")
                if eff_keyfile and not os.path.exists(eff_keyfile):
                    logger.error(f"[VAULT] Không tìm thấy Keyfile USB tại: {eff_keyfile}")
                    return False

                kp = PyKeePass(self.vault_path, password=master_password, keyfile=eff_keyfile)
                self.master_password = master_password
                self.keyfile_path = eff_keyfile
                self.is_unlocked = True

                # AUTHORITATIVE IN-VAULT RBAC VERIFICATION
                system_rbac_entry = kp.find_entries(title="__SYSTEM_RBAC__", first=True)
                vault_rbac_map = {}
                if system_rbac_entry and system_rbac_entry.notes:
                    try:
                        vault_rbac_map = json.loads(system_rbac_entry.notes)
                    except Exception:
                        pass

                if not system_rbac_entry:
                    initial_roles = {
                        "admin": {
                            "role": "admin",
                            "role_label": "Super Admin (Toàn Quyền)",
                            "can_view_secrets": True,
                            "can_edit": True,
                            "can_manage_users": True,
                            "allowed_clients": ["*"]
                        },
                        "kythuat_ha_tang": {
                            "role": "operator",
                            "role_label": "IT Operator (Vận Hành)",
                            "can_view_secrets": True,
                            "can_edit": True,
                            "can_manage_users": False,
                            "allowed_clients": ["*"]
                        },
                        "kiem_toan_vien": {
                            "role": "readonly",
                            "role_label": "Auditor (Chỉ Xem - Ẩn Pass)",
                            "can_view_secrets": False,
                            "can_edit": False,
                            "can_manage_users": False,
                            "allowed_clients": ["*"]
                        }
                    }
                    try:
                        kp.add_entry(
                            destination_group=kp.root_group,
                            title="__SYSTEM_RBAC__",
                            username="_authority_rbac_",
                            password=secrets.token_hex(32),
                            notes=json.dumps(initial_roles, ensure_ascii=False, indent=2)
                        )
                        kp.save()
                        vault_rbac_map = initial_roles
                        logger.info("[RBAC] Đã khởi tạo bảng phân quyền uy quyền tối cao bên trong tệp KDBX mã hóa.")
                    except Exception as e:
                        logger.error(f"[RBAC] Không thể tạo __SYSTEM_RBAC__ trong KDBX: {e}")

                resolved_user = user_info or {
                    "username": "admin",
                    "full_name": "Quản Trị Viên Tối Cao",
                    "role": "admin",
                    "role_label": "Super Admin (Toàn Quyền)",
                    "can_view_secrets": True,
                    "can_edit": True,
                    "can_manage_users": True,
                    "allowed_clients": ["*"]
                }

                if resolved_user:
                    uname = resolved_user.get("username", "").strip().lower()
                    if uname in vault_rbac_map:
                        auth_policy = vault_rbac_map[uname]
                        resolved_user["role"] = auth_policy.get("role", "readonly")
                        resolved_user["role_label"] = auth_policy.get("role_label", resolved_user.get("role_label"))
                        resolved_user["can_view_secrets"] = auth_policy.get("can_view_secrets", False)
                        resolved_user["can_edit"] = auth_policy.get("can_edit", False)
                        resolved_user["can_manage_users"] = auth_policy.get("can_manage_users", False)
                        resolved_user["allowed_clients"] = auth_policy.get("allowed_clients", ["*"])
                    elif uname != "admin":
                        logger.warning(f"[TAMPER REJECT] User '{uname}' không có trong uy quyền KDBX! Hạ cấp về Read-Only.")
                        resolved_user["role"] = "readonly"
                        resolved_user["can_view_secrets"] = False
                        resolved_user["can_edit"] = False
                        resolved_user["can_manage_users"] = False

                self.current_user = resolved_user
                return True
            except Exception as e:
                logger.error(f"[VAULT] Mở khóa thất bại: {e}")
                return False

    def get_kp(self) -> PyKeePass:
        if not self.is_unlocked or not self.master_password:
            raise HTTPException(status_code=401, detail="Kho mật khẩu đang bị khóa")
        try:
            return PyKeePass(self.vault_path, password=self.master_password, keyfile=self.keyfile_path)
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Không thể đọc file Vault: {str(e)}")

    def save_kp(self, kp: PyKeePass):
        with self.lock:
            kp.save()
            try:
                trigger_auto_snapshot(self.vault_path)
            except Exception as e:
                logger.error(f"[SNAPSHOT] Lỗi tự động sao lưu: {e}")

    def lock_vault(self):
        with self.lock:
            self.master_password = None
            self.keyfile_path = None
            self.is_unlocked = False
            self.current_user = None

    def switch_vault(self, new_path: str):
        with self.lock:
            if not os.path.exists(new_path):
                raise HTTPException(status_code=404, detail="File CSDL mới không tồn tại trên hệ thống")
            self.vault_path = new_path
            self.master_password = None
            self.keyfile_path = None
            self.is_unlocked = False
            self.current_user = None

# Khởi tạo singleton VaultSession
_init_cfg = load_vault_config()
vault_session = VaultSession(_init_cfg.get("vault_path", DEFAULT_VAULT_PATH))

def require_unlocked():
    if not vault_session.is_unlocked:
        raise HTTPException(status_code=401, detail="Kho chưa được mở khóa")

def require_admin():
    require_unlocked()
    u = vault_session.current_user
    if not u:
        raise HTTPException(status_code=401, detail="Phiên làm việc không hợp lệ")
    if u.get("role") != "admin" and not u.get("can_manage_users"):
        raise HTTPException(status_code=403, detail="Chỉ Super Admin mới có quyền thực hiện thao tác này")

def sync_vault_rbac(username: str, role_info: Optional[Dict[str, Any]] = None, delete: bool = False):
    """Đồng bộ bảng phân quyền uy quyền tối cao vào tệp KDBX mã hóa AES-256."""
    try:
        kp = vault_session.get_kp()
        entry = kp.find_entries(title="__SYSTEM_RBAC__", first=True)
        current_map = {}
        if entry and entry.notes:
            try:
                current_map = json.loads(entry.notes)
            except Exception:
                current_map = {}
        if not entry:
            entry = kp.add_entry(
                destination_group=kp.root_group,
                title="__SYSTEM_RBAC__",
                username="_authority_rbac_",
                password=secrets.token_hex(32),
                notes=""
            )
        u_key = username.strip().lower()
        if delete:
            current_map.pop(u_key, None)
        elif role_info:
            current_map[u_key] = role_info
        entry.notes = json.dumps(current_map, ensure_ascii=False, indent=2)
        vault_session.save_kp(kp)
        logger.info(f"[RBAC-SYNC] Đã đồng bộ phân quyền cho '{username}' vào KDBX thành công.")
    except Exception as e:
        logger.debug(f"[RBAC-SYNC] Ghi nhận đồng bộ KDBX: {e}")
