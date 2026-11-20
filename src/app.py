#!/usr/bin/env python3
"""
FastAPI Server cho Hệ Thống Quản Lý Hạ Tầng & Mật Khẩu Doanh Nghiệp (PassDesk)
Hỗ trợ 7 Phân Nhóm Hạ Tầng Chuyên Sâu, Dynamic Schema Builder, RBAC User Management & Vault Switching.
"""

import os
import sys
import json
import uuid
import shutil
import secrets
import string
import threading
from datetime import datetime, timezone, timedelta
from typing import Optional, Dict, Any, List

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel
from pykeepass import PyKeePass, create_database

from scripts.check_vault_health import evaluate_password_strength, calculate_entropy

app = FastAPI(title="PassDesk - IT Infrastructure & Credential Management")

if getattr(sys, 'frozen', False):
    EXE_DIR = os.path.dirname(sys.executable)
    BUNDLE_DIR = getattr(sys, '_MEIPASS', EXE_DIR)
else:
    EXE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    BUNDLE_DIR = EXE_DIR

BASE_DIR = EXE_DIR
DEFAULT_VAULT_PATH = os.environ.get("PASS_VAULT_PATH") or os.path.join(EXE_DIR, "vault", "Enterprise_Password_Vault.kdbx")
TEMPLATES_DIR = os.path.join(BUNDLE_DIR, "src", "templates")
STATIC_DIR = os.path.join(BUNDLE_DIR, "src", "static")
CONFIG_DIR = os.path.join(EXE_DIR, "config")
SCHEMA_FILE = os.path.join(CONFIG_DIR, "asset_schemas.json")
USERS_FILE = os.path.join(CONFIG_DIR, "users.json")

os.makedirs(CONFIG_DIR, exist_ok=True)

# Tự động nạp vault mẫu và config mẫu nếu chạy ở thư mục mới
if not os.path.exists(DEFAULT_VAULT_PATH):
    bundled_vault = os.path.join(BUNDLE_DIR, "vault", "Enterprise_Password_Vault.kdbx")
    if os.path.exists(bundled_vault):
        try:
            os.makedirs(os.path.dirname(DEFAULT_VAULT_PATH), exist_ok=True)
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

templates = Jinja2Templates(directory=TEMPLATES_DIR)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

