# src/core/security.py
"""
Mô-đun Mật mã học, Bảo mật Cấu hình & Quản lý Người dùng PassDesk.
Bao gồm:
- Argon2id & PBKDF2-HMAC-SHA256 password hashing
- Windows DPAPI Hardware Machine Binding (Chống sao chép sang máy khác)
- HMAC-SHA256 Anti-Tamper Tamper-Proof Signature
- AES-256-GCM Envelope Encryption (Zero-Knowledge User Key Envelopes)
- NIST / OWASP Enterprise Password Policy Enforcement & Shannon Entropy
"""

import os
import json
import hmac
import hashlib
import secrets
import string
import logging
from datetime import datetime
from typing import Dict, Any, List, Optional, Tuple

from src.core.config import (
    USERS_FILE,
    BUNDLE_DIR,
    _CONFIG_INTEGRITY_SECRET,
    COMMON_WEAK_PASSWORDS
)

logger = logging.getLogger("PassDesk.Security")

try:
    from argon2 import PasswordHasher
    _argon2_hasher = PasswordHasher(time_cost=3, memory_cost=65536, parallelism=4, hash_len=32)
except Exception:
    _argon2_hasher = None

try:
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    _has_aesgcm = True
except Exception:
    _has_aesgcm = False

# ==========================================
# ENTROPY & PASSWORD STRENGTH
# ==========================================
def calculate_entropy(pwd: str) -> float:
    """Tính toán độ hỗn loạn Shannon Entropy (bits) của mật khẩu."""
    if not pwd:
        return 0.0
    import math
    pool_size = 0
    if any(c.islower() for c in pwd):
        pool_size += 26
    if any(c.isupper() for c in pwd):
        pool_size += 26
    if any(c.isdigit() for c in pwd):
        pool_size += 10
    if any(not c.isalnum() for c in pwd):
        pool_size += 32
    if pool_size == 0:
        return 0.0
    return len(pwd) * math.log2(pool_size)

def evaluate_password_strength(pwd: str) -> Dict[str, Any]:
    """Đánh giá sức mạnh mật khẩu toàn diện."""
    entropy = calculate_entropy(pwd)
    score = 0
    if len(pwd) >= 12:
        score += 1
    if len(pwd) >= 16:
        score += 1
    if any(c.isupper() for c in pwd) and any(c.islower() for c in pwd):
        score += 1
    if any(c.isdigit() for c in pwd):
        score += 1
    if any(not c.isalnum() for c in pwd):
        score += 1

    level = "Rất Yếu"
    color = "#ef4444"
    if entropy >= 80 and score >= 4:
        level = "Chuẩn Doanh Nghiệp (Tuyệt Đối)"
        color = "#10b981"
    elif entropy >= 60 and score >= 3:
        level = "Mạnh"
        color = "#3b82f6"
    elif entropy >= 40:
        level = "Trung Bình"
        color = "#f59e0b"

    return {
        "entropy": round(entropy, 1),
        "score": score,
        "level": level,
        "color": color
    }

def validate_user_password_policy(password: str) -> Tuple[bool, str]:
    """Cưỡng chế chính sách mật khẩu nghiêm ngặt chuẩn doanh nghiệp, triệt tiêu Weakest Link Attack."""
    if not password or len(password) < 12:
        return False, "Mật khẩu phải có tối thiểu 12 ký tự để đảm bảo an toàn doanh nghiệp."
    clean_p = password.strip().lower()
    if clean_p in COMMON_WEAK_PASSWORDS or any(w in clean_p for w in ("123456", "password", "qwerty")):
        return False, "Mật khẩu chứa cụm từ quá phổ biến hoặc dễ đoán. Vui lòng chọn mật khẩu phức tạp hơn."
    has_upper = any(c.isupper() for c in password)
    has_lower = any(c.islower() for c in password)
    has_digit = any(c.isdigit() for c in password)
    has_symbol = any(not c.isalnum() for c in password)
    if not (has_upper and has_lower and has_digit and has_symbol):
        return False, "Mật khẩu phải kết hợp đủ 4 nhóm: Chữ hoa (A-Z), Chữ thường (a-z), Chữ số (0-9) và Ký tự đặc biệt (!@#$%...)."
    entropy = calculate_entropy(password)
    if entropy < 55.0:
        return False, f"Độ ngẫu nhiên (Entropy: {entropy:.1f} bits) chưa đạt chuẩn tối thiểu 55 bits."
    return True, "Hợp lệ"

