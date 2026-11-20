#!/usr/bin/env python3
"""
Enterprise Password Vault Health Checker & Expiry Auditor
Công cụ quét tự động kiểm tra:
1. Mật khẩu / Key bản quyền ĐÃ HẾT HẠN (Expired)
2. Mật khẩu / Chứng thư SẮP HẾT HẠN trong N ngày (Expiring Soon)
3. Đánh giá MẬT KHẨU YẾU (Weak Passwords / Low Entropy)
4. Phát hiện MẬT KHẨU BỊ TRÙNG LẶP giữa các hệ thống (Duplicate Passwords)
"""

import os
import sys
import argparse
import math
from datetime import datetime, timezone, timedelta
from collections import defaultdict
from pykeepass import PyKeePass

# Từ điển kiểm tra các mật khẩu nguy hiểm thường gặp
COMMON_WEAK_PASSWORDS = {
    "admin", "123456", "12345678", "password", "password123", "root", "111111",
    "qwerty", "cisco", "p@ssword", "welcome", "default", "changeme"
}

def calculate_entropy(password: str) -> float:
    if not password:
        return 0.0
    charset_size = 0
    if any(c.islower() for c in password):
        charset_size += 26
    if any(c.isupper() for c in password):
        charset_size += 26
    if any(c.isdigit() for c in password):
        charset_size += 10
    if any(not c.isalnum() for c in password):
        charset_size += 32

    if charset_size == 0:
        return 0.0
    return len(password) * math.log2(charset_size)

def evaluate_password_strength(password: str) -> tuple[str, str]:
    """Trả về (Level, Reason)"""
    if not password or password in ("N/A", "{PASSWORD}", "{PASSWORD_TAO_TU_DONG}", "{PASSWORD_QUAN_TRI}"):
        return ("IGNORE", "Bản quyền hoặc Mẫu chưa điền mật khẩu")
    
    clean_p = password.strip().lower()
    if clean_p in COMMON_WEAK_PASSWORDS:
        return ("CRITICAL", "Mật khẩu nằm trong từ điển phổ biến / mặc định cực kỳ nguy hiểm")
    
    if len(password) < 8:
        return ("CRITICAL", f"Mật khẩu quá ngắn ({len(password)} ký tự < 8)")
    elif len(password) < 12:
        return ("WEAK", f"Độ dài chưa đạt chuẩn doanh nghiệp ({len(password)} < 12 ký tự)")

    entropy = calculate_entropy(password)
    if entropy < 45:
        return ("WEAK", f"Entropy thấp ({entropy:.1f} bits), thiếu ký tự đặc biệt/hoa/số")
    elif entropy < 60:
        return ("MEDIUM", f"Độ mạnh trung bình ({entropy:.1f} bits)")
    else:
        return ("STRONG", f"Mật khẩu mạnh an toàn ({entropy:.1f} bits)")

