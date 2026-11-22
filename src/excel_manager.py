# src/excel_manager.py
"""
PassDesk - Excel & CSV Import/Export Engine
Chuyên xử lý nạp dữ liệu hàng loạt từ Excel (.xlsx) / CSV vào 8 nhóm hạ tầng KDBX.
Được thiết kế theo tiêu chuẩn Data Engineering & Database Optimization:
- Nhận diện cột thông minh (Vietnamese / English aliases)
- Tự động phân loại danh mục (Auto-Category Classification)
- Gộp giao dịch nguyên khối (Batch Atomic Transaction)
"""

import io
import csv
import openpyxl
import re
try:
    import msoffcrypto
except ImportError:
    msoffcrypto = None
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from datetime import datetime, timezone
from typing import List, Dict, Any, Tuple, Optional

COLUMN_ALIASES = {
    # 1. Các trường thuộc tính chuyên biệt (Ưu tiên nhận diện trước để không bị gom vào title)
    "db_name": [
        "tên csdl", "tên database", "database name", "db_name", "database", "oracle sid", "sid", "pdb",
        "tên database / oracle sid / pdb", "tên database oracle sid pdb"
    ],
    "license_key": [
        "key bản quyền", "mã kích hoạt", "license key", "serial key", "product key", "mã key kích hoạt",
        "mã key kích hoạt license key serial", "license_key", "product_key"
    ],
    "key_passphrase": [
        "passphrase khóa", "passphrase", "key passphrase", "mật khẩu khóa riêng",
        "mật khẩu khóa riêng key passphrase", "key_passphrase"
    ],
    "device_category": [
        "loại thiết bị", "phân loại thiết bị", "phân loại thiết bị mạng", "device type", "device category",
        "phân loại thiết bị mạng device category", "loại thiết bị mạng"
    ],
    "service_type": [
        "loại dịch vụ", "phân loại dịch vụ", "service type", "dịch vụ web", "phân loại dịch vụ web"
    ],
    "vpn_type": [
        "loại vpn", "phân loại giao thức vpn", "giao thức vpn", "vpn type", "vpn protocol",
        "phân loại giao thức vpn vpn type", "giao thức kết nối vpn", "cơ chế", "cơ chế vpn", "giao thức", "giao thức vpn"
    ],
    "vpn_client_app": [
        "phần mềm vpn", "phần mềm kết nối", "phần mềm kết nối client app", "app vpn", "client app",
        "vpn client app", "phần mềm client", "app", "tên app"
    ],
    "management_ip": [
        "ip quản trị", "ip quản trị host", "management ip", "mgmt ip", "ip quản trị host port",
        "ip quản trị thiết bị"
    ],
    "server_ip": [
        "ip server", "ip máy chủ", "ip máy chủ host", "server ip"
    ],
    "host_ip": [
        "ip csdl", "ip database", "ip máy chủ csdl", "host ip"
    ],
    "gateway_url": [
        "gateway url", "portal url", "cổng portal", "gateway", "url gateway", "gateway portal url"
    ],
    "server_host": [
        "máy chủ vpn", "máy chủ host", "máy chủ host ip wan", "server vpn", "vpn server", "server host",
        "host ip wan", "máy chủ wan", "ip wan", "wan ip", "server mail"
    ],
    "login_url": [
        "url đăng nhập", "url đăng nhập web portal", "login url", "web url",
        "địa chỉ truy cập url portal", "url web portal", "portal link"
    ],
    "domain_name": [
        "tên miền", "domain", "domain name", "ssl domain", "tên miền fqdn", "tên miền fqdn sans",
        "fqdn sans", "tên miền chính"
    ],

    # 2. Định danh tài khoản & Mật khẩu chuẩn
    "username": [
        "tên đăng nhập", "tài khoản", "tài khoản đặc quyền", "tài khoản gán key", "tài khoản master",
        "tài khoản chủ", "user", "username", "login", "account", "email đăng nhập", "email",
        "tên đăng nhập / user", "tên đăng nhập user", "tên đăng nhập / email", "tên đăng nhập email",
        "user đăng nhập", "account name", "tài khoản quản trị", "địa chỉ email"
    ],
    "password": [
        "mật khẩu", "password", "pass", "pwd", "secret", "khóa bí mật", "mật khẩu quản trị",
        "mật khẩu csdl", "mật khẩu / passphrase / key", "mật khẩu / passphrase", "mật khẩu enable",
        "enable secret", "mật khẩu enable / secret", "mật khẩu kết nối", "mật khẩu truy cập",
        "mật khẩu / key", "khóa psk", "pre-shared key", "preshared_key", "passphare", "passoword"
    ],
    "url": [
        "địa chỉ ip", "ip", "host", "hostname", "url", "đường dẫn", "fqdn", "địa chỉ ip / host / url",
        "địa chỉ truy cập", "địa chỉ ip host url", "ip / host / url"
    ],

    # 3. Tiêu đề / Tên tài sản (Tương thích 100% mẫu 10 Sheets của PassDesk)
    "title": [
        "tên", "title", "name", "tên thiết bị", "tên máy chủ", "tên tài khoản", "tên tài sản",
        "tên vpn", "tên dịch vụ", "tên phần mềm", "tên kết nối", "tên kết nối vpn",
        "tên thiết bị mạng", "tên tài khoản đặc quyền", "tên csdl / hệ thống", "tên csdl hệ thống",
        "tên dịch vụ / hộp thư", "tên dịch vụ hộp thư", "tên phần mềm / bản quyền", "tên phần mềm bản quyền",
        "tên miền / chứng thư", "tên miền chứng thư", "tên thiết bị / tài sản", "tên thiết bị tài sản",
        "hostname", "device name", "server name", "device_name", "server_name", "tên server",
        "ssid", "tên wifi", "wifi", "tên dvr", "tên camera"
    ],

    # 4. Ghi chú, Thời hạn & Phân nhóm
    "notes": [
        "ghi chú", "mô tả", "notes", "description", "note", "comment", "ghi chú kỹ thuật",
        "ghi chú cấu hình", "ghi chú vận hành", "ghi chú bàn giao", "ghi chú quản trị csdl",
        "ghi chú vận hành dịch vụ", "ghi chú quản lý bản quyền", "ghi chú chứng thư & dns",
        "ghi chú & mô tả", "ghi chú mô tả", "hướng dẫn vận hành"
    ],
    "expiry_date": [
        "ngày hết hạn", "hạn dùng", "expiry", "expiry date", "expire date", "expiration",
        "ngày hết hạn / gia hạn", "ngày hết hạn gia hạn", "ngày hết hạn chứng thư / tên miền",
        "ngày hết hạn chứng thư tên miền", "thời hạn bản quyền"
    ],
    "category": [
        "loại", "phân loại", "danh mục", "category", "loại tài sản", "nhóm hạ tầng",
        "category type", "phân loại hạ tầng", "phân loại thiết bị", "phân loại dịch vụ"
    ],

    # 5. Các trường bổ trợ khác
    "management_port": ["cổng quản trị", "mgmt port", "cổng quản trị port", "management port", "cổng mgmt", "port", "port all", "cổng", "cổng port"],
    "location": ["vị trí", "vị trí tủ rack", "tủ rack", "rack", "location", "datacenter", "vị trí máy chủ dc rack", "vị trí tủ rack datacenter"],
    "user_person": ["người sử dụng", "người dùng", "chủ tài khoản", "user person"],
    "ssh_port": ["cổng ssh", "cổng rdp", "ssh port", "remote port", "cổng kết nối", "cổng kết nối port"],
    "protocol": ["giao thức", "giao thức quản trị", "protocol", "mgmt protocol", "giao thức truy cập"],
    "enable_secret": ["mật khẩu enable", "enable secret", "enable_secret"],
    "model": ["dòng máy", "model", "model thiết bị", "dòng máy model", "hardware model"],
    "serial_number": ["serial", "số serial", "serial number", "service tag", "số serial service tag"],
    "firmware": ["firmware", "phiên bản firmware", "os version", "phiên bản firmware os"],
    "vlan_id": ["vlan", "vlan quản trị", "mgmt vlan", "vlan id", "vlan quản trị vlan id"],
    "server_port": ["cổng vpn", "vpn port", "server port"],
    "tunnel_group_realm": ["nhóm người dùng", "tunnel group", "realm", "nhóm realm profile", "profile"],
    "otp_mechanism": ["cơ chế 2fa", "2fa", "otp", "xác thực 2 bước", "otp mechanism", "cơ chế 2fa otp"],
    "config_file_path": ["đường dẫn config", "file ovpn", "file cấu hình", "đường dẫn file config ovpn conf", "config file path"],
    "preshared_key": ["pre-shared key", "psk", "khóa psk", "khóa pre shared key psk"],
    "wg_client_ip": ["ip wireguard", "wg client ip", "ip client wireguard interface ip"],
    "wg_private_key": ["wireguard private key", "wg private key", "khóa bí mật client wg private key"],
    "wg_public_key": ["wireguard public key", "wg public key", "khóa công khai server wg public key"],
    "wg_allowed_ips": ["allowedips", "wg allowed ips", "dải mạng allowedips"],
    "wg_dns": ["dns vpn", "wg dns", "dns tunnel"],
    "remote_protocol": ["giao thức remote", "remote protocol"],
    "os_type": ["hệ điều hành", "os", "os type", "hđh", "hệ điều hành 31+ os"],
    "cpu_ram_spec": ["cấu hình cpu ram", "cpu ram", "cấu hình", "cấu hình phần cứng cpu ram disk", "specs"],
    "idrac_ip": ["ip idrac", "ip ilo", "idrac ip", "ip quản trị từ xa idrac ilo ipmi", "oob ip"],
    "hypervisor_host": ["máy chủ ảo hóa", "hypervisor", "máy chủ vật lý chứa máy ảo hypervisor"],
    "backup_schedule": ["lịch backup", "lịch sao lưu", "lịch sao lưu backup policy", "backup schedule"],
    "privilege_level": ["cấp độ đặc quyền", "quyền hạn", "privilege level", "cấp độ đặc quyền privilege level"],
    "mfa_backup": ["mfa backup", "mã dự phòng 2fa", "cơ chế 2fa mã dự phòng mfa", "backup codes"],
    "assigned_engineer": ["kỹ sư phụ trách", "kỹ sư phụ trách quản lý", "assigned engineer", "owner"],
    "compliance_scope": ["phạm vi tuân thủ", "phạm vi quản trị domain root cloud", "tiêu chuẩn"],
    "db_engine": ["hệ quản trị csdl", "hệ quản trị csdl db engine", "db engine", "engine"],
    "role_privilege": ["quyền csdl", "quyền hạn csdl role privileges", "role privilege"],
    "charset": ["bảng mã", "bảng mã charset collation", "charset", "collation"],
    "connection_string": ["chuỗi kết nối", "chuỗi kết nối mẫu jdbc connection string", "connection string", "jdbc"],
    "auth_mode": ["cơ chế xác thực sso", "xác thực tập trung sso idp", "auth mode", "sso"],
    "tech_stack": ["công nghệ", "nền tảng công nghệ tech stack", "tech stack"],
    "mail_incoming_server": ["máy chủ nhận thư", "máy chủ nhận thư imap pop3 host", "imap host"],
    "mail_incoming_port_proto": ["cổng nhận thư", "cổng giao thức nhận thư", "imap port"],
    "mail_outgoing_server": ["máy chủ gửi thư", "máy chủ gửi thư smtp host", "smtp host"],
    "mail_outgoing_port_proto": ["cổng gửi thư", "cổng giao thức gửi thư", "smtp port"],
    "mail_auth_mechanism": ["cơ chế xác thực email", "cơ chế xác thực ssl tls oauth2", "xác thực email"],
    "vendor": ["hãng phần mềm", "hãng phát hành vendor", "vendor", "publisher"],
    "license_model": ["mô hình cấp phép", "mô hình cấp phép license model", "license model"],
    "account_email": ["tài khoản gán key", "tài khoản gán key account email", "account email"],
    "master_account": ["tài khoản master", "tài khoản master quản trị pool", "master account"],
    "shared_accounts": ["tài khoản chia sẻ", "danh sách thành viên dùng chung", "shared accounts"],
    "total_seats": ["tổng số máy", "tổng số thiết bị ghế cho phép seats", "total seats", "seats count"],
    "seats_used": ["số máy đã dùng", "số thiết bị đã kích hoạt seats used", "seats used"],
    "certificate_type": ["loại chứng thư", "loại chứng thư ssl", "certificate type"],
    "issuer": ["nhà cấp chứng thư", "nhà cấp phát chứng thư ca", "issuer", "ca"],
    "dns_registrar": ["nhà đăng ký tên miền", "nhà đăng ký tên miền registrar", "dns registrar"],
    "nameservers": ["nameservers", "cặp nameservers dns hosts", "cặp nameserver"]
}

