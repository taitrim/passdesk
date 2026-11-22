#!/usr/bin/env python3
import os
import sys
import json
import argparse
from datetime import datetime, timedelta, timezone
from pykeepass import create_database

CONFIG_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'config', 'asset_schemas.json')
try:
    with open(CONFIG_PATH, 'r', encoding='utf-8') as _cf:
        DEFAULT_SCHEMAS_DICT = json.load(_cf)
except Exception:
    DEFAULT_SCHEMAS_DICT = {}

"""
Enterprise Password & IT Infrastructure Vault Generator
Tạo cơ sở dữ liệu mẫu chuẩn KeePass KDBX (.kdbx) cho mô hình Hạ Tầng & Mật Khẩu Doanh Nghiệp Đa Khách Hàng.
7 Phân Loại Hạ Tầng Chuẩn:
1. Thiết Bị Mạng (Network Devices: Firewall, Router, Switch, WiFi)
2. Máy Chủ & Ảo Hóa (Servers: Dell/HP iDRAC, ESXi, Proxmox, VM)
3. Quản Trị Hệ Thống (Directory & Admins: Domain Admin, Root, Cloud)
4. Cơ Sở Dữ Liệu (Databases: SQL Server, Oracle, PostgreSQL, MySQL)
5. Dịch Vụ & Web App (Web Apps: ERP, CRM, Mail Gateway, HRM)
6. Key Bản Quyền Phần Mềm (Licenses: Windows Server CAL, VMware, Antivirus)
7. Chứng Thư Số & Tên Miền (SSL & Domains: Wildcard SSL, DNS Registrar)
"""