def audit_vault(kdbx_path: str, master_password: str, alert_days: int = 30):
    if not os.path.exists(kdbx_path):
        print(f"[!] Lỗi: Không tìm thấy file KDBX tại: {kdbx_path}")
        sys.exit(1)

    try:
        kp = PyKeePass(kdbx_path, password=master_password)
    except Exception as e:
        print(f"[!] Không thể mở file Vault: {e}")
        sys.exit(1)

    now = datetime.now(timezone.utc)
    threshold = now + timedelta(days=alert_days)

    expired_list = []
    expiring_soon_list = []
    weak_pwd_list = []
    password_map = defaultdict(list)

    total_entries = 0

    for entry in kp.entries:
        # Bỏ qua thùng rác (Recycle bin)
        if entry.group and "recycle" in entry.group.name.lower():
            continue
        # Bỏ qua nhóm mẫu
        if entry.group and "templates" in entry.group.name.lower():
            continue

        total_entries += 1
        path_str = " / ".join(entry.path)

        # 1. Kiểm tra ngày hết hạn
        if entry.expires and entry.expiry_time:
            exp_time = entry.expiry_time
            if exp_time.tzinfo is None:
                exp_time = exp_time.replace(tzinfo=timezone.utc)

            if exp_time < now:
                days_ago = (now - exp_time).days
                expired_list.append((path_str, entry.title, exp_time, days_ago))
            elif exp_time <= threshold:
                days_left = (exp_time - now).days
                expiring_soon_list.append((path_str, entry.title, exp_time, days_left))

        # 2. Kiểm tra mật khẩu yếu
        if entry.password:
            lvl, reason = evaluate_password_strength(entry.password)
            if lvl in ("CRITICAL", "WEAK"):
                weak_pwd_list.append((path_str, entry.title, entry.username, lvl, reason))
            
            # Theo dõi trùng lặp mật khẩu
            if lvl not in ("IGNORE",):
                password_map[entry.password].append((path_str, entry.title, entry.username))

    # In báo cáo tổng hợp
    print("=" * 80)
    print("   BÁO CÁO KIỂM TOÁN AN TOÀN MẬT KHẨU & HẠN DÙNG (PASSWORD VAULT AUDIT)")
    print("=" * 80)
    print(f"[*] File Vault: {kdbx_path}")
    print(f"[*] Thời điểm quét: {now.strftime('%d/%m/%Y %H:%M:%S UTC')}")
    print(f"[*] Tổng số bản ghi (Credentials/Licenses): {total_entries}")
    print("-" * 80)

    # 1. Danh sách đã hết hạn
    print(f"\n[!] CẢNH BÁO: BẢN GHI ĐÃ HẾT HẠN (EXPIRED) - [{len(expired_list)} mục]")
    if expired_list:
        for path_str, title, exp, days in expired_list:
            print(f"  ❌ [{title}] (Đường dẫn: {path_str})")
            print(f"     -> Đã hết hạn từ: {exp.strftime('%d/%m/%Y')} (Cách đây {days} ngày)")
    else:
        print("  ✅ Không có bản ghi nào bị quá hạn.")

    # 2. Danh sách sắp hết hạn
    print(f"\n[⚠️] CẢNH BÁO: SẮP HẾT HẠN TRONG VÒNG {alert_days} NGÀY TỚI - [{len(expiring_soon_list)} mục]")
    if expiring_soon_list:
        for path_str, title, exp, days in expiring_soon_list:
            print(f"  ⏳ [{title}] (Đường dẫn: {path_str})")
            print(f"     -> Ngày hết hạn: {exp.strftime('%d/%m/%Y')} (Còn lại: {days} ngày)")
    else:
        print(f"  ✅ Không có mục nào sắp hết hạn trong {alert_days} ngày tới.")

    # 3. Mật khẩu yếu
    print(f"\n[🛡️] ĐÁNH GIÁ ĐỘ MẠNH MẬT KHẨU (WEAK PASSWORDS) - [{len(weak_pwd_list)} mục]")
    if weak_pwd_list:
        for path_str, title, user, lvl, reason in weak_pwd_list:
            tag = "⛔ CỰC KỲ NGUY HIỂM" if lvl == "CRITICAL" else "⚠️ YẾU"
            print(f"  {tag} [{title}] | User: '{user}'")
            print(f"     -> Lý do: {reason} (Đường dẫn: {path_str})")
    else:
        print("  ✅ Tất cả mật khẩu đều đạt chuẩn độ dài và độ phức tạp.")

    # 4. Trùng lặp mật khẩu
    duplicates = {pwd: entries for pwd, entries in password_map.items() if len(entries) > 1}
    print(f"\n[🔁] PHÁT HIỆN TRÙNG LẶP MẬT KHẨU (REUSED PASSWORDS) - [{len(duplicates)} nhóm]")
    if duplicates:
        for idx, (pwd, entries) in enumerate(duplicates.items(), start=1):
            print(f"  Nhóm {idx} ({len(entries)} bản ghi dùng chung cùng một mật khẩu):")
            for path_str, title, user in entries:
                print(f"     - {title} (User: {user}) [{path_str}]")
    else:
        print("  ✅ Không có mật khẩu nào bị tái sử dụng giữa các khách hàng.")

    print("\n" + "=" * 80)
    print("Kết thúc kiểm toán. Hãy cập nhật lại các mật khẩu yếu và gia hạn bản quyền kịp thời!")
    print("=" * 80)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Kiểm toán bảo mật và hạn dùng của file KDBX")
    parser.add_argument("--vault", "-v", default="vault/Enterprise_Password_Vault.kdbx", help="Đường dẫn file .kdbx")
    parser.add_argument("--password", "-p", default="Admin@Company2026!", help="Master password")
    parser.add_argument("--days", "-d", type=int, default=30, help="Số ngày cảnh báo sắp hết hạn (mặc định 30 ngày)")
    args = parser.parse_args()

    audit_vault(args.vault, args.password, args.days)