PRIORITY_KEYS = [
    "title", "username", "password", "url", "server_host", "vpn_type", "vpn_client_app",
    "location", "management_port", "user_person", "db_name", "license_key", "key_passphrase",
    "device_category", "service_type", "management_ip", "server_ip", "host_ip", "gateway_url",
    "login_url", "domain_name", "notes", "expiry_date", "category"
]

SHORT_STANDALONE_WORDS = {"email", "user", "port", "host", "app", "sid", "pass", "pwd", "wifi", "name", "ip"}

def clean_header_text(h: str) -> str:
    """Loại bỏ ký tự đặc biệt (*), *, khoảng trắng thừa để so khớp tên cột chính xác."""
    if not h:
        return ""
    s = str(h).strip().lower()
    for char in ["(*)", "*", "(", ")", ":", "-", "/", "\\", "[", "]"]:
        s = s.replace(char, " ")
    return " ".join(s.split())

def map_column_name(raw_header: str) -> str:
    """Ánh xạ tên cột từ file người dùng sang key thuộc tính chuẩn với thứ tự ưu tiên chặt chẽ."""
    clean = clean_header_text(raw_header)
    if not clean:
        return "empty_col"

    # Không nhận diện các cell chứa giá trị dữ liệu rõ ràng làm header
    if any(ext in clean for ext in [".com", ".net", ".vn", ".org", "://"]) or "@" in clean:
        return "data_cell"

    words = set(clean.split())

    # 1. So khớp chính xác tuyệt đối theo danh sách ưu tiên
    for key in PRIORITY_KEYS:
        for a in COLUMN_ALIASES.get(key, []):
            if clean == clean_header_text(a):
                return key

    # 2. So khớp chứa từ khóa (partial match) với kiểm soát từ đơn
    for key in PRIORITY_KEYS:
        for a in COLUMN_ALIASES.get(key, []):
            ca = clean_header_text(a)
            if len(ca) >= 3:
                if ca in SHORT_STANDALONE_WORDS:
                    if ca in words:
                        return key
                elif ca in clean:
                    return key

    # 3. So khớp các thuộc tính mở rộng còn lại
    for key, aliases in COLUMN_ALIASES.items():
        if key in PRIORITY_KEYS:
            continue
        for a in aliases:
            ca = clean_header_text(a)
            if clean == ca:
                return key
            if len(ca) >= 4 and ca in clean:
                return key

    # 4. Heuristic nhận diện Tiêu Đề / Tên nếu bắt đầu bằng 'tên ' hoặc 'ten '
    if clean.startswith("tên ") or clean.startswith("ten ") or clean.startswith("name ") or clean.startswith("title "):
        return "title"

    return clean.replace(" ", "_")

def detect_category(row_data: Dict[str, Any], sheet_name: str = "") -> str:
    """Tự động nhận diện danh mục trong 8 nhóm hạ tầng."""
    s_lower = sheet_name.lower()
    if any(k in s_lower for k in ["vpn", "tunnel", "wireguard", "openvpn"]): return "vpn"
    if any(k in s_lower for k in ["mang", "network", "switch", "router", "firewall", "thiet_bi"]): return "network"
    if any(k in s_lower for k in ["server", "may_chu", "ao_hoa"]): return "server"
    if any(k in s_lower for k in ["database", "csdl"]): return "database"
    if any(k in s_lower for k in ["email", "web", "webapp"]): return "webapp"
    if any(k in s_lower for k in ["license", "ban_quyen", "key"]): return "license"
    if any(k in s_lower for k in ["cert", "ssl", "chung_thu", "domain", "ten_mien"]): return "certificate"
    if any(k in s_lower for k in ["admin", "quan_tri", "root"]): return "admin"

    cat_col = str(row_data.get("category", "")).lower()
    if "vpn" in cat_col: return "vpn"
    if "mạng" in cat_col or "network" in cat_col or "switch" in cat_col or "firewall" in cat_col: return "network"
    if "máy chủ" in cat_col or "server" in cat_col: return "server"
    if "csdl" in cat_col or "database" in cat_col: return "database"
    if "email" in cat_col or "web" in cat_col: return "webapp"
    if "bản quyền" in cat_col or "license" in cat_col: return "license"
    if "chứng thư" in cat_col or "ssl" in cat_col: return "certificate"
    if "quản trị" in cat_col or "admin" in cat_col: return "admin"

    # Nhận diện theo trường đặc thù
    if row_data.get("vpn_type") or row_data.get("wg_client_ip") or row_data.get("vpn_client_app") or row_data.get("preshared_key"):
        return "vpn"
    if row_data.get("device_category") or row_data.get("enable_secret") or row_data.get("vlan_id"):
        return "network"
    if row_data.get("os_type") or row_data.get("idrac_ip") or row_data.get("hypervisor_host"):
        return "server"
    if row_data.get("db_engine") or row_data.get("db_name"):
        return "database"
    if row_data.get("mail_incoming_server") or row_data.get("mail_outgoing_server"):
        return "webapp"
    if row_data.get("license_key") or row_data.get("license_model"):
        return "license"
    if row_data.get("dns_registrar") or row_data.get("nameservers") or row_data.get("certificate_type"):
        return "certificate"
    if row_data.get("privilege_level") or row_data.get("mfa_backup"):
        return "admin"

    # Heuristic từ tiêu đề
    title = str(row_data.get("title", "")).lower()
    if any(k in title for k in ["vpn", "wireguard", "openvpn", "forticlient"]): return "vpn"
    if any(k in title for k in ["switch", "cisco", "fortigate", "router", "ap", "wifi", "firewall"]): return "network"
    if any(k in title for k in ["server", "svr", "ubuntu", "windows server", "esxi", "proxmox"]): return "server"
    if any(k in title for k in ["db", "sql", "oracle", "postgres", "mysql", "redis", "mongodb"]): return "database"
    if any(k in title for k in ["mail", "email", "web", "portal", "hrm", "erp"]): return "webapp"
    if any(k in title for k in ["key", "license", "office", "adobe", "autocad", "windows 11"]): return "license"
    if any(k in title for k in ["ssl", "cert", "domain", "tên miền", "cloudflare"]): return "certificate"

    return "server"

SAMPLE_TEMPLATE_MARKERS = [
    "hoabinhcorp.vn",
    "hoabinh_app_prod",
    "orclpdb1",
    "orclprod",
    "w269n-wfgwx-yvc9b",
    "entadmin@secure2026!",
    "admin@fg2026!",
    "cisco@sec2026!",
    "oracle@root2026!",
    "ceo@pass2026!",
    "ceosecret@2026!"
]

def is_sample_item(it: Dict[str, Any]) -> bool:
    """Kiểm tra xem bản ghi có phải là dữ liệu mẫu placeholder demo của PassDesk hay không."""
    text = (
        it.get("title", "") + " " +
        it.get("username", "") + " " +
        it.get("url", "") + " " +
        it.get("password", "") + " " +
        str(it.get("custom_properties", {}))
    ).lower()
    return any(marker in text for marker in SAMPLE_TEMPLATE_MARKERS)