# ==========================================
# SCHEMA MANAGER (Tùy Biến Trường Theo Loại Tài Sản)
# ==========================================
def load_schemas() -> Dict[str, Any]:
    if os.path.exists(SCHEMA_FILE):
        try:
            with open(SCHEMA_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {}

def save_schemas(schemas: Dict[str, Any]):
    with open(SCHEMA_FILE, "w", encoding="utf-8") as f:
        json.dump(schemas, f, ensure_ascii=False, indent=2)

# ==========================================
# USER & RBAC MANAGER (Phân Quyền Người Dùng)
# ==========================================
def load_users() -> List[Dict[str, Any]]:
    if os.path.exists(USERS_FILE):
        try:
            with open(USERS_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return []

def save_users(users: List[Dict[str, Any]]):
    with open(USERS_FILE, "w", encoding="utf-8") as f:
        json.dump(users, f, ensure_ascii=False, indent=2)

# ==========================================
# VAULT SESSION CONTROLLER
# ==========================================
class VaultSession:
    def __init__(self, initial_path: str):
        self.lock = threading.Lock()
        self.vault_path: str = initial_path
        self.master_password: Optional[str] = None
        self.is_unlocked: bool = False
        self.current_user: Optional[Dict[str, Any]] = None

    def unlock(self, master_password: str, user_info: Optional[Dict[str, Any]] = None) -> bool:
        with self.lock:
            try:
                kp = PyKeePass(self.vault_path, password=master_password)
                self.master_password = master_password
                self.is_unlocked = True
                self.current_user = user_info or {
                    "username": "admin",
                    "full_name": "Quản Trị Viên Tối Cao",
                    "role": "admin",
                    "role_label": "Super Admin (Toàn Quyền)",
                    "can_view_secrets": True,
                    "can_edit": True,
                    "can_manage_users": True,
                    "allowed_clients": ["*"]
                }
                return True
            except Exception:
                return False

    def get_kp(self) -> PyKeePass:
        if not self.is_unlocked or not self.master_password:
            raise HTTPException(status_code=401, detail="Kho mật khẩu đang bị khóa")
        try:
            return PyKeePass(self.vault_path, password=self.master_password)
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Không thể đọc file Vault: {str(e)}")

    def save_kp(self, kp: PyKeePass):
        with self.lock:
            kp.save()

    def lock_vault(self):
        with self.lock:
            self.master_password = None
            self.is_unlocked = False
            self.current_user = None

    def switch_vault(self, new_path: str):
        with self.lock:
            if not os.path.exists(new_path):
                raise HTTPException(status_code=404, detail="File CSDL mới không tồn tại trên hệ thống")
            self.vault_path = new_path
            self.master_password = None
            self.is_unlocked = False
            self.current_user = None

vault_session = VaultSession(DEFAULT_VAULT_PATH)

# ==========================================
# PYDANTIC SCHEMAS
# ==========================================
class UnlockRequest(BaseModel):
    password: Optional[str] = None
    username: Optional[str] = None
    user_password: Optional[str] = None
    vault_password: Optional[str] = None

class CreateClientRequest(BaseModel):
    name: str
    notes: Optional[str] = ""

class CreateEntryRequest(BaseModel):
    group_uuid: str
    title: str
    username: Optional[str] = ""
    password: Optional[str] = ""
    url: Optional[str] = ""
    notes: Optional[str] = ""
    expiry_date: Optional[str] = None
    tags: Optional[List[str]] = []
    custom_properties: Optional[Dict[str, Any]] = {}

class UpdateEntryRequest(BaseModel):
    title: str
    username: Optional[str] = ""
    password: Optional[str] = ""
    url: Optional[str] = ""
    notes: Optional[str] = ""
    expiry_date: Optional[str] = None
    tags: Optional[List[str]] = []
    custom_properties: Optional[Dict[str, Any]] = {}

class UpdateSchemaRequest(BaseModel):
    name: Optional[str] = None
    color: Optional[str] = None
    icon: Optional[str] = None
    fields: List[Dict[str, Any]]

class UserRequest(BaseModel):
    username: str
    full_name: str
    password: Optional[str] = None
    role: str
    allowed_clients: Optional[List[str]] = ["*"]
    can_view_secrets: Optional[bool] = True
    can_edit: Optional[bool] = True
    can_manage_users: Optional[bool] = False

class SwitchVaultRequest(BaseModel):
    vault_path: str

class CreateVaultRequest(BaseModel):
    vault_path: str
    master_password: str

# ==========================================
# PHÂN LOẠI 7 NHÓM HẠ TẦNG
# ==========================================
def classify_category(name: str) -> str:
    nl = name.lower()
    if any(k in nl for k in ["01", "mang", "network", "router", "firewall", "switch"]):
        return "network"
    elif any(k in nl for k in ["02", "may_chu", "server", "ao_hoa", "vmware", "idrac", "proxmox"]):
        return "server"
    elif any(k in nl for k in ["03", "quan_tri", "admin", "domain", "root", "iam", "cloud"]):
        return "admin"
    elif any(k in nl for k in ["04", "co_so_du_lieu", "database", "oracle", "sql", "postgres"]):
        return "database"
    elif any(k in nl for k in ["05", "dich_vu", "webapp", "portal", "hrm", "erp", "web"]):
        return "webapp"
    elif any(k in nl for k in ["06", "key", "ban_quyen", "license"]):
        return "license"
    elif any(k in nl for k in ["07", "chung_thu", "certificate", "ssl", "ten_mien", "domain"]):
        return "certificate"
    return "network"

def serialize_entry(entry, can_view_secrets: bool = True) -> Dict[str, Any]:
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

    strength_lvl, strength_reason = evaluate_password_strength(entry.password or "")

    # Phân quyền ẩn mật khẩu nếu user là Read-Only / Auditor
    entry_pwd = entry.password or ""
    if not can_view_secrets and entry_pwd:
        entry_pwd = "••••••••••••"

    custom_props = {}
    for k, v in entry.custom_properties.items():
        is_secret = any(sec in k.lower() for sec in ["secret", "key", "password", "token", "private"])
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
        "category_type": classify_category(entry.group.name if entry.group else "")
    }

# ==========================================
# ROUTES GIAO DIỆN & TRẠNG THÁI
# ==========================================
@app.get("/", response_class=HTMLResponse)
async def serve_index(request: Request):
    return templates.TemplateResponse(request, "index.html", context={
        "vault_path": vault_session.vault_path,
        "unlocked": vault_session.is_unlocked
    })

@app.get("/api/status")
async def get_status():
    vault_size = 0
    if os.path.exists(vault_session.vault_path):
        vault_size = os.path.getsize(vault_session.vault_path)
    return {
        "unlocked": vault_session.is_unlocked,
        "vault_path": vault_session.vault_path,
        "vault_size": vault_size,
        "vault_exists": os.path.exists(vault_session.vault_path),
        "current_user": vault_session.current_user
    }

@app.post("/api/unlock")
async def unlock_vault(req: UnlockRequest):
    # Cách 1: Đăng nhập bằng tài khoản Kỹ thuật viên cá nhân + Vault Key
    if req.username and req.user_password:
        users = load_users()
        matched_user = None
        for u in users:
            if u["username"].lower() == req.username.strip().lower() and u.get("password_hash") == req.user_password:
                matched_user = u
                break
        if not matched_user:
            raise HTTPException(status_code=401, detail="Tên đăng nhập hoặc mật khẩu nhân viên không chính xác")

        vault_key = req.vault_password or req.password or matched_user.get("password_hash")
        success = vault_session.unlock(vault_key, user_info=matched_user)
        if not success:
            raise HTTPException(status_code=401, detail="Mật khẩu Master của file Vault không chính xác")
        return {"success": True, "message": f"Chào mừng {matched_user['full_name']}!", "user": matched_user}

    # Cách 2: Đăng nhập trực tiếp bằng Master Key (Toàn quyền)
    pwd = req.password or req.vault_password
    if not pwd:
        raise HTTPException(status_code=400, detail="Vui lòng nhập mật khẩu")

    success = vault_session.unlock(pwd)
    if not success:
        raise HTTPException(status_code=401, detail="Master Password không chính xác hoặc file Vault bị lỗi")
    return {"success": True, "message": "Đã mở khóa Vault thành công (Super Admin)", "user": vault_session.current_user}

@app.post("/api/lock")
async def lock_vault():
    vault_session.lock_vault()
    return {"success": True, "message": "Đã khóa kho dữ liệu an toàn"}

# ==========================================
# DASHBOARD & CLIENT ENDPOINTS
# ==========================================
@app.get("/api/dashboard")
async def get_dashboard():
    kp = vault_session.get_kp()
    can_view = vault_session.current_user.get("can_view_secrets", True) if vault_session.current_user else True

    total_clients = 0
    total_entries = 0
    stats_by_type = {
        "network": 0, "server": 0, "admin": 0, "database": 0,
        "webapp": 0, "license": 0, "certificate": 0
    }

    expired_items = []
    expiring_soon_items = []
    weak_items = []

    for client_group in kp.root_group.subgroups:
        if "template" in client_group.name.lower() or "recycle" in client_group.name.lower():
            continue
        total_clients += 1

        for sub in client_group.subgroups:
            c_type = classify_category(sub.name)
            for entry in sub.entries:
                total_entries += 1
                e_data = serialize_entry(entry, can_view_secrets=can_view)
                e_data["client_name"] = client_group.name.replace("KhachHang_", "").replace("_", " ")
                stats_by_type[c_type] = stats_by_type.get(c_type, 0) + 1

                if e_data["is_expired"]:
                    expired_items.append(e_data)
                elif e_data["is_expiring_soon"]:
                    expiring_soon_items.append(e_data)
                if e_data["strength_level"] in ("CRITICAL", "WEAK"):
                    weak_items.append(e_data)

    return {
        "stats": {
            "total_clients": total_clients,
            "total_entries": total_entries,
            "network_count": stats_by_type["network"],
            "server_count": stats_by_type["server"],
            "admin_count": stats_by_type["admin"],
            "database_count": stats_by_type["database"],
            "webapp_count": stats_by_type["webapp"],
            "license_count": stats_by_type["license"],
            "certificate_count": stats_by_type["certificate"],
            "expired_count": len(expired_items),
            "expiring_soon_count": len(expiring_soon_items),
            "weak_count": len(weak_items)
        },
        "expired_items": expired_items,
        "expiring_soon_items": expiring_soon_items,
        "weak_items": weak_items
    }

@app.get("/api/clients")
async def list_clients():
    kp = vault_session.get_kp()
    clients = []

    for g in kp.root_group.subgroups:
        if "template" in g.name.lower() or "recycle" in g.name.lower():
            continue

        counts = {
            "network": 0, "server": 0, "admin": 0, "database": 0,
            "webapp": 0, "license": 0, "certificate": 0, "total": 0
        }

        for sub in g.subgroups:
            c_type = classify_category(sub.name)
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

@app.post("/api/clients")
async def create_client(req: CreateClientRequest):
    if vault_session.current_user and not vault_session.current_user.get("can_edit", True):
        raise HTTPException(status_code=403, detail="Tài khoản của bạn chỉ có quyền Xem (Read-Only)")

    kp = vault_session.get_kp()
    safe_name = "KhachHang_" + req.name.strip().replace(" ", "_")

    for g in kp.root_group.subgroups:
        if g.name.lower() == safe_name.lower():
            raise HTTPException(status_code=400, detail="Khách hàng này đã tồn tại!")

    new_client = kp.add_group(kp.root_group, safe_name, notes=req.notes)
    kp.add_group(new_client, "01_Thiet_Bi_Mang", notes="Router, Firewall, Core Switch, WiFi, Gateway")
    kp.add_group(new_client, "02_May_Chu_Va_Ao_Hoa", notes="Dell/HP iDRAC, VMware ESXi, Proxmox, Hyper-V")
    kp.add_group(new_client, "03_Quan_Tri_He_Thong", notes="Domain Admin, Root Linux, Cloud AWS/Azure/GCP")
    kp.add_group(new_client, "04_Co_So_Du_Lieu", notes="Oracle, MS SQL, PostgreSQL, MySQL, Redis")
    kp.add_group(new_client, "05_Dich_Vu_Va_Web_App", notes="Portal HRM, ERP, CRM, Email, VPN")
    kp.add_group(new_client, "06_Key_Ban_Quyen_Phan_Mem", notes="Windows Server, VMware CALs, Antivirus Keys")
    kp.add_group(new_client, "07_Chung_Thu_Va_Ten_Mien", notes="SSL Wildcard Certs, Domain Registrar, DNS")

    vault_session.save_kp(kp)
    return {"success": True, "uuid": new_client.uuid.hex, "name": new_client.name}

@app.get("/api/clients/{client_uuid}")
async def get_client_details(client_uuid: str):
    kp = vault_session.get_kp()
    can_view = vault_session.current_user.get("can_view_secrets", True) if vault_session.current_user else True

    try:
        u_obj = uuid.UUID(client_uuid)
    except:
        raise HTTPException(status_code=400, detail="UUID không hợp lệ")

    client_group = kp.find_groups(uuid=u_obj, first=True)
    if not client_group:
        raise HTTPException(status_code=404, detail="Không tìm thấy khách hàng")

    categories = []
    for sub in sorted(client_group.subgroups, key=lambda x: x.name):
        c_type = classify_category(sub.name)
        entries = [serialize_entry(e, can_view_secrets=can_view) for e in sub.entries]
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

# ==========================================
# ASSET DETAIL & CRUD ENDPOINTS
# ==========================================
@app.get("/api/entries/{entry_uuid}")
async def get_entry_detail(entry_uuid: str):
    kp = vault_session.get_kp()
    can_view = vault_session.current_user.get("can_view_secrets", True) if vault_session.current_user else True

    try:
        e_uuid = uuid.UUID(entry_uuid)
    except:
        raise HTTPException(status_code=400, detail="UUID bản ghi không hợp lệ")

    entry = kp.find_entries(uuid=e_uuid, first=True)
    if not entry:
        raise HTTPException(status_code=404, detail="Không tìm thấy bản ghi")

    res = serialize_entry(entry, can_view_secrets=can_view)
    if entry.group and entry.group.parentgroup:
        res["client_name"] = entry.group.parentgroup.name.replace("KhachHang_", "").replace("_", " ")
        res["client_uuid"] = entry.group.parentgroup.uuid.hex
    return res

@app.post("/api/entries")
async def create_entry(req: CreateEntryRequest):
    if vault_session.current_user and not vault_session.current_user.get("can_edit", True):
        raise HTTPException(status_code=403, detail="Tài khoản của bạn chỉ có quyền Xem (Read-Only)")

    kp = vault_session.get_kp()
    try:
        g_uuid = uuid.UUID(req.group_uuid)
    except:
        raise HTTPException(status_code=400, detail="UUID nhóm không hợp lệ")

    target_group = kp.find_groups(uuid=g_uuid, first=True)
    if not target_group:
        raise HTTPException(status_code=404, detail="Không tìm thấy nhóm mục tiêu")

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
            if k and v is not None:
                is_protect = any(sec in k.lower() for sec in ["secret", "key", "password", "token", "private"])
                entry.set_custom_property(k, str(v), protect=is_protect)

    vault_session.save_kp(kp)
    return {"success": True, "entry": serialize_entry(entry)}

@app.put("/api/entries/{entry_uuid}")
async def update_entry(entry_uuid: str, req: UpdateEntryRequest):
    if vault_session.current_user and not vault_session.current_user.get("can_edit", True):
        raise HTTPException(status_code=403, detail="Tài khoản của bạn chỉ có quyền Xem (Read-Only)")

    kp = vault_session.get_kp()
    try:
        e_uuid = uuid.UUID(entry_uuid)
    except:
        raise HTTPException(status_code=400, detail="UUID bản ghi không hợp lệ")

    entry = kp.find_entries(uuid=e_uuid, first=True)
    if not entry:
        raise HTTPException(status_code=404, detail="Không tìm thấy bản ghi")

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
        except:
            pass
    else:
        entry.expires = False

    existing_keys = list(entry.custom_properties.keys())
    for ek in existing_keys:
        entry.delete_custom_property(ek)

    if req.custom_properties:
        for k, v in req.custom_properties.items():
            if k and v is not None and v != "••••••••••••":
                is_protect = any(sec in k.lower() for sec in ["secret", "key", "password", "token", "private"])
                entry.set_custom_property(k, str(v), protect=is_protect)

    vault_session.save_kp(kp)
    return {"success": True, "entry": serialize_entry(entry)}

@app.delete("/api/entries/{entry_uuid}")
async def delete_entry(entry_uuid: str):
    if vault_session.current_user and not vault_session.current_user.get("can_edit", True):
        raise HTTPException(status_code=403, detail="Tài khoản của bạn chỉ có quyền Xem (Read-Only)")

    kp = vault_session.get_kp()
    try:
        e_uuid = uuid.UUID(entry_uuid)
    except:
        raise HTTPException(status_code=400, detail="UUID bản ghi không hợp lệ")

    entry = kp.find_entries(uuid=e_uuid, first=True)
    if not entry:
        raise HTTPException(status_code=404, detail="Không tìm thấy bản ghi")

    kp.delete_entry(entry)
    vault_session.save_kp(kp)
    return {"success": True, "message": "Đã xóa bản ghi thành công"}

# ==========================================
# SCHEMA BUILDER APIS (CÀI ĐẶT TRƯỜNG THUỘC TÍNH)
# ==========================================
@app.get("/api/schemas")
async def get_schemas():
    return load_schemas()

@app.put("/api/schemas/{category_key}")
async def update_category_schema(category_key: str, req: UpdateSchemaRequest):
    if vault_session.current_user and not vault_session.current_user.get("can_manage_users", True):
        raise HTTPException(status_code=403, detail="Chỉ Super Admin mới có quyền cấu hình Schema")

    schemas = load_schemas()
    if category_key not in schemas:
        schemas[category_key] = {
            "name": req.name or category_key,
            "color": req.color or "#0a84ff",
            "icon": req.icon or "fa-solid fa-folder",
            "fields": []
        }

    if req.name:
        schemas[category_key]["name"] = req.name
    if req.color:
        schemas[category_key]["color"] = req.color
    if req.icon:
        schemas[category_key]["icon"] = req.icon
    schemas[category_key]["fields"] = req.fields

    save_schemas(schemas)
    return {"success": True, "schema": schemas[category_key]}

@app.post("/api/schemas/reset")
async def reset_schemas():
    if vault_session.current_user and not vault_session.current_user.get("can_manage_users", True):
        raise HTTPException(status_code=403, detail="Chỉ Super Admin mới có quyền thao tác")

    from scripts.generate_vault_template import DEFAULT_SCHEMAS_DICT
    save_schemas(DEFAULT_SCHEMAS_DICT)
    return {"success": True, "schemas": DEFAULT_SCHEMAS_DICT}

# ==========================================
# USER & RBAC APIS (QUẢN LÝ NGƯỜI DÙNG)
# ==========================================
@app.get("/api/users")
async def list_users():
    users = load_users()
    sanitized = []
    for u in users:
        u_copy = dict(u)
        u_copy["password_hash"] = "••••••••••••"
        sanitized.append(u_copy)
    return sanitized

@app.post("/api/users")
async def create_user(req: UserRequest):
    if vault_session.current_user and not vault_session.current_user.get("can_manage_users", True):
        raise HTTPException(status_code=403, detail="Chỉ Super Admin mới có quyền tạo người dùng")

    users = load_users()
    for u in users:
        if u["username"].lower() == req.username.strip().lower():
            raise HTTPException(status_code=400, detail="Tên người dùng này đã tồn tại")

    role_labels = {
        "admin": "Super Admin (Toàn Quyền)",
        "operator": "IT Operator (Vận Hành)",
        "readonly": "Auditor (Chỉ Xem - Ẩn Pass)"
    }

    new_u = {
        "username": req.username.strip().lower(),
        "full_name": req.full_name.strip(),
        "password_hash": req.password or "Password@123!",
        "role": req.role,
        "role_label": role_labels.get(req.role, req.role),
        "allowed_clients": req.allowed_clients or ["*"],
        "can_view_secrets": req.can_view_secrets if req.role != "readonly" else False,
        "can_edit": req.can_edit if req.role != "readonly" else False,
        "can_manage_users": req.can_manage_users if req.role == "admin" else False,
        "created_at": datetime.now().strftime("%Y-%m-%d")
    }
    users.append(new_u)
    save_users(users)
    return {"success": True, "message": "Đã tạo tài khoản thành công"}

@app.put("/api/users/{username}")
async def update_user(username: str, req: UserRequest):
    if vault_session.current_user and not vault_session.current_user.get("can_manage_users", True):
        raise HTTPException(status_code=403, detail="Chỉ Super Admin mới có quyền sửa người dùng")

    users = load_users()
    found = False
    for u in users:
        if u["username"].lower() == username.lower():
            u["full_name"] = req.full_name
            u["role"] = req.role
            u["allowed_clients"] = req.allowed_clients or ["*"]
            u["can_view_secrets"] = req.can_view_secrets if req.role != "readonly" else False
            u["can_edit"] = req.can_edit if req.role != "readonly" else False
            u["can_manage_users"] = req.can_manage_users if req.role == "admin" else False
            if req.password and req.password != "••••••••••••":
                u["password_hash"] = req.password
            found = True
            break
    if not found:
        raise HTTPException(status_code=404, detail="Không tìm thấy người dùng")

    save_users(users)
    return {"success": True, "message": "Đã cập nhật thông tin người dùng"}

@app.delete("/api/users/{username}")
async def delete_user(username: str):
    if vault_session.current_user and not vault_session.current_user.get("can_manage_users", True):
        raise HTTPException(status_code=403, detail="Chỉ Super Admin mới có quyền xóa người dùng")

    if username.lower() == "admin":
        raise HTTPException(status_code=400, detail="Không thể xóa tài khoản Quản trị viên tối cao (admin)")

    users = load_users()
    users = [u for u in users if u["username"].lower() != username.lower()]
    save_users(users)
    return {"success": True, "message": "Đã xóa tài khoản"}

# ==========================================
# VAULT MANAGEMENT APIS (ĐỔI FILE CSDL / SAO LƯU)
# ==========================================
@app.get("/api/vault/info")
async def get_vault_info():
    path = vault_session.vault_path
    exists = os.path.exists(path)
    size = os.path.getsize(path) if exists else 0
    mtime = datetime.fromtimestamp(os.path.getmtime(path)).strftime("%Y-%m-%d %H:%M:%S") if exists else "N/A"

    return {
        "vault_path": path,
        "exists": exists,
        "size_kb": round(size / 1024, 2),
        "last_modified": mtime,
        "unlocked": vault_session.is_unlocked
    }

@app.post("/api/vault/switch")
async def switch_vault(req: SwitchVaultRequest):
    p = req.vault_path.strip()
    if not os.path.exists(p):
        raise HTTPException(status_code=400, detail="Đường dẫn file KDBX không tồn tại")
    vault_session.switch_vault(p)
    return {"success": True, "message": f"Đã chuyển sang CSDL: {p}", "vault_path": p}

@app.post("/api/vault/backup")
async def backup_vault():
    src = vault_session.vault_path
    if not os.path.exists(src):
        raise HTTPException(status_code=404, detail="File CSDL nguồn không tồn tại")

    dir_name = os.path.dirname(src)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_name = f"Backup_Vault_{timestamp}.kdbx"
    dst = os.path.join(dir_name, backup_name)

    shutil.copy2(src, dst)
    return {"success": True, "message": f"Đã sao lưu snapshot thành công!", "backup_path": dst}

@app.post("/api/vault/create")
async def create_new_vault(req: CreateVaultRequest):
    target_path = req.vault_path.strip()
    if os.path.exists(target_path):
        raise HTTPException(status_code=400, detail="File CSDL này đã tồn tại, vui lòng chọn tên khác")

    os.makedirs(os.path.dirname(os.path.abspath(target_path)), exist_ok=True)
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
    return {"success": True, "message": "Đã tạo kho dữ liệu mới thành công", "vault_path": target_path}

@app.post("/api/generate-password")
async def generate_password(length: int = 20, special: bool = True):
    chars = string.ascii_letters + string.digits
    if special:
        chars += "!@#$%^&*()-_=+[]{}|;:,.<>?"
    pwd = "".join(secrets.choice(chars) for _ in range(max(12, min(64, length))))
    entropy = calculate_entropy(pwd)
    return {"password": pwd, "entropy": round(entropy, 1)}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("src.app:app", host="0.0.0.0", port=8000, reload=True)