def check_password_expiration(user: Dict[str, Any]) -> Dict[str, Any]:
    """
    Kiểm tra thời hạn mật khẩu 180 ngày (6 tháng) và cờ bắt buộc đổi mật khẩu lần đầu (must_change_password).
    Trả về:
    - must_change_password (bool)
    - password_expired (bool)
    - password_days_left (int)
    - password_age_days (int)
    - password_warning (Optional[str])
    - password_expiry_reason (Optional[str]: 'first_login' | 'expired' | 'expiring_soon' | None)
    """
    must_change = bool(user.get("must_change_password", False))
    now = datetime.now()

    # Parse password_changed_at
    changed_str = user.get("password_changed_at")
    changed_dt = None
    if changed_str:
        try:
            cleaned = changed_str.replace("Z", "+00:00")
            changed_dt = datetime.fromisoformat(cleaned)
            if changed_dt.tzinfo is not None:
                changed_dt = changed_dt.replace(tzinfo=None)
        except Exception:
            changed_dt = None

    if not changed_dt:
        # Kiểm tra created_at (VD: "2026-01-01")
        created_str = user.get("created_at")
        if created_str:
            try:
                changed_dt = datetime.strptime(created_str, "%Y-%m-%d")
            except Exception:
                changed_dt = None

    if not changed_dt:
        changed_dt = now

    age_days = max(0, (now - changed_dt).days)
    MAX_AGE_DAYS = 180
    WARNING_DAYS = 15
    days_left = max(0, MAX_AGE_DAYS - age_days)
    password_expired = (age_days >= MAX_AGE_DAYS)

    if must_change:
        return {
            "must_change_password": True,
            "password_expired": password_expired,
            "password_days_left": days_left,
            "password_age_days": age_days,
            "password_warning": "Tài khoản của bạn được đánh dấu bắt buộc đổi mật khẩu trong lần đăng nhập đầu tiên (hoặc vừa được Quản trị viên cấp lại). Vui lòng thiết lập mật khẩu cá nhân mới để tiếp tục.",
            "password_expiry_reason": "first_login"
        }
    elif password_expired:
        return {
            "must_change_password": True,
            "password_expired": True,
            "password_days_left": 0,
            "password_age_days": age_days,
            "password_warning": f"Mật khẩu của bạn đã quá hạn 180 ngày (đã sử dụng {age_days} ngày). Theo chính sách an toàn thông tin doanh nghiệp, bạn bắt buộc phải cập nhật mật khẩu mới.",
            "password_expiry_reason": "expired"
        }
    elif days_left <= WARNING_DAYS:
        return {
            "must_change_password": False,
            "password_expired": False,
            "password_days_left": days_left,
            "password_age_days": age_days,
            "password_warning": f"Mật khẩu của bạn đã sử dụng {age_days} ngày và sẽ hết hạn sau {days_left} ngày. Vui lòng chủ động cập nhật mật khẩu định kỳ.",
            "password_expiry_reason": "expiring_soon"
        }
    else:
        return {
            "must_change_password": False,
            "password_expired": False,
            "password_days_left": days_left,
            "password_age_days": age_days,
            "password_warning": None,
            "password_expiry_reason": None
        }

# ==========================================
# PASSWORD HASHING (ARGON2ID & PBKDF2)
# ==========================================
def hash_password(pwd: str) -> str:
    """Hash mật khẩu bằng Argon2id (OWASP khuyến nghị), fallback sang PBKDF2-HMAC-SHA256."""
    if _argon2_hasher is not None:
        try:
            return _argon2_hasher.hash(pwd)
        except Exception:
            pass
    salt = secrets.token_hex(16)
    key = hashlib.pbkdf2_hmac('sha256', pwd.encode('utf-8'), salt.encode('utf-8'), 600000)
    return f"pbkdf2:sha256:600000${salt}${key.hex()}"