def parse_excel_or_csv(file_bytes: bytes, filename: str, filter_samples: bool = True) -> List[Dict[str, Any]]:
    """Đọc và chuẩn hóa toàn bộ các hàng từ file Excel hoặc CSV."""
    is_csv = filename.lower().endswith(".csv")
    parsed_items = []

    if is_csv:
        # Decode CSV with universal encodings
        text = None
        for enc in ["utf-8-sig", "utf-8", "windows-1258", "cp1252", "latin-1"]:
            try:
                text = file_bytes.decode(enc)
                break
            except Exception:
                continue
        if text is None:
            text = file_bytes.decode("utf-8", errors="ignore")

        reader = csv.reader(io.StringIO(text))
        rows = list(reader)
        if not rows:
            return []

        headers = [map_column_name(h) for h in rows[0]]
        for row in rows[1:]:
            if not any(str(cell).strip() for cell in row):
                continue
            row_dict = {}
            for i, val in enumerate(row):
                if i < len(headers):
                    key = headers[i]
                    row_dict[key] = str(val).strip()

            item = assemble_entry_item(row_dict, sheet_name="")
            if item.get("title"):
                parsed_items.append(item)

    else:
        # Parse Excel Workbook via openpyxl
        wb = openpyxl.load_workbook(io.BytesIO(file_bytes), data_only=True)
        for sheet_name in wb.sheetnames:
            if any(k in sheet_name.lower() for k in ["huong_dan", "guide", "instruction", "readme"]):
                continue
            ws = wb[sheet_name]
            all_rows = list(ws.iter_rows(values_only=True))
            if not all_rows:
                continue

            if is_multi_section_sheet(all_rows):
                items = parse_multi_section_rows(all_rows, sheet_name=sheet_name)
                parsed_items.extend(items)
            else:
                # First non-empty row as header
                header_idx = -1
                for r_idx, r in enumerate(all_rows):
                    if any(r):
                        header_idx = r_idx
                        break
                if header_idx == -1:
                    continue

                raw_headers = all_rows[header_idx]
                headers = [map_column_name(h) if h is not None else f"col_{i}" for i, h in enumerate(raw_headers)]

                for row in all_rows[header_idx + 1:]:
                    if not any(cell is not None and str(cell).strip() for cell in row):
                        continue
                    row_dict = {}
                    for i, val in enumerate(row):
                        if i < len(headers):
                            key = headers[i]
                            row_dict[key] = str(val).strip() if val is not None else ""

                    item = assemble_entry_item(row_dict, sheet_name=sheet_name)
                    if item.get("title"):
                        parsed_items.append(item)

    # Đánh dấu cờ dữ liệu mẫu
    for it in parsed_items:
        it["is_sample"] = is_sample_item(it)

    # Tự động loại bỏ các dòng mẫu demo nếu file có chứa dữ liệu thực của người dùng
    has_real_items = any(not it["is_sample"] for it in parsed_items)
    if filter_samples and has_real_items:
        parsed_items = [it for it in parsed_items if not it["is_sample"]]

    return parsed_items

def is_banner_row(row: Tuple[Any, ...]) -> Any:
    """Kiểm tra xem dòng có phải là thanh tiêu đề phân đoạn (Section Banner) hay không."""
    cells = [(i, str(c).strip()) for i, c in enumerate(row) if c is not None and str(c).strip()]
    if len(cells) == 1:
        col_idx, val = cells[0]
        txt = val.lower()
        if any(ext in txt for ext in [".net", ".com", ".vn", ".org", ".io", "http", ":", "/"]) or "@" in txt:
            return None
        if col_idx > 1:
            return None
        if any(k in txt for k in ["hệ thống", "he thong", "mục", "phần", "bảng", "danh sách"]):
            return val
        if any(k in txt for k in ["mạng", "wifi", "camera", "server", "máy chủ", "vpn", "email", "database", "csdl", "bản quyền"]):
            return val
    return None

def is_table_header(row: Tuple[Any, ...]) -> bool:
    """Kiểm tra xem dòng có phải là dòng tiêu đề cột của một bảng hay không."""
    cells = [str(c).strip() for c in row if c is not None and str(c).strip()]
    if len(cells) < 2:
        return False
    mapped = [map_column_name(c) for c in cells]
    known = [m for m in mapped if m in PRIORITY_KEYS and m not in ["notes", "empty_col", "data_cell"]]
    has_core = any(m in ["username", "password", "title", "url", "server_host", "vpn_client_app", "vpn_type"] for m in known)
    return len(known) >= 2 and has_core

def is_multi_section_sheet(all_rows: List[Tuple[Any, ...]]) -> bool:
    """Xác định xem sheet có chứa nhiều bảng xếp tầng / banner phân đoạn hay không."""
    banners = sum(1 for r in all_rows if is_banner_row(r))
    return banners >= 1

def parse_multi_section_rows(all_rows: List[Tuple[Any, ...]], sheet_name: str = "") -> List[Dict[str, Any]]:
    """Phân tích các sheet chứa nhiều khối bảng dọc xếp tầng (Multi-Section Stacked Tables)."""
    current_section = ""
    current_category = "server"
    current_headers = None
    context = {}
    items = []

    for r_idx, r in enumerate(all_rows):
        banner = is_banner_row(r)
        if banner:
            current_section = banner
            b_low = banner.lower()
            if "mạng" in b_low or "wifi" in b_low:
                current_category = "network"
            elif "camera" in b_low:
                current_category = "network"
            elif "server" in b_low or "máy chủ" in b_low:
                current_category = "server"
            elif "vpn" in b_low:
                current_category = "vpn"
            elif "email" in b_low or "mail" in b_low:
                current_category = "webapp"
            elif "csdl" in b_low or "database" in b_low:
                current_category = "database"
            elif "bản quyền" in b_low or "license" in b_low:
                current_category = "license"
            elif "chứng thư" in b_low or "domain" in b_low:
                current_category = "certificate"
            else:
                current_category = "server"
            current_headers = None
            context = {}
            continue

        if is_table_header(r):
            current_headers = {i: map_column_name(c) for i, c in enumerate(r) if c is not None and str(c).strip()}
            context = {}
            continue

        if current_headers:
            non_empty = [(i, str(c).strip()) for i, c in enumerate(r) if c is not None and str(c).strip()]
            if not non_empty:
                continue

            # Trường hợp dòng phụ chỉ chứa 1 cell là DDNS / Domain gắn vào thiết bị trước đó
            if len(non_empty) == 1 and items:
                val = non_empty[0][1]
                if any(ext in val.lower() for ext in [".net", ".com", ".vn", ".org", "ddns", "dyndns"]) or re.match(r"^\d+\.\d+\.\d+\.\d+$", val):
                    items[-1]["custom_properties"]["ddns_domain"] = val
                    old_notes = items[-1].get("notes", "")
                    items[-1]["notes"] = (old_notes + f" | DDNS: {val}").strip(" | ")
                    continue

            row_dict = {}
            for idx, val in non_empty:
                if idx in current_headers:
                    row_dict[current_headers[idx]] = val

            if row_dict.get("vpn_client_app"): context["app"] = row_dict["vpn_client_app"]
            if row_dict.get("url"): context["url"] = row_dict["url"]
            if row_dict.get("management_port"): context["port"] = row_dict["management_port"]
            if row_dict.get("location"): context["location"] = row_dict["location"]

            title = row_dict.get("title", "").strip()
            user = row_dict.get("username", "").strip()
            pwd = row_dict.get("password", "").strip()
            url = row_dict.get("url", "").strip() or row_dict.get("server_host", "").strip()
            location = row_dict.get("location", "").strip() or context.get("location", "")
            port = row_dict.get("management_port", "").strip() or context.get("port", "")

            # Heuristic tạo tiêu đề thông minh khi ô tiêu đề bị trống
            if not title:
                if context.get("app") and user:
                    title = f"{context['app']} ({user})"
                elif row_dict.get("user_person"):
                    user_p = row_dict["user_person"]
                    v_type = row_dict.get("vpn_type", "VPN")
                    title = f"VPN {v_type} - {user_p}"
                elif user:
                    title = f"Tài khoản {user}"
                else:
                    title = f"Tài sản R{r_idx+1}"

            # Thêm vị trí vào title nếu thiết bị cùng tên để tránh trùng key KDBX
            if location and location not in title:
                if any(k in title.lower() for k in ["dvr", "switch", "modem", "wifi", "router", "ap"]):
                    title = f"{title} ({location})"

            if not url and context.get("url"):
                url = context["url"]

            row_dict["title"] = title
            row_dict["username"] = user
            row_dict["password"] = pwd
            row_dict["url"] = url
            if location: row_dict["location"] = location
            if port: row_dict["management_port"] = port

            cat = current_category
            if "vpn_type" in row_dict or "ip_wan" in row_dict or "server_host" in row_dict:
                if current_category == "vpn" or "vpn" in str(r).lower() or row_dict.get("vpn_type"):
                    cat = "vpn"

            row_dict["category"] = cat

            item = assemble_entry_item(row_dict, sheet_name=sheet_name or current_section)
            if item.get("title"):
                items.append(item)

    return items

def assemble_entry_item(row_dict: Dict[str, Any], sheet_name: str = "") -> Dict[str, Any]:
    """Tách trường chuẩn KDBX và gom nhóm custom_properties phù hợp với category."""
    cat = detect_category(row_dict, sheet_name=sheet_name)

    title = (row_dict.get("title") or "").strip()
    if not title:
        # Fallback 1: Các trường định danh thay thế
        title = (
            row_dict.get("domain_name") or
            row_dict.get("device_name") or
            row_dict.get("server_name") or
            row_dict.get("hostname") or
            row_dict.get("account_name") or
            ""
        ).strip()
    if not title:
        # Fallback 2: Lấy giá trị của cột không rỗng đầu tiên (trừ mật khẩu và ghi chú)
        for k, v in row_dict.items():
            if k not in ["password", "notes", "expiry_date", "empty_col", "category", "data_cell"] and v and str(v).strip():
                title = str(v).strip()
                break

    username = row_dict.get("username") or ""
    password = row_dict.get("password") or ""
    url = row_dict.get("url") or row_dict.get("server_ip") or row_dict.get("management_ip") or row_dict.get("host_ip") or row_dict.get("gateway_url") or row_dict.get("login_url") or row_dict.get("server_host") or ""
    notes = row_dict.get("notes") or ""
    expiry_date = row_dict.get("expiry_date") or None

    # Thuộc tính chuyên biệt custom_properties
    core_fields = {"title", "username", "password", "url", "notes", "expiry_date", "category"}
    custom_props = {}
    for k, v in row_dict.items():
        if k not in core_fields and v is not None and str(v).strip():
            custom_props[k] = str(v).strip()

    # Đồng bộ các trường đặc thù sang URL / Username / Password nếu còn trống
    if cat == "vpn":
        if not custom_props.get("vpn_type"):
            custom_props["vpn_type"] = "SSL-VPN Web & Client (Fortinet / Cisco / Sophos / Pulse)"
        if not custom_props.get("vpn_client_app"):
            custom_props["vpn_client_app"] = "FortiClient VPN"
        if not url:
            url = custom_props.get("gateway_url") or custom_props.get("server_host") or ""
        if custom_props.get("wg_client_ip") and not username:
            username = custom_props["wg_client_ip"]
        if custom_props.get("wg_private_key") and not password:
            password = custom_props["wg_private_key"]

    elif cat == "network":
        if not custom_props.get("device_category"):
            t_low = title.lower()
            if "switch" in t_low:
                custom_props["device_category"] = "Bộ Chuyển Mạch / Switch (Core/Access)"
            elif "router" in t_low or "modem" in t_low:
                custom_props["device_category"] = "Bộ Định Tuyến / Router / Gateway"
            elif "wifi" in t_low or "ssid" in t_low:
                custom_props["device_category"] = "Điểm Truy Cập Không Dây / WiFi AP"
            elif "camera" in t_low or "dvr" in t_low:
                custom_props["device_category"] = "Hệ Thống Giám Sát / Camera DVR / NVR"
            else:
                custom_props["device_category"] = "Thiết Bị Mạng Hạ Tầng"
        if not url:
            url = custom_props.get("management_ip") or ""

    elif cat == "server":
        if not custom_props.get("os_type"):
            custom_props["os_type"] = "Windows Server / Linux"
        if not url:
            url = custom_props.get("server_ip") or ""

    elif cat == "database":
        if not custom_props.get("db_engine"):
            custom_props["db_engine"] = "PostgreSQL"
        if not url:
            url = custom_props.get("host_ip") or ""

    elif cat == "webapp":
        if not custom_props.get("service_type"):
            custom_props["service_type"] = "Email Doanh Nghiệp (Exchange / M365 / Google / Zimbra)"
        if not url:
            url = custom_props.get("login_url") or ""

    elif cat == "license":
        if not custom_props.get("license_model"):
            custom_props["license_model"] = "1 Key / 1 Thiết bị (Single Device Standalone)"
        if custom_props.get("license_key") and not password:
            password = custom_props["license_key"]

    elif cat == "certificate":
        if not url and custom_props.get("domain_name"):
            url = custom_props["domain_name"]
        if custom_props.get("key_passphrase") and not password:
            password = custom_props["key_passphrase"]

    return {
        "title": title,
        "category": cat,
        "category_type": cat,
        "username": username,
        "password": password,
        "url": url,
        "notes": notes,
        "expiry_date": expiry_date,
        "custom_properties": custom_props
    }

