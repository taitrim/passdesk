# src/core/config.py
"""
Cấu hình cốt lõi, đường dẫn tệp tin và thiết lập hệ thống PassDesk.
Đảm bảo tính tương thích tuyệt đối giữa chế độ Dev và Chế độ đóng gói PyInstaller OneFile.
"""

import os
import sys
import json
import shutil
import logging
from typing import Dict, Any

logger = logging.getLogger("PassDesk.Config")

# Xác định đường dẫn thư mục gốc và bundle PyInstaller
if getattr(sys, 'frozen', False):
    EXE_DIR = os.path.dirname(sys.executable)
    BUNDLE_DIR = getattr(sys, '_MEIPASS', EXE_DIR)
else:
    # d:\AI SOFT\PASS_MGMT
    EXE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    BUNDLE_DIR = EXE_DIR

BASE_DIR = EXE_DIR
DEFAULT_VAULT_PATH = os.environ.get("PASS_VAULT_PATH") or os.path.join(EXE_DIR, "vault", "Enterprise_Password_Vault.kdbx")
TEMPLATES_DIR = os.path.join(BUNDLE_DIR, "src", "templates")
STATIC_DIR = os.path.join(BUNDLE_DIR, "src", "static")
CONFIG_DIR = os.path.join(EXE_DIR, "config")
SCHEMA_FILE = os.path.join(CONFIG_DIR, "asset_schemas.json")
USERS_FILE = os.path.join(CONFIG_DIR, "users.json")
VAULT_CONFIG_FILE = os.path.join(CONFIG_DIR, "vault_config.json")
SECURITY_SETTINGS_FILE = os.path.join(CONFIG_DIR, "security_settings.json")
BACKUP_DIR = os.path.join(EXE_DIR, "vault", "backups")

# Secret cho chữ ký HMAC-SHA256 niêm phong cấu hình
_CONFIG_INTEGRITY_SECRET = b"FIX247_Enterprise_PassDesk_HMAC_SHA256_Anti_Tamper_Security_Key_2026!#"

# Danh sách mật khẩu yếu bị chặn bởi chính sách NIST/OWASP
COMMON_WEAK_PASSWORDS = {
    "admin", "123456", "12345678", "password", "password123", "root", "111111",
    "qwerty", "cisco", "p@ssword", "welcome", "default", "changeme", "admin123"
}

# Cài đặt bảo mật & tự động sao lưu mặc định
DEFAULT_SECURITY_SETTINGS = {
    "auto_lock_minutes": 10,
    "enforce_strong_password": True,
    "keyfile_enabled": False,
    "keyfile_path": "",
    "auto_snapshot_enabled": True,
    "max_snapshot_retention": 30,
    "secondary_backup_path": ""
}

# Tự động tạo các thư mục thiết yếu
os.makedirs(CONFIG_DIR, exist_ok=True)
os.makedirs(BACKUP_DIR, exist_ok=True)
os.makedirs(os.path.join(EXE_DIR, "vault"), exist_ok=True)

def ensure_pykeepass_blank_database():
    """Đảm bảo tệp mẫu blank_database.kdbx của PyKeePass luôn sẵn sàng trong môi trường PyInstaller OneFile."""
    try:
        import pykeepass
        loc = getattr(pykeepass.pykeepass, "BLANK_DATABASE_LOCATION", "")
        if not loc or not os.path.exists(loc):
            candidates = [
                os.path.join(BUNDLE_DIR, "vault", "blank_database.kdbx"),
                os.path.join(BUNDLE_DIR, "pykeepass", "blank_database.kdbx"),
                os.path.join(EXE_DIR, "vault", "blank_database.kdbx"),
                os.path.join(EXE_DIR, "blank_database.kdbx"),
                os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "vault", "blank_database.kdbx")
            ]
            for c in candidates:
                cand_abs = os.path.abspath(c)
                if os.path.exists(cand_abs):
                    pykeepass.pykeepass.BLANK_DATABASE_LOCATION = cand_abs
                    if hasattr(pykeepass, "create_database") and hasattr(pykeepass.create_database, "__globals__"):
                        pykeepass.create_database.__globals__["BLANK_DATABASE_LOCATION"] = cand_abs
                    # Thử copy trực tiếp vào đường dẫn gốc loc để bảo đảm 100%
                    if loc:
                        try:
                            os.makedirs(os.path.dirname(loc), exist_ok=True)
                            if not os.path.exists(loc):
                                shutil.copy2(cand_abs, loc)
                        except Exception:
                            pass
                    logger.info(f"[CONFIG] Đã cấu hình BLANK_DATABASE_LOCATION sang: {cand_abs}")
                    return True
    except Exception as e:
        logger.warning(f"[CONFIG] Không thể kiểm tra blank_database.kdbx: {e}")
    return False

# Tự động kiểm tra và cấu hình ngay khi khởi động
ensure_pykeepass_blank_database()

def load_security_settings() -> Dict[str, Any]:
    cfg = dict(DEFAULT_SECURITY_SETTINGS)
    if os.path.exists(SECURITY_SETTINGS_FILE):
        try:
            with open(SECURITY_SETTINGS_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict):
                    cfg.update(data)
        except Exception as e:
            logger.warning(f"Lỗi nạp cấu hình bảo mật: {e}")
    return cfg