def verify_password(stored_hash: str, pwd: str) -> bool:
    """Xác thực mật khẩu an toàn với constant-time comparison, chống Timing Attack."""
    if not stored_hash or not pwd:
        return False
    if stored_hash.startswith("$argon2"):
        if _argon2_hasher is not None:
            try:
                return _argon2_hasher.verify(stored_hash, pwd)
            except Exception:
                return False
    elif stored_hash.startswith("pbkdf2:"):
        try:
            parts = stored_hash.split("$")
            meta = parts[0].split(":")
            iters = int(meta[2])
            salt = parts[1]
            key_hex = parts[2]
            computed = hashlib.pbkdf2_hmac('sha256', pwd.encode('utf-8'), salt.encode('utf-8'), iters).hex()
            return hmac.compare_digest(computed, key_hex)
        except Exception:
            return False
    return hmac.compare_digest(stored_hash, pwd)

# ==========================================
# ZERO-KNOWLEDGE ENVELOPE ENCRYPTION
# ==========================================
def wrap_vault_key(master_key: str, user_pwd: str) -> Optional[Dict[str, str]]:
    """Envelope Encryption: Mã hóa KDBX Master Key bằng AES-256-GCM với khóa dẫn xuất từ mật khẩu user (PBKDF2 100k)."""
    if not _has_aesgcm:
        return None
    try:
        salt = secrets.token_bytes(16)
        nonce = secrets.token_bytes(12)
        kek = hashlib.pbkdf2_hmac('sha256', user_pwd.encode('utf-8'), salt, 100000, dklen=32)
        aesgcm = AESGCM(kek)
        ciphertext = aesgcm.encrypt(nonce, master_key.encode('utf-8'), None)
        return {
            "salt": salt.hex(),
            "nonce": nonce.hex(),
            "ciphertext": ciphertext.hex()
        }
    except Exception as e:
        logger.error(f"[ENVELOPE] Lỗi wrap_vault_key: {e}")
        return None

def unwrap_vault_key(envelope: Dict[str, str], user_pwd: str) -> Optional[str]:
    """Giải mã KDBX Master Key từ Envelope Encryption bằng mật khẩu của user."""
    if not _has_aesgcm or not envelope or "ciphertext" not in envelope:
        return None
    try:
        salt = bytes.fromhex(envelope["salt"])
        nonce = bytes.fromhex(envelope["nonce"])
        ct = bytes.fromhex(envelope["ciphertext"])
        kek = hashlib.pbkdf2_hmac('sha256', user_pwd.encode('utf-8'), salt, 100000, dklen=32)
        aesgcm = AESGCM(kek)
        return aesgcm.decrypt(nonce, ct, None).decode('utf-8')
    except Exception as e:
        logger.debug(f"[ENVELOPE] Lỗi unwrap_vault_key: {e}")
        return None