def generate_excel_template() -> io.BytesIO:
    """Tạo Workbook mẫu chuẩn (.xlsx) 10 Sheets với thiết kế Apple macOS 27 trang nhã."""
    wb = openpyxl.Workbook()
    wb.remove(wb.active) # Remove default sheet

    header_fill = PatternFill(start_color="1E293B", end_color="1E293B", fill_type="solid")
    guide_head_fill = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")
    guide_title_fill = PatternFill(start_color="0284C7", end_color="0284C7", fill_type="solid")
    header_font = Font(name="Segoe UI", size=10, bold=True, color="FFFFFF")
    title_font = Font(name="Segoe UI", size=12, bold=True, color="FFFFFF")
    data_font = Font(name="Segoe UI", size=9.5)
    bold_data_font = Font(name="Segoe UI", size=9.5, bold=True)
    border_side = Side(border_style="thin", color="CBD5E1")
    cell_border = Border(left=border_side, right=border_side, top=border_side, bottom=border_side)

    # =========================================================================
    # 0. SHEET HƯỚNG DẪN NHẬP LIỆU (USER GUIDELINES)
    # =========================================================================
    ws_guide = wb.create_sheet(title="00_Huong_Dan_Nhap_Lieu")
    ws_guide.views.sheetView[0].showGridLines = True
    
    ws_guide.append(["HƯỚNG DẪN NHẬP DỮ LIỆU TÀI SẢN & HẠ TẦNG CNTT DOANH NGHIỆP - PASSDESK"])
    ws_guide.append(["Hệ thống tự động nhận diện tiếng Việt/Anh, phân loại vào 8 nhóm hạ tầng KDBX và mã hóa AES-256 / Argon2id."])
    ws_guide.append([])
    
    guide_headers = [
        "Tên Sheet Mẫu",
        "Nhóm Hạ Tầng KDBX",
        "Mô Tả & Loại Tài Sản Phù Hợp",
        "Các Trường Bắt Buộc & Lưu Ý Kỹ Thuật",
        "Ví Dụ Mẫu Điển Hình"
    ]
    ws_guide.append(guide_headers)
    
    guide_rows = [
        ["00_Tong_Hop_Master", "Tất cả 8 nhóm", "Sheet nhập nhanh tổng hợp cho mọi loại thiết bị và tài khoản", "Cột 'Tên Thiết Bị / Tài Sản' bắt buộc. Hệ thống tự động nhận diện danh mục.", "VPN, Firewall, Server, DB, Mail, License, Cert"],
        ["01_Tai_Khoan_VPN", "02_Tai_Khoan_VPN", "SSL-VPN, WireGuard, OpenVPN, IPsec, Tailscale, ZeroTier", "Gateway URL hoặc Máy chủ Host, Tài khoản, Mật khẩu, App kết nối (FortiClient...)", "FortiClient SSL-VPN, WireGuard DevSecOps"],
        ["02_Thiet_Bi_Mang", "01_Thiet_Bi_Mang", "Router, Firewall, Core Switch, Access Switch, WiFi AP", "Tên thiết bị, IP quản trị, Cổng, Giao thức SSH/HTTPS, Enable Secret (Cisco/Fortinet)", "FortiGate 100F, Cisco 9300L, Aruba AP"],
        ["03_May_Chu", "03_May_Chu_Va_Ao_Hoa", "Server Linux, Windows Server, VMware ESXi, Proxmox, Hyper-V", "IP máy chủ, Cổng SSH/RDP, Hệ điều hành (31+ OS), CPU/RAM, IP OOB (iDRAC/iLO)", "Ubuntu 24.04 LTS, Windows Server 2022"],
        ["04_Quan_Tri_He_Thong", "03_Quan_Tri_He_Thong", "Domain Admin Active Directory, Root Linux, Cloud AWS/Azure/GCP", "Tài khoản, Mật khẩu, Cấp đặc quyền, Mã dự phòng MFA/2FA, Kỹ sư phụ trách", "Domain Admin AD, AWS Root Organization"],
        ["05_Co_So_Du_Lieu", "04_Co_So_Du_Lieu", "Oracle, Microsoft SQL Server, PostgreSQL, MySQL, Redis, MongoDB", "IP CSDL, Cổng, Tên Database/SID/PDB, User/Pass, Quyền DBA/App, Connection String", "Oracle 19c Prod, PostgreSQL 16 Main"],
        ["06_Email_Va_Web_App", "05_Dich_Vu_Va_Web_App", "Email M365/Google/Zimbra, Portal ERP, CRM, HRM, Web nội bộ", "Email đăng nhập, Mật khẩu, Server nhận (IMAP) & gửi (SMTP), Port, Cơ chế xác thực", "Mail CEO M365, Portal ERP SAP Business One"],
        ["07_Key_Ban_Quyen", "06_Key_Ban_Quyen_Phan_Mem", "Bản quyền phần mềm 1 key 1 máy, nhiều máy, gán email hoặc chia sẻ user", "Mã Key/Serial, Hãng phát hành, Mô hình cấp phép, Tài khoản Master & số slot (nếu pool)", "Windows Server 2025, M365 E5 Pool 50 Seats"],
        ["08_Chung_Thu_Va_DNS", "07_Chung_Thu_Va_Ten_Mien", "Chứng thư SSL/TLS Wildcard, Tên miền DNS, Registrar", "Tên miền FQDN, Loại chứng thư, Nhà cấp phát CA, Nhà đăng ký, Nameservers, Passphrase", "Wildcard *.hoabinhcorp.vn, Domain Registrar"]
    ]
    for r in guide_rows:
        ws_guide.append(r)

    # =========================================================================
    # 1. SHEET MASTER TỔNG HỢP
    # =========================================================================
    ws_master = wb.create_sheet(title="00_Tong_Hop_Master")
    master_headers = [
        "Phân Loại Hạ Tầng (*)",
        "Tên Thiết Bị / Tài Sản (*)",
        "Tên Đăng Nhập / User",
        "Mật Khẩu / Passphrase / Key",
        "Địa Chỉ IP / Host / URL",
        "Giao Thức / Model / Hệ Điều Hành",
        "Ngày Hết Hạn (YYYY-MM-DD)",
        "Ghi Chú Kỹ Thuật"
    ]
    ws_master.append(master_headers)
    master_samples = [
        ["Tài Khoản & Cấu Hình VPN", "SSL-VPN Fortinet - Kỹ Sư Trưởng IT", "hoabinh_vpn_lead", "Forti@Secure2026!", "https://vpn.hoabinhcorp.vn:10443", "SSL-VPN (FortiClient)", "2027-12-31", "2FA FortiToken Mobile"],
        ["Tài Khoản & Cấu Hình VPN", "WireGuard - Kỹ Sư DevSecOps", "10.8.0.5/32", "c29tZXJhbmRvbXByaXZhdGVrZXk=", "vpn.hoabinhcorp.vn:51820", "WireGuard Client", "", "AllowedIPs: 0.0.0.0/0"],
        ["Thiết Bị Mạng & Phần Cứng", "Firewall Core FortiGate 100F", "admin", "Admin@FG2026!", "192.168.1.1", "FortiOS 7.4.2 (HTTPS 443)", "2028-06-30", "Tủ Rack A01, U12-U14"],
        ["Thiết Bị Mạng & Phần Cứng", "Core Switch Cisco Catalyst 9300L", "admin_net", "Cisco@Sec2026!", "192.168.1.2", "Cisco IOS-XE 17.9.4a (SSH 22)", "", "VLAN 99 Mgmt"],
        ["Máy Chủ & Ảo Hóa", "Database Server Oracle Prod", "root", "Oracle@Root2026!", "10.0.0.50", "Red Hat Enterprise Linux 9.4 (SSH 22)", "", "Dell PowerEdge R750 iDRAC: 10.0.0.51"],
        ["Quản Trị Hệ Thống", "Domain Admin Active Directory", "Administrator", "AdDomain@Sec2026!", "ldap://10.0.0.10:389", "Active Directory Domain Services", "2027-06-30", "MFA Backup: 994821, 582194"],
        ["Cơ Sở Dữ Liệu", "PostgreSQL Main Database", "postgres_app", "DbPass@2026!", "10.0.0.55", "PostgreSQL 16 (Port 5432)", "", "Role Read-Write"],
        ["Email & Dịch Vụ Web", "Hộp Thư Giám Đốc Điều Hành (CEO)", "ceo@hoabinhcorp.vn", "Ceo@Pass2026!", "https://outlook.office.com", "Microsoft 365 Exchange", "", "2FA Microsoft Authenticator"],
        ["Key Bản Quyền / Pool", "Microsoft 365 E5 Enterprise Pool", "admin_ms365", "XXXXX-XXXXX-XXXXX-XXXXX-XXXXX", "admin.microsoft.com", "Gói chia sẻ người dùng (Pool)", "2027-10-15", "Tài khoản master: it@hoabinhcorp.vn, 50 seats"],
        ["Chứng Thư SSL & Tên Miền", "SSL Wildcard *.hoabinhcorp.vn", "admin_dns", "KeyPass@2026!", "hoabinhcorp.vn", "DigiCert Wildcard SSL", "2027-08-30", "Cloudflare DNS Management"]
    ]
    for row in master_samples:
        ws_master.append(row)

    # =========================================================================
    # 2. SHEET CHUYÊN BIỆT: TÀI KHOẢN & CẤU HÌNH VPN
    # =========================================================================
    ws_vpn = wb.create_sheet(title="01_Tai_Khoan_VPN")
    vpn_headers = [
        "Tên Kết Nối VPN (*)",
        "Phân Loại Giao Thức VPN",
        "Phần Mềm Kết Nối (Client App)",
        "Gateway Portal URL",
        "Máy Chủ Host / IP WAN",
        "Cổng (Port)",
        "Tên Đăng Nhập / User",
        "Mật Khẩu",
        "Nhóm / Realm / Profile",
        "Cơ Chế 2FA / OTP",
        "Đường Dẫn File Config (.ovpn / .conf)",
        "Khóa Pre-Shared Key (PSK)",
        "IP Client WireGuard (Interface IP)",
        "Khóa Bí Mật Client (WG Private Key)",
        "Khóa Công Khai Server (WG Public Key)",
        "Dải Mạng AllowedIPs",
        "Ghi Chú Kỹ Thuật"
    ]
    ws_vpn.append(vpn_headers)
    ws_vpn.append([
        "SSL-VPN Fortinet - Kỹ Sư Trưởng IT",
        "SSL-VPN Web & Client (Fortinet / Cisco / Sophos / Pulse)",
        "FortiClient VPN",
        "https://vpn.hoabinhcorp.vn:10443",
        "vpn.hoabinhcorp.vn",
        "10443",
        "hoabinh_vpn_lead",
        "Forti@Secure2026!",
        "/it-admins",
        "FortiToken Mobile / Push",
        "",
        "",
        "",
        "",
        "",
        "",
        "VPN kỹ sư trưởng trực 24/7"
    ])
    ws_vpn.append([
        "WireGuard - Hạ Tầng DevSecOps",
        "WireGuard VPN (High-Speed P2P & Mesh)",
        "WireGuard Client (Official)",
        "",
        "vpn.hoabinhcorp.vn",
        "51820",
        "10.8.0.5/32",
        "",
        "",
        "Không dùng 2FA / OTP",
        "C:\WireGuard\wg0.conf",
        "",
        "10.8.0.5/32",
        "c29tZXJhbmRvbXByaXZhdGVrZXk=",
        "c2VydmVycHVibGlja2V5ZXhhbXBsZQ==",
        "0.0.0.0/0, ::/0",
        "Full tunnel bảo mật cao"
    ])
    ws_vpn.append([
        "OpenVPN Gateway - Chi Nhánh Đà Nẵng",
        "OpenVPN (TCP / UDP Tunnel)",
        "OpenVPN Connect",
        "https://danang-gw.hoabinhcorp.vn:943",
        "danang-gw.hoabinhcorp.vn",
        "1194",
        "openvpn_danang",
        "DanangOpenVPN@2026!",
        "Site-To-Site-Profile",
        "Google Authenticator / TOTP",
        "C:\OpenVPN\danang_client.ovpn",
        "",
        "",
        "",
        "",
        "10.20.0.0/16",
        "Kết nối WAN chi nhánh miền Trung"
    ])

    # =========================================================================
    # 3. SHEET CHUYÊN BIỆT: THIẾT BỊ MẠNG PHẦN CỨNG
    # =========================================================================
    ws_net = wb.create_sheet(title="02_Thiet_Bi_Mang")
    net_headers = [
        "Tên Thiết Bị Mạng (*)",
        "Phân Loại Thiết Bị",
        "Dòng Máy / Model",
        "Phiên Bản Firmware / OS",
        "IP Quản Trị / Host (*)",
        "Cổng Quản Trị (Port)",
        "Giao Thức Quản Trị",
        "Tên Đăng Nhập / User",
        "Mật Khẩu Quản Trị",
        "Mật Khẩu Đặc Quyền Enable / Secret",
        "VLAN Quản Trị (Mgmt VLAN)",
        "Vị Trí Tủ Rack",
        "Ghi Chú"
    ]
    ws_net.append(net_headers)
    ws_net.append([
        "Firewall Core FortiGate 100F",
        "Tường Lửa / Firewall (Next-Gen Firewall)",
        "FortiGate 100F",
        "FortiOS 7.4.2",
        "192.168.1.1",
        "443",
        "HTTPS",
        "admin",
        "Admin@FG2026!",
        "FortiSecret@2026!",
        "VLAN 10",
        "Tủ Rack A01, U12-U14",
        "HA Cluster Active-Passive"
    ])
    ws_net.append([
        "Core Switch Cisco Catalyst 9300L",
        "Switch Chuyển Mạch Lõi (Core / Distribution Switch)",
        "Catalyst 9300L-48P-4X",
        "Cisco IOS-XE 17.9.4a",
        "192.168.1.2",
        "22",
        "SSH",
        "admin_net",
        "Cisco@Sec2026!",
        "CiscoEnableSecret@2026!",
        "VLAN 99",
        "Tủ Rack A01, U15-U16",
        "StackWise-480 x 2 Switch"
    ])
    ws_net.append([
        "Controller WiFi Aruba 7030",
        "Bộ Điều Khiển Không Dây (Wireless Controller / AP)",
        "Aruba 7030 Mobility Controller",
        "ArubaOS 8.10.0.6",
        "192.168.1.10",
        "443",
        "HTTPS",
        "aruba_admin",
        "ArubaPass@2026!",
        "",
        "VLAN 50",
        "Tủ Rack B02, U05",
        "Quản lý 65 bộ AP văn phòng"
    ])

    # =========================================================================
    # 4. SHEET CHUYÊN BIỆT: MÁY CHỦ & ẢO HÓA
    # =========================================================================
    ws_svr = wb.create_sheet(title="03_May_Chu")
    svr_headers = [
        "Tên Máy Chủ (*)",
        "IP Máy Chủ / Host (*)",
        "Cổng Kết Nối (Port)",
        "Giao Thức Truy Cập",
        "Hệ Điều Hành (31+ OS)",
        "Tên Đăng Nhập / User",
        "Mật Khẩu",
        "Cấu Hình CPU / RAM / Disk",
        "IP Quản Trị OOB (iDRAC / iLO)",
        "Máy Chủ Vật Lý (Hypervisor Host)",
        "Lịch Sao Lưu / Backup",
        "Ghi Chú"
    ]
    ws_svr.append(svr_headers)
    ws_svr.append([
        "Web Nginx Production SVR-01",
        "10.0.0.25",
        "22",
        "SSH",
        "Ubuntu Server 24.04 LTS (Noble)",
        "sysadmin",
        "SvrPass@2026!",
        "8 vCPU / 32GB RAM / 500GB NVMe",
        "10.0.0.125",
        "Dell PowerEdge R750",
        "Hàng ngày 02:00 AM Veeam",
        "Load Balancer upstream"
    ])
    ws_svr.append([
        "Domain Controller Primary DC01",
        "10.0.0.10",
        "3389",
        "RDP",
        "Windows Server 2022 Datacenter",
        "Administrator",
        "DcAdminPass@2026!",
        "16 vCPU / 64GB RAM / 1TB RAID10",
        "10.0.0.110",
        "HPE ProLiant DL380 Gen10",
        "Veeam Backup & Replication hàng ngày",
        "FSMO Roles Master"
    ])
    ws_svr.append([
        "Hypervisor ESXi Node 01",
        "10.0.0.2",
        "443",
        "HTTPS",
        "VMware ESXi 8.0 Update 2",
        "root",
        "EsxiRoot@2026!",
        "2x Intel Xeon Gold / 512GB RAM / 20TB SAN",
        "10.0.0.102",
        "Dell PowerEdge R760",
        "Veeam VM Snapshot",
        "vCenter Cluster vSphere"
    ])

    # =========================================================================
    # 5. SHEET CHUYÊN BIỆT: QUẢN TRỊ HỆ THỐNG & ĐẶC QUYỀN
    # =========================================================================
    ws_adm = wb.create_sheet(title="04_Quan_Tri_He_Thong")
    adm_headers = [
        "Tên Tài Khoản Đặc Quyền (*)",
        "Phạm Vi Quản Trị (Domain / Root / Cloud)",
        "Địa Chỉ Truy Cập / URL Portal",
        "Tên Đăng Nhập / User (*)",
        "Mật Khẩu Quản Trị",
        "Cấp Độ Đặc Quyền (Privilege Level)",
        "Mã Dự Phòng 2FA / MFA Backup Codes",
        "Kỹ Sư Phụ Trách (Owner)",
        "Tiêu Chuẩn Tuân Thủ (Compliance Scope)",
        "Ngày Cần Đổi Pass (YYYY-MM-DD)",
        "Ghi Chú"
    ]
    ws_adm.append(adm_headers)
    ws_adm.append([
        "Enterprise Admin Active Directory",
        "Domain / Active Directory (On-Premises)",
        "dc01.hoabinhcorp.local",
        "ent_admin_sec",
        "EntAdmin@Secure2026!",
        "Enterprise Admin (Toàn Quyền Tập Đoàn)",
        "MFA Backup: 182746, 839201, 748291",
        "Trần Văn B (Trưởng Ban ANTT)",
        "ISO 27001 / SOC 2 Type II",
        "2027-06-30",
        "Tài khoản cấp cao nhất hạ tầng on-prem"
    ])
    ws_adm.append([
        "AWS Cloud Root Account",
        "Cloud Infrastructure (AWS / Azure / GCP)",
        "https://signin.aws.amazon.com/console",
        "cloud-admin@hoabinhcorp.vn",
        "AwsRoot@Master2026!",
        "Root Account / Organization Owner",
        "Hardware YubiKey 5 NFC Token",
        "Lê Hoàng C (Lead Cloud Architect)",
        "PCI-DSS / CIS Benchmark Level 2",
        "2027-12-31",
        "Quản lý 12 AWS Accounts trong Organization"
    ])
    ws_adm.append([
        "Linux JumpHost Root Key",
        "Root Linux / Bastion Server JumpHost",
        "ssh://jump.hoabinhcorp.vn:2222",
        "root",
        "JumpRootPass@2026!",
        "Root Superuser",
        "Google Authenticator 2FA",
        "Phạm Minh D (DevSecOps Lead)",
        "Chính sách nội bộ công ty",
        "2027-03-31",
        "Cổng vào duy nhất hệ thống Production"
    ])

    # =========================================================================
    # 6. SHEET CHUYÊN BIỆT: CƠ SỞ DỮ LIỆU
    # =========================================================================
    ws_db = wb.create_sheet(title="05_Co_So_Du_Lieu")
    db_headers = [
        "Tên CSDL / Hệ Thống (*)",
        "Hệ Quản Trị CSDL (DB Engine)",
        "IP Máy Chủ CSDL (*)",
        "Cổng CSDL (Port)",
        "Tên Database / Oracle SID / PDB",
        "Tên Đăng Nhập / User",
        "Mật Khẩu",
        "Cấp Quyền (Role / Privilege)",
        "Bảng Mã (Charset / Collation)",
        "Chuỗi Kết Nối Mẫu (JDBC / URI)",
        "Lịch Backup CSDL",
        "Ghi Chú"
    ]
    ws_db.append(db_headers)
    ws_db.append([
        "Oracle Core Banking & ERP Production",
        "Oracle Database (19c / 21c / RAC)",
        "10.0.0.50",
        "1521",
        "ORCLPDB1 (SID: ORCLPROD)",
        "sys as sysdba",
        "OracleDba@2026!",
        "DBA / SYS / SA (Toàn Quyền Quản Trị)",
        "AL32UTF8",
        "jdbc:oracle:thin:@//10.0.0.50:1521/ORCLPDB1",
        "RMAN Backup Full 01:00 AM hàng ngày",
        "Oracle RAC 2-Node Active-Active"
    ])
    ws_db.append([
        "PostgreSQL Main Database App",
        "PostgreSQL (Version 16 / 15 / 14)",
        "10.0.0.55",
        "5432",
        "hoabinh_app_prod",
        "postgres_app",
        "PgSecurePass@2026!",
        "Read-Write (Ứng dụng)",
        "UTF8",
        "postgresql://postgres_app:pass@10.0.0.55:5432/hoabinh_app_prod",
        "pg_dump hàng đêm + WAL archiving",
        "Hỗ trợ ứng dụng di động & Portal"
    ])
    ws_db.append([
        "MS SQL Server Kho Kế Toán & Nhân Sự",
        "Microsoft SQL Server (2022 / 2019 / 2016)",
        "10.0.0.60",
        "1433",
        "KETOAN_NHANSU_PROD",
        "sa",
        "SqlSaPass@2026!",
        "DBA / SYS / SA (Toàn Quyền Quản Trị)",
        "SQL_Latin1_General_CP1_CI_AS",
        "Server=10.0.0.60,1433;Database=KETOAN_NHANSU_PROD;User Id=sa;",
        "Full Backup chủ nhật, Diff 12:00 trưa hàng ngày",
        "AlwaysOn High Availability Group"
    ])

    # =========================================================================
    # 7. SHEET CHUYÊN BIỆT: EMAIL & DỊCH VỤ WEB
    # =========================================================================
    ws_mail = wb.create_sheet(title="06_Email_Va_Web_App")
    mail_headers = [
        "Tên Dịch Vụ / Hộp Thư (*)",
        "Phân Loại Dịch Vụ",
        "URL Đăng Nhập / Web Portal",
        "Tên Đăng Nhập / Email (*)",
        "Mật Khẩu",
        "Máy Chủ Nhận Thư (IMAP / POP3 Host)",
        "Cổng Nhận Thư & Giao Thức",
        "Máy Chủ Gửi Thư (SMTP Host)",
        "Cổng Gửi Thư & Giao Thức",
        "Cơ Chế Xác Thực Email",
        "Nền Tảng / Vendor",
        "Ghi Chú"
    ]
    ws_mail.append(mail_headers)
    ws_mail.append([
        "Hộp Thư Giám Đốc Điều Hành (CEO)",
        "Email Doanh Nghiệp (Exchange / M365 / Google / Zimbra)",
        "https://outlook.office.com",
        "ceo@hoabinhcorp.vn",
        "CeoSecret@2026!",
        "outlook.office365.com",
        "IMAP 993 (SSL/TLS)",
        "smtp.office365.com",
        "SMTP 587 (STARTTLS)",
        "Mật khẩu ứng dụng (App Password / 2FA)",
        "Microsoft 365 Exchange Online",
        "2FA Microsoft Authenticator bắt buộc"
    ])
    ws_mail.append([
        "Hộp Thư Kỹ Thuật IT Support",
        "Email Doanh Nghiệp (Exchange / M365 / Google / Zimbra)",
        "https://mail.hoabinhcorp.vn",
        "support@hoabinhcorp.vn",
        "SupportPass@2026!",
        "mail.hoabinhcorp.vn",
        "IMAP 993 (SSL/TLS)",
        "mail.hoabinhcorp.vn",
        "SMTP 465 (SSL/TLS)",
        "Mật khẩu thông thường (Plain Password)",
        "Zimbra Collaboration Suite 10",
        "Mail server on-prem văn phòng tập đoàn"
    ])
    ws_mail.append([
        "Hệ Thống ERP Doanh Nghiệp",
        "Cổng Thông Tin / Portal Nội Bộ (HRM / CRM / ERP)",
        "https://erp.hoabinhcorp.vn",
        "erp_admin",
        "ErpAdminPass@2026!",
        "",
        "",
        "",
        "",
        "SSO SAML 2.0 / OIDC",
        "SAP Business One / Odoo 17",
        "Đăng nhập qua SSO Azure Entra ID"
    ])

    # =========================================================================
    # 8. SHEET CHUYÊN BIỆT: KEY BẢN QUYỀN PHẦN MỀM
    # =========================================================================
    ws_lic = wb.create_sheet(title="07_Key_Ban_Quyen")
    lic_headers = [
        "Tên Phần Mềm / Bản Quyền (*)",
        "Hãng Phát Hành (Vendor)",
        "Mô Hình Cấp Phép (License Model)",
        "Mã Key Kích Hoạt (License Key / Serial)",
        "Tài Khoản Gán Key (Account Email)",
        "Tài Khoản Master Quản Trị Pool",
        "Số Lượng Máy / Ghế Cho Phép (Seats)",
        "URL Kích Hoạt / Portal Quản Lý",
        "Ngày Hết Hạn / Gia Hạn (YYYY-MM-DD)",
        "Ghi Chú"
    ]
    ws_lic.append(lic_headers)
    ws_lic.append([
        "Windows Server 2025 Datacenter (16 Core)",
        "Microsoft Corporation",
        "1 Key / Nhiều Thiết Bị (Multi-device / KMS / MAK)",
        "W269N-WFGWX-YVC9B-4J6C9-T83GX",
        "",
        "",
        "10 máy chủ vật lý",
        "https://admin.microsoft.com/vlsc",
        "2028-12-31",
        "Key MAK kích hoạt cụm máy chủ ảo hóa"
    ])
    ws_lic.append([
        "Microsoft 365 E5 Enterprise Pool Bản Quyền",
        "Microsoft Corporation",
        "Gói Chia Sẻ Người Dùng (Pool) - Có Tài Khoản Master",
        "M365-E5-ENT-POOL-LICENSE-9921",
        "nhanvien01@hoabinhcorp.vn, nhanvien02...",
        "it-master@hoabinhcorp.vn (Tài khoản Quản trị Pool)",
        "50 tài khoản",
        "https://portal.office.com",
        "2027-10-15",
        "Tài khoản master quản trị cấp quyền cho 50 user"
    ])
    ws_lic.append([
        "Autodesk AutoCAD 2025 Architecture",
        "Autodesk Inc",
        "Gán Trực Tiếp Vào Tài Khoản Email (Account-bound)",
        "567-89012345",
        "kien-truc-su@hoabinhcorp.vn",
        "",
        "1 tài khoản / 2 máy tính",
        "https://manage.autodesk.com",
        "2027-05-20",
        "Bản quyền cho phòng thiết kế kiến trúc"
    ])

    # =========================================================================
    # 9. SHEET CHUYÊN BIỆT: CHỨNG THƯ SSL & TÊN MIỀN DNS
    # =========================================================================
    ws_cert = wb.create_sheet(title="08_Chung_Thu_Va_DNS")
    cert_headers = [
        "Tên Miền / Chứng Thư (*)",
        "Loại Chứng Thư SSL",
        "Nhà Cấp Phát Chứng Thư (CA)",
        "Tên Miền FQDN / SANs",
        "Mật Khẩu Khóa Riêng (Key Passphrase)",
        "Nhà Đăng Ký Tên Miền (Registrar)",
        "Máy Chủ DNS (Nameservers)",
        "Tài Khoản Quản Trị Tên Miền",
        "Mật Khẩu Portal Quản Trị",
        "Ngày Hết Hạn (YYYY-MM-DD)",
        "Ghi Chú Kỹ Thuật"
    ]
    ws_cert.append(cert_headers)
    ws_cert.append([
        "SSL Wildcard *.hoabinhcorp.vn",
        "Wildcard SSL (*.domain.com)",
        "DigiCert Global Root CA",
        "*.hoabinhcorp.vn, hoabinhcorp.vn",
        "SslKeyPassphrase@2026!",
        "",
        "",
        "",
        "",
        "2027-08-30",
        "Cài đặt trên Reverse Proxy Nginx & FortiGate SSL-VPN"
    ])
    ws_cert.append([
        "Tên Miền Chính hoabinhcorp.vn",
        "Domain Registrar & Quản Trị DNS",
        "VNNIC / Bộ Thông Tin & Truyền Thông",
        "hoabinhcorp.vn",
        "",
        "Công Ty Cổ Phần Mắt Bão (MatBao)",
        "ns1.cloudflare.com, ns2.cloudflare.com",
        "dns-admin@hoabinhcorp.vn",
        "DnsMatBao@2026!",
        "2028-04-15",
        "DNS proxy qua Cloudflare Pro (WAF, CDN, DDoS protection)"
    ])

    # =========================================================================
    # ĐỊNH DẠNG TẤT CẢ SHEETS (APPLE MACOS 27 VIBRANT GLASS STYLING)
    # =========================================================================
    all_data_sheets = [ws_master, ws_vpn, ws_net, ws_svr, ws_adm, ws_db, ws_mail, ws_lic, ws_cert]
    
    # 1. Format Sheet Guide
    ws_guide.column_dimensions["A"].width = 24
    ws_guide.column_dimensions["B"].width = 26
    ws_guide.column_dimensions["C"].width = 45
    ws_guide.column_dimensions["D"].width = 48
    ws_guide.column_dimensions["E"].width = 35

    # Style Title Row 1
    c1 = ws_guide.cell(row=1, column=1)
    c1.font = title_font
    c1.fill = guide_title_fill
    c1.alignment = Alignment(vertical="center")
    ws_guide.merge_cells("A1:E1")
    ws_guide.row_dimensions[1].height = 28

    # Style Subtitle Row 2
    c2 = ws_guide.cell(row=2, column=1)
    c2.font = Font(name="Segoe UI", size=10, italic=True, color="64748B")
    c2.alignment = Alignment(vertical="center")
    ws_guide.merge_cells("A2:E2")
    ws_guide.row_dimensions[2].height = 20

    # Style Guide Table Headers Row 4
    ws_guide.row_dimensions[4].height = 26
    for col_idx in range(1, 6):
        cell = ws_guide.cell(row=4, column=col_idx)
        cell.fill = guide_head_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = cell_border

    # Style Guide Table Data Rows
    for row_idx in range(5, ws_guide.max_row + 1):
        ws_guide.row_dimensions[row_idx].height = 24
        for col_idx in range(1, 6):
            cell = ws_guide.cell(row=row_idx, column=col_idx)
            cell.font = bold_data_font if col_idx in [1, 2] else data_font
            cell.border = cell_border
            cell.alignment = Alignment(vertical="center", wrap_text=True)

    # 2. Format All Data Sheets
    for ws in all_data_sheets:
        ws.views.sheetView[0].showGridLines = True
        ws.row_dimensions[1].height = 28

        # Style Header
        for col_idx in range(1, ws.max_column + 1):
            cell = ws.cell(row=1, column=col_idx)
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            cell.border = cell_border
        
        # Style Data Rows
        for row_idx in range(2, ws.max_row + 1):
            ws.row_dimensions[row_idx].height = 22
            for col_idx in range(1, ws.max_column + 1):
                c = ws.cell(row=row_idx, column=col_idx)
                c.font = data_font
                c.border = cell_border
                c.alignment = Alignment(vertical="center")

        # Auto fit column widths
        for col in ws.columns:
            max_len = max(len(str(cell.value or "")) for cell in col)
            col_letter = get_column_letter(col[0].column)
            ws.column_dimensions[col_letter].width = min(max(max_len + 4, 15), 45)

    output = io.BytesIO()
    wb.save(output)
    output.seek(0)
    return output