def save_security_settings(cfg: Dict[str, Any]):
    try:
        with open(SECURITY_SETTINGS_FILE, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
    except Exception as e:
        logger.error(f"Lỗi lưu cấu hình bảo mật: {e}")

def load_vault_config() -> Dict[str, Any]:
    if os.path.exists(VAULT_CONFIG_FILE):
        try:
            with open(VAULT_CONFIG_FILE, "r", encoding="utf-8") as f:
                cfg = json.load(f)
                if "vault_secret" in cfg:
                    del cfg["vault_secret"]
                vp = (cfg.get("vault_path") or "").strip()
                if vp and os.path.exists(vp):
                    return cfg
        except Exception:
            pass
    return {"vault_path": DEFAULT_VAULT_PATH}

def save_vault_config(cfg: Dict[str, Any]):
    try:
        with open(VAULT_CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
    except Exception as e:
        logger.error(f"Lỗi lưu vault config: {e}")

def load_schemas() -> Dict[str, Any]:
    base_schema = {}
    bundled_schema = os.path.join(BUNDLE_DIR, "config", "asset_schemas.json")
    if os.path.exists(bundled_schema):
        try:
            with open(bundled_schema, "r", encoding="utf-8") as f:
                base_schema = json.load(f)
        except Exception:
            pass

    user_schema = {}
    if os.path.exists(SCHEMA_FILE):
        try:
            with open(SCHEMA_FILE, "r", encoding="utf-8") as f:
                user_schema = json.load(f)
        except Exception:
            pass

    if not user_schema:
        if base_schema:
            try:
                save_schemas(base_schema)
            except Exception:
                pass
            return base_schema
        return {}

    if not base_schema:
        return user_schema

    has_update = False

    # Đảm bảo nâng cấp 1 lần duy nhất từ phiên bản cũ (chưa có 'vpn' hoặc chưa có 'has_credentials')
    # Tuyệt đối KHÔNG thêm lại các trường đã bị người dùng xóa hoặc ghi đè tùy chỉnh của người dùng.
    if "vpn" not in user_schema and "vpn" in base_schema:
        user_schema["vpn"] = base_schema["vpn"]
        has_update = True

    needs_v2_migration = any(
        cat in user_schema and "has_credentials" not in user_schema[cat]
        for cat in ("network", "vpn", "server", "admin", "database", "webapp", "license", "certificate")
    )

    if needs_v2_migration:
        for cat, data in base_schema.items():
            if cat not in user_schema:
                continue
            if "has_credentials" not in user_schema[cat]:
                user_schema[cat]["has_credentials"] = data.get("has_credentials", True)
                has_update = True
            if "color" in data and not user_schema[cat].get("color"):
                user_schema[cat]["color"] = data["color"]
                has_update = True
            if "icon" in data and not user_schema[cat].get("icon"):
                user_schema[cat]["icon"] = data["icon"]
                has_update = True

            if cat == "vpn":
                base_fields = {f["key"]: f for f in data.get("fields", [])}
                for uf in user_schema["vpn"].get("fields", []):
                    k = uf.get("key")
                    if k == "server_port" and uf.get("type") == "number":
                        uf["type"] = "text"
                        has_update = True
                    if k == "vpn_type" and uf.get("required") is True:
                        uf["required"] = False
                        has_update = True
                    if k in base_fields and "vpn_scopes" in base_fields[k] and "vpn_scopes" not in uf:
                        uf["vpn_scopes"] = base_fields[k]["vpn_scopes"]
                        has_update = True
                    if k in base_fields and not uf.get("icon") and base_fields[k].get("icon"):
                        uf["icon"] = base_fields[k]["icon"]
                        has_update = True

    if has_update:
        try:
            save_schemas(user_schema)
        except Exception:
            pass

    return user_schema

def save_schemas(schemas: Dict[str, Any]):
    with open(SCHEMA_FILE, "w", encoding="utf-8") as f:
        json.dump(schemas, f, ensure_ascii=False, indent=2)

# Khởi tạo mặc định nếu chạy lần đầu
if not os.path.exists(DEFAULT_VAULT_PATH):
    bundled_vault = os.path.join(BUNDLE_DIR, "vault", "Enterprise_Password_Vault.kdbx")
    if os.path.exists(bundled_vault):
        try:
            shutil.copy2(bundled_vault, DEFAULT_VAULT_PATH)
        except Exception:
            pass

if not os.path.exists(SCHEMA_FILE):
    bundled_schema = os.path.join(BUNDLE_DIR, "config", "asset_schemas.json")
    if os.path.exists(bundled_schema):
        try:
            shutil.copy2(bundled_schema, SCHEMA_FILE)
        except Exception:
            pass

if not os.path.exists(USERS_FILE):
    bundled_users = os.path.join(BUNDLE_DIR, "config", "users.json")
    if os.path.exists(bundled_users):
        try:
            shutil.copy2(bundled_users, USERS_FILE)
        except Exception:
            pass