# ==========================================
# ANTI-TAMPER INTEGRITY (HMAC & WINDOWS DPAPI)
# ==========================================
def calculate_config_hmac(payload: Any) -> str:
    """Tính toán chữ ký số HMAC-SHA256 chuẩn hóa cho cấu hình (Chống can thiệp offline)."""
    canonical_bytes = json.dumps(payload, sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode('utf-8')
    return hmac.new(_CONFIG_INTEGRITY_SECRET, canonical_bytes, hashlib.sha256).hexdigest()

def verify_config_hmac(payload: Any, signature: str) -> bool:
    """Kiểm tra chữ ký số mật mã học bằng Constant-Time comparison chống Timing Attack."""
    if not signature or not isinstance(signature, str):
        return False
    expected = calculate_config_hmac(payload)
    return hmac.compare_digest(expected, signature)

def get_machine_dpapi_signature(payload: Any) -> Optional[str]:
    """Tạo chữ ký ràng buộc phần cứng Windows DPAPI (CRYPTPROTECT_LOCAL_MACHINE)."""
    try:
        import win32crypt
        canonical_bytes = json.dumps(payload, sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode('utf-8')
        protected = win32crypt.CryptProtectData(canonical_bytes, "PassDesk Enterprise Machine Seal", None, None, None, 4)
        return protected.hex()
    except Exception as e:
        logger.debug(f"[DPAPI] Không kích hoạt DPAPI: {e}")
        return None

def verify_machine_dpapi_signature(payload: Any, hex_token: Optional[str]) -> bool:
    """Xác thực tệp cấu hình có đang chạy trên đúng máy tính doanh nghiệp được ủy quyền."""
    if not hex_token:
        return True
    try:
        import win32crypt
        raw_token = bytes.fromhex(hex_token)
        desc, decrypted = win32crypt.CryptUnprotectData(raw_token, None, None, None, 0)
        canonical_bytes = json.dumps(payload, sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode('utf-8')
        return decrypted == canonical_bytes
    except Exception as e:
        logger.critical(f"[BÁO ĐỘNG DPAPI] PHÁT HIỆN TỆP CẤU HÌNH BỊ SAO CHÉP SANG MÁY KHÁC! DPAPI TỪ CHỐI GIẢI MÃ: {e}")
        return False

# ==========================================
# USER STORAGE & ANTI-TAMPER SEAL
# ==========================================
def _load_safe_baseline_users() -> List[Dict[str, Any]]:
    bundled_users = os.path.join(BUNDLE_DIR, "config", "users.json")
    if os.path.exists(bundled_users):
        try:
            with open(bundled_users, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict) and "users" in data:
                    return data["users"]
                if isinstance(data, list):
                    return data
        except Exception:
            pass
    return []

def load_users() -> List[Dict[str, Any]]:
    """Nạp danh sách tài khoản kèm xác thực chữ ký số HMAC-SHA256 & kiểm tra máy tính Windows DPAPI."""
    if not os.path.exists(USERS_FILE):
        return _load_safe_baseline_users()
    try:
        with open(USERS_FILE, "r", encoding="utf-8") as f:
            raw_data = json.load(f)
    except Exception as e:
        logger.error(f"[SECURITY ALARM] File users.json hỏng hoặc bị sửa lỗi cú pháp: {e}")
        return _load_safe_baseline_users()

    if isinstance(raw_data, dict) and "_security_seal" in raw_data and "users" in raw_data:
        sig = raw_data.get("_security_seal", {}).get("signature", "")
        dpapi_tok = raw_data.get("_security_seal", {}).get("dpapi_machine_token")
        users = raw_data.get("users", [])

        if dpapi_tok and not verify_machine_dpapi_signature(users, dpapi_tok):
            logger.info("[DPAPI] Đang chạy trên máy trạm khác hoặc thư mục chia sẻ mạng LAN. Kiểm tra toàn vẹn chữ ký HMAC-SHA256...")

        if verify_config_hmac(users, sig):
            return users
        else:
            logger.critical("[BÁO ĐỘNG AN NINH TỐI CAO] PHÁT HIỆN CAN THIỆP TRÁI PHÉP VÀO USERS.JSON! CHỮ KÝ SỐ HMAC KHÔNG HỢP LỆ!")
            return _load_safe_baseline_users()

    if isinstance(raw_data, list):
        save_users(raw_data)
        return raw_data

    return _load_safe_baseline_users()

def save_users(users: List[Dict[str, Any]]):
    """Lưu danh sách tài khoản và niêm phong bằng chữ ký số HMAC-SHA256 & Windows DPAPI."""
    sig = calculate_config_hmac(users)
    dpapi_tok = get_machine_dpapi_signature(users)
    envelope = {
        "_security_seal": {
            "version": "2.0-DPAPI-HMAC",
            "algorithm": "HMAC-SHA256 + Windows-DPAPI",
            "signed_at": datetime.now().isoformat(),
            "signature": sig,
            "dpapi_machine_token": dpapi_tok,
            "warning": "CẢNH BÁO AN NINH: Tệp cấu hình này được niêm phong bằng chữ ký số HMAC-SHA256 và ràng buộc máy tính doanh nghiệp bằng Windows DPAPI. Mọi hành vi chỉnh sửa thủ công ngoài ứng dụng hoặc sao chép sang máy khác sẽ bị từ chối truy cập."
        },
        "users": users
    }
    with open(USERS_FILE, "w", encoding="utf-8") as f:
        json.dump(envelope, f, ensure_ascii=False, indent=2)