def export_client_to_book1_excel(
    client_group_or_records: Any,
    master_password: Optional[str] = None,
    client_name: str = ""
) -> io.BytesIO:
    """
    Xuất cấu trúc hạ tầng IT của khách hàng thành tệp Excel (.xlsx) chuẩn cấu trúc Book1:
    - Bố cục bảng dọc xếp tầng: HỆ THỐNG MẠNG - WIFI, HỆ THỐNG CAMERA, HỆ THỐNG SERVER, HỆ THỐNG VPN, HỆ THỐNG EMAIL...
    - Mật khẩu các tài sản được giải mã nguyên gốc (plaintext) cho mục đích bàn giao / quản trị.
    - Toàn bộ file Excel được đặt mật khẩu mã hóa bảo vệ (MS-OFFCRYPTO Agile Encryption AES-256)
      bằng Master Password của kho dữ liệu KDBX. Khi mở file trên Microsoft Excel, Excel sẽ yêu cầu nhập mật khẩu.
    """
    from src.core.vault_session import classify_category

    # 1. Trích xuất danh sách bản ghi và xác định tên khách hàng
    raw_items = []
    if hasattr(client_group_or_records, "subgroups") or hasattr(client_group_or_records, "name"):
        grp = client_group_or_records
        if not client_name:
            client_name = grp.name.replace("KhachHang_", "").replace("_", " ").strip()
        
        # Lấy các entry trực thuộc
        for e in grp.entries:
            raw_items.append({
                "title": (e.title or "").strip(),
                "username": (e.username or "").strip(),
                "password": e.password or "",
                "url": (e.url or "").strip(),
                "notes": e.notes or "",
                "props": dict(e.custom_properties or {}),
                "cat": "general",
                "grp_name": grp.name
            })
            
        # Lấy các entry trong từng phân nhóm con
        for sub in grp.subgroups:
            sub_cat = classify_category(sub.name)
            for e in sub.entries:
                raw_items.append({
                    "title": (e.title or "").strip(),
                    "username": (e.username or "").strip(),
                    "password": e.password or "",
                    "url": (e.url or "").strip(),
                    "notes": e.notes or "",
                    "props": dict(e.custom_properties or {}),
                    "cat": sub_cat,
                    "grp_name": sub.name
                })
    elif isinstance(client_group_or_records, list):
        if not client_name:
            client_name = "KHACH HANG"
        for r in client_group_or_records:
            raw_items.append({
                "title": (r.get("title") or "").strip(),
                "username": (r.get("username") or "").strip(),
                "password": r.get("password") or "",
                "url": (r.get("url") or "").strip(),
                "notes": r.get("notes") or "",
                "props": dict(r.get("custom_properties") or r.get("props") or {}),
                "cat": r.get("category") or r.get("cat") or "network",
                "grp_name": r.get("group_name") or r.get("grp_name") or ""
            })

    # 2. Khởi tạo Workbook và Styles theo chuẩn Book1
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Sheet1"
    ws.views.sheetView[0].showGridLines = True

    font_name = "Times New Roman"
    title_font = Font(name=font_name, size=20, bold=True, color="1E293B")
    subtitle_font = Font(name=font_name, size=11, italic=True, color="475569")
    banner_font = Font(name=font_name, size=14, bold=True, color="FFFFFF")
    tbl_head_font = Font(name=font_name, size=12, bold=True, color="0F172A")
    data_font = Font(name=font_name, size=11, bold=False, color="1E293B")
    data_bold_font = Font(name=font_name, size=11, bold=True, color="1E293B")
    pwd_font = Font(name="Consolas", size=11, bold=True, color="0F172A")

    banner_fill = PatternFill(start_color="1E3A8A", end_color="1E3A8A", fill_type="solid") # Dark Corporate Blue
    tbl_head_fill = PatternFill(start_color="E2E8F0", end_color="E2E8F0", fill_type="solid") # Clean slate header
    sub_head_fill = PatternFill(start_color="CBD5E1", end_color="CBD5E1", fill_type="solid") # Light slate for sub-tables

    thin_border = Border(
        left=Side(style='thin', color='CBD5E1'),
        right=Side(style='thin', color='CBD5E1'),
        top=Side(style='thin', color='CBD5E1'),
        bottom=Side(style='thin', color='CBD5E1')
    )

    # Dòng 1: Banner Tiêu Đề Lớn
    ws.merge_cells("A1:F1")
    ws.row_dimensions[1].height = 36
    c1 = ws["A1"]
    c1.value = f"QUẢN LÝ HỆ THỐNG IT - {client_name.upper()}"
    c1.font = title_font
    c1.alignment = Alignment(horizontal="center", vertical="center")

    # Dòng 2: Khoảng cách
    ws.row_dimensions[2].height = 10

    # Dòng 3: Thời điểm cập nhật
    ws.merge_cells("D3:F3")
    ws.row_dimensions[3].height = 20
    c3 = ws["D3"]
    c3.value = f"Update date: {datetime.now().strftime('%d/%m/%Y')}"
    c3.font = subtitle_font
    c3.alignment = Alignment(horizontal="right", vertical="center")

    # 3. Phân loại các mục thành các nhóm nghiệp vụ Book1
    net_devices = []
    wifi_items = []
    cam_devices = []
    cam_apps = []
    servers = []
    vpns = []
    emails = []
    databases = []
    cloud_apps = []
    licenses_certs = []
    others = []

    for item in raw_items:
        title = item["title"]
        props = item["props"]
        cat = item["cat"]
        grp_name = item["grp_name"]
        u_name = item["username"]
        pwd_val = item["password"]
        url_val = item["url"]
        dev_cat = (props.get("device_category") or "").strip()
        vpn_client = (props.get("vpn_client_app") or "").strip()

        # WiFi
        if "WIFI" in title.upper() or "SSID" in title.upper() or (not u_name and not url_val and pwd_val and cat == "network"):
            wifi_items.append(item)
        # Camera Apps (IVMS-4200, SmartPSS...)
        elif "IVMS" in title.upper() or "IVMS" in vpn_client.upper() or vpn_client == "IVMS-4200":
            cam_apps.append(item)
        # Camera Devices
        elif "CAMERA" in dev_cat.upper() or "DVR" in title.upper() or "CAMERA" in title.upper() or "NVR" in title.upper():
            cam_devices.append(item)
        # Network Devices
        elif cat == "network" or "mạng" in dev_cat.lower() or "switch" in dev_cat.lower() or "router" in dev_cat.lower() or "MODEM" in title.upper() or "SWITCH" in title.upper():
            net_devices.append(item)
        # Servers
        elif cat == "server" or "SERVER" in title.upper() or "NAS" in title.upper() or "ESXI" in title.upper() or "PROXMOX" in title.upper():
            servers.append(item)
        # VPN
        elif cat == "vpn" or "VPN" in title.upper() or "OVPN" in title.upper() or "L2TP" in title.upper():
            vpns.append(item)
        # Email
        elif cat in ["mail", "email"] or "EMAIL" in title.upper() or "@" in u_name:
            emails.append(item)
        # Databases
        elif cat == "database" or "csdl" in grp_name.lower() or "database" in grp_name.lower():
            databases.append(item)
        # Licenses & SSL
        elif cat in ["license", "certificate"] or "ban_quyen" in grp_name.lower() or "ssl" in grp_name.lower():
            licenses_certs.append(item)
        # Cloud & Web
        elif cat in ["webapp", "admin"] or "cloud" in grp_name.lower() or "dich_vu" in grp_name.lower():
            cloud_apps.append(item)
        else:
            others.append(item)

    current_row = 4

    def add_section_banner(banner_text: str):
        nonlocal current_row
        ws.row_dimensions[current_row].height = 28
        ws.merge_cells(start_row=current_row, start_column=1, end_row=current_row, end_column=6)
        cell = ws.cell(row=current_row, column=1, value=banner_text)
        cell.font = banner_font
        cell.fill = banner_fill
        cell.alignment = Alignment(horizontal="left", vertical="center", indent=1)
        current_row += 1

    def add_table_header(headers: list, fill=tbl_head_fill):
        nonlocal current_row
        ws.row_dimensions[current_row].height = 24
        for col_idx, h in enumerate(headers, 1):
            cell = ws.cell(row=current_row, column=col_idx, value=h)
            cell.font = tbl_head_font
            cell.fill = fill
            cell.border = thin_border
            cell.alignment = Alignment(horizontal="center", vertical="center")
        current_row += 1

    def add_data_row(values: list, is_pwd_col_last=True):
        nonlocal current_row
        ws.row_dimensions[current_row].height = 22
        for col_idx, val in enumerate(values, 1):
            cell = ws.cell(row=current_row, column=col_idx, value=val)
            cell.border = thin_border
            if is_pwd_col_last and col_idx == len(values) and val:
                cell.font = pwd_font
                cell.alignment = Alignment(horizontal="center", vertical="center")
            elif col_idx in [1, 4]: # Vị trí, Port
                cell.font = data_font
                cell.alignment = Alignment(horizontal="center", vertical="center")
            else:
                cell.font = data_font
                cell.alignment = Alignment(horizontal="left", vertical="center")
        current_row += 1

    # 1. HỆ THỐNG MẠNG - WIFI
    if net_devices or wifi_items or not (cam_devices or servers or vpns):
        add_section_banner("HỆ THỐNG MẠNG - WIFI")
        add_table_header(["VỊ TRÍ", "Tên thiết bị", "Địa chỉ IP", "Port", "Username", "Password"])
        for r in net_devices:
            props = r["props"]
            loc = props.get("location") or ""
            title = r["title"]
            if not loc and "(" in title and ")" in title:
                loc = title.split("(")[-1].replace(")", "").strip()
            clean_title = title.split("(")[0].strip() if "(" in title else title
            port = props.get("management_port") or props.get("port") or ""
            try:
                port = int(port)
            except Exception:
                pass
            add_data_row([loc, clean_title, r["url"], port, r["username"], r["password"]])

        if wifi_items:
            # Subtable WiFi chuẩn Book 1
            ws.row_dimensions[current_row].height = 22
            ws.cell(row=current_row, column=5, value="SSID").font = tbl_head_font
            ws.cell(row=current_row, column=5).fill = sub_head_fill
            ws.cell(row=current_row, column=5).border = thin_border
            ws.cell(row=current_row, column=5).alignment = Alignment(horizontal="center", vertical="center")

            ws.cell(row=current_row, column=6, value="PassPhare").font = tbl_head_font
            ws.cell(row=current_row, column=6).fill = sub_head_fill
            ws.cell(row=current_row, column=6).border = thin_border
            ws.cell(row=current_row, column=6).alignment = Alignment(horizontal="center", vertical="center")
            current_row += 1

            for w in wifi_items:
                ws.row_dimensions[current_row].height = 20
                c_ssid = ws.cell(row=current_row, column=5, value=w["title"])
                c_ssid.font = data_bold_font
                c_ssid.border = thin_border
                c_ssid.alignment = Alignment(horizontal="left", vertical="center")

                c_pass = ws.cell(row=current_row, column=6, value=w["password"])
                c_pass.font = pwd_font
                c_pass.border = thin_border
                c_pass.alignment = Alignment(horizontal="center", vertical="center")
                current_row += 1

        current_row += 1 # Dòng trống phân cách

    # 2. HỆ THỐNG CAMERA
    if cam_devices or cam_apps:
        add_section_banner("HỆ THỐNG CAMERA")
        add_table_header(["VỊ TRÍ", "Tên thiết bị", "Địa chỉ IP", "Port", "Username", "Password"])
        for r in cam_devices:
            props = r["props"]
            loc = props.get("location") or ""
            title = r["title"]
            if not loc and "(" in title and ")" in title:
                loc = title.split("(")[-1].replace(")", "").strip()
            clean_title = title.split("(")[0].strip() if "(" in title else title
            port = props.get("management_port") or props.get("port") or ""
            try:
                port = int(port)
            except Exception:
                pass
            add_data_row([loc, clean_title, r["url"], port, r["username"], r["password"]])

            ddns = props.get("ddns_domain")
            if ddns:
                ws.row_dimensions[current_row].height = 20
                c_ddns = ws.cell(row=current_row, column=3, value=ddns)
                c_ddns.font = data_bold_font
                c_ddns.alignment = Alignment(horizontal="left", vertical="center")
                current_row += 1

        if cam_apps:
            # Subtable Camera App chuẩn Book 1
            ws.row_dimensions[current_row].height = 22
            headers = ["", "App", "Địa chỉ IP", "Port", "Username", "Password"]
            for col_idx, h in enumerate(headers, 1):
                if h:
                    cell = ws.cell(row=current_row, column=col_idx, value=h)
                    cell.font = tbl_head_font
                    cell.fill = sub_head_fill
                    cell.border = thin_border
                    cell.alignment = Alignment(horizontal="center", vertical="center")
            current_row += 1

            for ca in cam_apps:
                props = ca["props"]
                app_name = props.get("vpn_client_app") or "IVMS-4200"
                port = props.get("management_port") or props.get("port") or ""
                try:
                    port = int(port)
                except Exception:
                    pass
                add_data_row(["", app_name, ca["url"], port, ca["username"], ca["password"]])

        current_row += 1 # Dòng trống phân cách

    # 3. HỆ THỐNG SERVER
    if servers:
        add_section_banner("HỆ THỐNG SERVER")
        add_table_header(["VỊ TRÍ", "Tên Server", "Địa chỉ IP", "Port", "Username", "Passoword"])
        for r in servers:
            props = r["props"]
            loc = props.get("location") or "Server Room"
            title = r["title"]
            port = props.get("management_port") or props.get("port") or ""
            try:
                port = int(port)
            except Exception:
                pass
            add_data_row([loc, title, r["url"], port, r["username"], r["password"]])
        current_row += 1 # Dòng trống phân cách

    # 4. HỆ THỐNG VPN
    if vpns:
        add_section_banner("HỆ THỐNG VPN")
        add_table_header(["VỊ TRÍ", "IP WAN", "Người sử dụng", "Cơ chế", "Username", "Password"])
        for r in vpns:
            props = r["props"]
            loc = props.get("location") or "Server Room"
            ip_wan = props.get("server_host") or r["url"] or ""
            user_person = props.get("user_person") or ""
            vpn_mech = props.get("vpn_type") or "OVPN"
            add_data_row([loc, ip_wan, user_person, vpn_mech, r["username"], r["password"]])
        current_row += 1 # Dòng trống phân cách

    # 5. HỆ THỐNG EMAIL
    if emails:
        add_section_banner("HỆ THỐNG EMAIL")
        add_table_header(["VỊ TRÍ", "Địa chỉ email", "Người sử dụng", "Server mail", "Port all", "Password"])
        for r in emails:
            props = r["props"]
            loc = props.get("location") or "Office"
            email_addr = r["username"] or r["title"] or ""
            user_person = props.get("user_person") or ""
            mail_server = props.get("server_host") or r["url"] or ""
            port = props.get("management_port") or props.get("port") or ""
            add_data_row([loc, email_addr, user_person, mail_server, port, r["password"]])
        current_row += 1

    # 6. HỆ THỐNG CƠ SỞ DỮ LIỆU (NẾU CÓ)
    if databases:
        add_section_banner("HỆ THỐNG CƠ SỞ DỮ LIỆU")
        add_table_header(["VỊ TRÍ", "Tên Database / SID", "Địa chỉ IP / Host", "Port", "Username", "Password"])
        for r in databases:
            props = r["props"]
            loc = props.get("location") or "Server Room"
            db_name = props.get("db_name") or r["title"]
            port = props.get("management_port") or props.get("port") or ""
            add_data_row([loc, db_name, r["url"], port, r["username"], r["password"]])
        current_row += 1

    # 7. HỆ THỐNG DỊCH VỤ WEB & CLOUD (NẾU CÓ)
    if cloud_apps:
        add_section_banner("HỆ THỐNG DỊCH VỤ WEB & CLOUD")
        add_table_header(["Phân loại", "Tên dịch vụ / Hệ thống", "URL truy cập / Portal", "Cổng", "Username", "Password"])
        for r in cloud_apps:
            props = r["props"]
            srv_type = props.get("service_type") or "Web App"
            port = props.get("management_port") or props.get("port") or ""
            add_data_row([srv_type, r["title"], r["url"], port, r["username"], r["password"]])
        current_row += 1

    # 8. HỆ THỐNG BẢN QUYỀN & CHỨNG THƯ SỐ (NẾU CÓ)
    if licenses_certs:
        add_section_banner("HỆ THỐNG BẢN QUYỀN & CHỨNG THƯ SỐ")
        add_table_header(["Phân loại", "Tên tài sản / Tên miền", "Key bản quyền / SSL Passphrase", "Ngày hết hạn", "Username", "Password"])
        for r in licenses_certs:
            props = r["props"]
            key_val = props.get("license_key") or props.get("key_passphrase") or ""
            exp_date = props.get("expiry_date") or ""
            add_data_row([r["cat"].upper(), r["title"], key_val, exp_date, r["username"], r["password"]])
        current_row += 1

    # 9. HỆ THỐNG KHÁC (NẾU CÓ)
    if others:
        add_section_banner("HỆ THỐNG HẠ TẦNG KHÁC")
        add_table_header(["Phân loại", "Tên tài sản", "Địa chỉ URL / Host", "Port", "Tài khoản", "Mật khẩu"])
        for r in others:
            props = r["props"]
            cat = r["cat"] or "Khác"
            port = props.get("management_port") or props.get("port") or ""
            add_data_row([cat, r["title"], r["url"], port, r["username"], r["password"]])

    # Tự động điều chỉnh độ rộng cột
    col_widths = {
        "A": 18,
        "B": 28,
        "C": 26,
        "D": 12,
        "E": 28,
        "F": 30
    }
    for col_letter, width in col_widths.items():
        ws.column_dimensions[col_letter].width = width

    # Lưu workbook vào bộ đệm RAM
    raw_bio = io.BytesIO()
    wb.save(raw_bio)
    raw_bio.seek(0)

    # Đặt mật khẩu mã hóa MS-OFFCRYPTO bảo vệ toàn bộ tệp Excel bằng Master Password
    if master_password and msoffcrypto:
        enc_bio = io.BytesIO()
        office_file = msoffcrypto.OfficeFile(raw_bio)
        office_file.encrypt(master_password, enc_bio)
        enc_bio.seek(0)
        return enc_bio

    return raw_bio