def build_vault(output_path: str, master_password: str):
    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
    if os.path.exists(output_path):
        os.remove(output_path)

    print(f"[*] Đang khởi tạo Database Hạ Tầng KDBX tại: {output_path}")
    kp = create_database(output_path, password=master_password)
    root = kp.root_group

    now = datetime.now(timezone.utc)

    # =========================================================================
    # KHÁCH HÀNG 1: TẬP ĐOÀN HÒA BÌNH (MÔ HÌNH HẠ TẦNG TOÀN DIỆN)
    # =========================================================================
    grp_c1 = kp.add_group(root, "KhachHang_TapDoan_HoaBinh", notes="Khách hàng Hợp đồng Vận hành & Bảo trì Hạ tầng CNTT")

    # 1. Thiết Bị Mạng
    g_net = kp.add_group(grp_c1, "01_Thiet_Bi_Mang", notes="Router, Firewall, Core Switch, Access Switch, WiFi Controller")
    e1 = kp.add_entry(
        g_net,
        title="Firewall Perimeter - FortiGate 100F",
        username="sec_admin",
        password="fG@92!kL#88_xZqP",
        url="https://192.168.10.1:8443",
        notes="Tường lửa chính gateway văn phòng Hòa Bình Tower (HA Active-Passive)",
        tags=["firewall", "fortinet", "gateway"]
    )
    e1.set_custom_property("IP_Address", "192.168.10.1", protect=False)
    e1.set_custom_property("Management_Port", "8443", protect=False)
    e1.set_custom_property("Protocol", "HTTPS / SSH", protect=False)
    e1.set_custom_property("VLAN_Management", "VLAN 99", protect=False)
    e1.set_custom_property("Rack_Location", "Tủ Rack Server A - U10", protect=False)
    e1.set_custom_property("Serial_Number", "FG100FTK21008892", protect=False)

    e2 = kp.add_entry(
        g_net,
        title="Core Switch - Cisco Catalyst 9300",
        username="net_admin",
        password="Cisc0!9300#P@ssw0rd2026",
        url="ssh://192.168.10.2:22",
        notes="Core Switch kết nối hệ thống phân phối và định tuyến liên VLAN",
        tags=["cisco", "switch", "core"]
    )
    e2.set_custom_property("IP_Address", "192.168.10.2", protect=False)
    e2.set_custom_property("Management_Port", "22", protect=False)
    e2.set_custom_property("Protocol", "SSH", protect=False)
    e2.set_custom_property("Enable_Secret", "Cisc0_En@ble_Secret_9981!", protect=True)
    e2.set_custom_property("Rack_Location", "Tủ Rack Server A - U12", protect=False)

    # 2. Máy Chủ & Ảo Hóa
    g_srv = kp.add_group(grp_c1, "02_May_Chu_Va_Ao_Hoa", notes="Máy chủ vật lý, Hypervisor ESXi/Proxmox, Card quản trị iDRAC/iLO")
    e3 = kp.add_entry(
        g_srv,
        title="Server Dell PowerEdge R740 - iDRAC Enterprise",
        username="root",
        password="Dell_iDRAC#Str0ngP@ss2026!",
        url="https://192.168.10.50",
        notes="Card quản trị từ xa máy chủ vật lý Cluster Node 01",
        tags=["dell", "idrac", "hardware"]
    )
    e3.set_custom_property("IP_Address", "192.168.10.50", protect=False)
    e3.set_custom_property("Management_Port", "443", protect=False)
    e3.set_custom_property("Server_Model", "Dell PowerEdge R740 (2x Xeon Gold, 256GB RAM)", protect=False)
    e3.set_custom_property("Service_Tag", "8K9L2M1", protect=False)

    e4 = kp.add_entry(
        g_srv,
        title="Cluster Ảo Hóa VMware vCenter 8.0",
        username="administrator@vsphere.local",
        password="Vmware!Vcenter#2026$Root",
        url="https://vcenter.hoabinhcorp.vn",
        notes="Hệ thống quản lý cụm 4 máy chủ ESXi sản xuất",
        tags=["vmware", "vcenter", "hypervisor"]
    )
    e4.set_custom_property("IP_Address", "192.168.10.40", protect=False)
    e4.set_custom_property("Cluster_Name", "HB-PROD-CLUSTER", protect=False)

    # 3. Quản Trị Hệ Thống
    g_adm = kp.add_group(grp_c1, "03_Quan_Tri_He_Thong", notes="Active Directory Domain Controller, Root Linux, Cloud Admin")
    e5 = kp.add_entry(
        g_adm,
        title="Active Directory - Domain Administrator",
        username="HB-CORP\\svc_domainadmin",
        password="HbAdMin#2026$Secure!K9",
        url="https://dc01.hoabinhcorp.vn",
        notes="Tài khoản quản trị miền Domain Controller chính (Chu kỳ đổi pass: 90 ngày)",
        expiry_time=now + timedelta(days=90),
        tags=["ad", "domain-admin", "windows-server"]
    )
    e5.set_custom_property("Domain_Realm", "HOABINHCORP.VN", protect=False)
    e5.set_custom_property("MFA_Method", "YubiKey 5 NFC Hardware Key", protect=False)
    e5.set_custom_property("Change_Cycle_Days", "90", protect=False)

    # 4. Cơ Sở Dữ Liệu
    g_db = kp.add_group(grp_c1, "04_Co_So_Du_Lieu", notes="Cơ sở dữ liệu Oracle, SQL Server, PostgreSQL, MySQL")
    e6 = kp.add_entry(
        g_db,
        title="Oracle Database Production 19c (ERP Core)",
        username="SYS as SYSDBA",
        password="Oracle_Prod#DBA2026!Master",
        url="192.168.10.70:1521/ORCLPROD",
        notes="Cơ sở dữ liệu lõi chạy hệ thống hoạch định doanh nghiệp ERP",
        tags=["database", "oracle", "sql"]
    )
    e6.set_custom_property("Host_IP", "192.168.10.70", protect=False)
    e6.set_custom_property("Port", "1521", protect=False)
    e6.set_custom_property("SID_ServiceName", "ORCLPROD", protect=False)
    e6.set_custom_property("Backup_Path", "/backup/oracle/rman_daily", protect=False)

    # 5. Dịch Vụ & Web App
    g_web = kp.add_group(grp_c1, "05_Dich_Vu_Va_Web_App", notes="Cổng thông tin nội bộ, ERP, CRM, Mail Gateway")
    e7 = kp.add_entry(
        g_web,
        title="Cổng Portal Quản Trị Nhân Sự (HRM)",
        username="admin_hrm",
        password="HrmPortal#Pass@HoaBinh2026",
        url="https://hrm.hoabinhcorp.vn/admin",
        notes="Phần mềm quản lý nhân sự & chấm công toàn tập đoàn",
        tags=["web", "hrm"]
    )
    e7.set_custom_property("Environment", "Production", protect=False)
    e7.set_custom_property("Framework", "Laravel / Vue.js", protect=False)

    # 6. Key Bản Quyền Phần Mềm
    g_lic = kp.add_group(grp_c1, "06_Key_Ban_Quyen_Phan_Mem", notes="License Keys, Product Keys, CALs, Số lượng Cores/Seats")
    e8 = kp.add_entry(
        g_lic,
        title="Windows Server 2022 Datacenter (32 Cores)",
        username="hoabinh_it@hoabinhcorp.vn",
        password="N/A",
        url="https://admin.microsoft.com",
        notes="Bản quyền máy chủ ảo hóa Datacenter không giới hạn máy ảo VM",
        tags=["license", "microsoft", "windows-server"],
        expiry_time=now + timedelta(days=365)
    )
    e8.set_custom_property("License_Key", "W269N-WFGWX-YVC9B-4J6C9-T83GX", protect=True)
    e8.set_custom_property("Quantity_Seats", "32 Cores CPU", protect=False)
    e8.set_custom_property("PO_Number", "HD-HB-MS-2024-08", protect=False)
    e8.set_custom_property("Partner_Vendor", "CMC Telecom", protect=False)

    # 7. Chứng Thư Số & Tên Miền
    g_cert = kp.add_group(grp_c1, "07_Chung_Thu_Va_Ten_Mien", notes="Chứng thư số SSL Wildcard, Tên miền DNS, Registrar")
    e9 = kp.add_entry(
        g_cert,
        title="Chứng Thư SSL Wildcard (*.hoabinhcorp.vn)",
        username="DigiCert",
        password="N/A",
        url="https://certcentral.digicert.com",
        notes="Chứng thư SSL bảo vệ domain chính và toàn bộ subdomain. CẦN GIA HẠN GẤP!",
        expiry_time=now + timedelta(days=18),
        tags=["ssl", "certificate", "expiring-soon"]
    )
    e9.set_custom_property("Domain_Covered", "*.hoabinhcorp.vn", protect=False)
    e9.set_custom_property("Issuer", "DigiCert SHA2 Extended Validation CA", protect=False)
    e9.set_custom_property("Renewal_Contact", "contact@digicert.com", protect=False)

    
    # 8. Tài Khoản & Cấu Hình VPN
    g_vpn = kp.add_group(grp_c1, "08_Tai_Khoan_VPN", notes="Tài khoản SSL-VPN, WireGuard, OpenVPN, IPsec, Tailscale Remote Access")
    ev1 = kp.add_entry(
        g_vpn,
        title="SSL-VPN Fortinet - Kỹ Sư Trưởng IT",
        username="hoabinh_vpn_lead",
        password="fG!Vpn@Sec2026_TrgIT",
        url="https://vpn.hoabinhcorp.vn:10443",
        notes="Tài khoản SSL-VPN phân quyền Full-Tunnel quản trị hạ tầng từ xa, bảo vệ bằng FortiToken Mobile",
        tags=["vpn", "ssl-vpn", "fortinet", "forticlient"]
    )
    ev1.set_custom_property("vpn_type", "SSL-VPN (Fortinet / Cisco / Palo Alto / Sophos)", protect=False)
    ev1.set_custom_property("vpn_client_app", "FortiClient VPN (Fortinet)", protect=False)
    ev1.set_custom_property("gateway_url", "https://vpn.hoabinhcorp.vn:10443", protect=False)
    ev1.set_custom_property("tunnel_group_realm", "/it-admins", protect=False)
    ev1.set_custom_property("otp_mechanism", "FortiToken (Mobile Push / Token)", protect=False)
    ev1.set_custom_property("server_port", "10443", protect=False)

    ev2 = kp.add_entry(
        g_vpn,
        title="WireGuard - Kỹ Sư DevSecOps (Hạ Tầng)",
        username="wg_devsecops",
        password="[Xác thực bằng Cặp Khóa WireGuard]",
        url="vpn.hoabinhcorp.vn:51820",
        notes="Tunnel WireGuard tốc độ cao kết nối trực tiếp hệ thống CI/CD và K8s Cluster nội bộ",
        tags=["vpn", "wireguard", "devsecops"]
    )
    ev2.set_custom_property("vpn_type", "WireGuard (Fast UDP, Peer Keys)", protect=False)
    ev2.set_custom_property("vpn_client_app", "WireGuard Official Client", protect=False)
    ev2.set_custom_property("server_host", "vpn.hoabinhcorp.vn", protect=False)
    ev2.set_custom_property("server_port", "51820", protect=False)
    ev2.set_custom_property("wg_client_ip", "10.8.0.5/32", protect=False)
    ev2.set_custom_property("wg_private_key", "4Kq6a8gW3LpX7v1m9ZqF2d8s4j6k8l0m2n4p6r8t0v2=", protect=True)
    ev2.set_custom_property("wg_public_key", "bN9xL2kP8mQz5v7w1YtF4h6j8k0m2p4r6t8v0x2z4a6=", protect=False)
    ev2.set_custom_property("preshared_key", "pShArEd+KeY+SeCrEt8892HoaBinhCorp2026=", protect=True)
    ev2.set_custom_property("wg_allowed_ips", "10.0.0.0/8, 192.168.10.0/24", protect=False)
    ev2.set_custom_property("wg_dns", "10.8.0.1, 1.1.1.1", protect=False)
    ev2.set_custom_property("config_file_path", r"C:\Program Files\WireGuard\Data\Configurations\hoabinh_vpn.conf", protect=False)

    ev3 = kp.add_entry(
        g_vpn,
        title="OpenVPN Profile - IT Helpdesk Support",
        username="it_helpdesk_support",
        password="OpenVpn@Helpdesk2026!",
        url="vpn.hoabinhcorp.vn:1194",
        notes="Profile OpenVPN cấp cho nhân sự hỗ trợ người dùng từ xa (Split-Tunnel vào mạng máy in, file server)",
        tags=["vpn", "openvpn"]
    )
    ev3.set_custom_property("vpn_type", "OpenVPN (File .ovpn, Cert, User/Pass)", protect=False)
    ev3.set_custom_property("vpn_client_app", "OpenVPN Connect (Official Client)", protect=False)
    ev3.set_custom_property("server_host", "vpn.hoabinhcorp.vn", protect=False)
    ev3.set_custom_property("server_port", "1194", protect=False)
    ev3.set_custom_property("config_file_path", r"\SERVER\VPN\it_helpdesk_support.ovpn", protect=False)
    ev3.set_custom_property("otp_mechanism", "Google / Microsoft Authenticator (TOTP)", protect=False)

    ev4 = kp.add_entry(
        g_vpn,
        title="Site-to-Site IPsec - Trụ Sở Hà Nội <-> CN Đà Nẵng",
        username="IPsec Tunnel Gateway",
        password="IPsec!Secr3t#HanoiDanang@2026",
        url="203.0.113.1 <-> 198.51.100.2",
        notes="Kênh truyền IPsec IKEv2 mã hóa AES-256 kết nối mạng Trụ sở Hà Nội (192.168.10.0/24) và Chi nhánh Đà Nẵng (192.168.20.0/24)",
        tags=["vpn", "site-to-site", "ipsec", "tunnel"]
    )
    ev4.set_custom_property("vpn_type", "Site-to-Site VPN Tunnel (Kết Nối Chi Nhánh / Data Center)", protect=False)
    ev4.set_custom_property("server_host", "203.0.113.1", protect=False)
    ev4.set_custom_property("peer_ip", "198.51.100.2", protect=False)
    ev4.set_custom_property("local_subnet", "192.168.10.0/24", protect=False)
    ev4.set_custom_property("remote_subnet", "192.168.20.0/24", protect=False)
    ev4.set_custom_property("preshared_key", "IPsec!Secr3t#HanoiDanang@2026", protect=True)

    # =========================================================================
    # KHÁCH HÀNG 2: CÔNG TY SÔNG ĐÀ (MINH HỌA CẢNH BÁO MẬT KHẨU YẾU & QUÁ HẠN)
    # =========================================================================
    grp_c2 = kp.add_group(root, "KhachHang_CongTy_SongDa", notes="Chi nhánh Sông Đà - Mẫu kiểm tra cảnh báo an toàn")

    g_c2_net = kp.add_group(grp_c2, "01_Thiet_Bi_Mang")
    e10 = kp.add_entry(
        g_c2_net,
        title="Router Wi-Fi Van Phong Song Da",
        username="admin",
        password="admin",
        url="http://192.168.1.1",
        notes="[CẢNH BÁO] Mật khẩu mặc định nguy hiểm! Cần đổi ngay lập tức.",
        tags=["wifi", "weak-password"]
    )
    e10.set_custom_property("IP_Address", "192.168.1.1", protect=False)
    e10.set_custom_property("Device_Model", "TP-Link Archer AX73", protect=False)

    g_c2_srv = kp.add_group(grp_c2, "02_May_Chu_Va_Ao_Hoa")
    e11 = kp.add_entry(
        g_c2_srv,
        title="Server Linux Web Test (Ubuntu 22.04)",
        username="root",
        password="password123",
        url="ssh://10.10.20.5:22",
        notes="[CẢNH BÁO] Mật khẩu nằm trong từ điển phổ biến cực yếu",
        tags=["linux", "root", "weak-password"]
    )
    e11.set_custom_property("IP_Address", "10.10.20.5", protect=False)

    g_c2_lic = kp.add_group(grp_c2, "06_Key_Ban_Quyen_Phan_Mem")
    e12 = kp.add_entry(
        g_c2_lic,
        title="Bản Quyền Antivirus ESET Endpoint Protection (100 Seats)",
        username="admin@songda.vn",
        password="N/A",
        url="https://eba.eset.com",
        notes="[CẢNH BÁO] Bản quyền ĐÃ HẾT HẠN! Máy trạm không cập nhật được signature virus mới.",
        expiry_time=now - timedelta(days=5),
        tags=["antivirus", "eset", "expired"]
    )
    e12.set_custom_property("License_Key", "ESET-EBA-9918-2831-XXXX", protect=True)
    e12.set_custom_property("Quantity_Seats", "100 Devices", protect=False)

    kp.save()
    print(f"[OK] Đã tạo thành công cơ sở dữ liệu hạ tầng đa khách hàng tại: {output_path}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Tạo file KDBX mẫu cho IT Infrastructure & Asset Management")
    parser.add_argument("--output", "-o", default="vault/Enterprise_Password_Vault.kdbx", help="Đường dẫn file .kdbx đầu ra")
    parser.add_argument("--password", "-p", default="Admin@Company2026!", help="Master password cho file vault")
    args = parser.parse_args()

    build_vault(args.output, args.password)