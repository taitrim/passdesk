#!/usr/bin/env python3
"""
FastAPI Server cho Hệ Thống Quản Lý Hạ Tầng & Mật Khẩu Doanh Nghiệp (PassDesk)
Hỗ trợ 7 Phân Nhóm Hạ Tầng Chuyên Sâu & Custom Fields Tùy Biến Không Giới Hạn.
"""

import os
import sys
import uuid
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
VAULT_PATH = os.environ.get("PASS_VAULT_PATH") or os.path.join(EXE_DIR, "vault", "Enterprise_Password_Vault.kdbx")
TEMPLATES_DIR = os.path.join(BUNDLE_DIR, "src", "templates")
STATIC_DIR = os.path.join(BUNDLE_DIR, "src", "static")

templates = Jinja2Templates(directory=TEMPLATES_DIR)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

class VaultSession:
    def __init__(self):
        self.lock = threading.Lock()
        self.master_password: Optional[str] = None
        self.is_unlocked: bool = False

    def unlock(self, password: str) -> bool:
        with self.lock:
            try:
                kp = PyKeePass(VAULT_PATH, password=password)
                self.master_password = password
                self.is_unlocked = True
                return True
            except Exception:
                return False

    def get_kp(self) -> PyKeePass:
        if not self.is_unlocked or not self.master_password:
            raise HTTPException(status_code=401, detail="Kho mật khẩu đang bị khóa")
        try:
            return PyKeePass(VAULT_PATH, password=self.master_password)
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Không thể đọc file Vault: {str(e)}")

    def save_kp(self, kp: PyKeePass):
        with self.lock:
            kp.save()

    def lock_vault(self):
        with self.lock:
            self.master_password = None
            self.is_unlocked = False

vault_session = VaultSession()

# ==========================================
# PYDANTIC SCHEMAS
# ==========================================
class UnlockRequest(BaseModel):
    password: str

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
    custom_properties: Optional[Dict[str, str]] = {}

class UpdateEntryRequest(BaseModel):
    title: str
    username: Optional[str] = ""
    password: Optional[str] = ""
    url: Optional[str] = ""
    notes: Optional[str] = ""
    expiry_date: Optional[str] = None
    tags: Optional[List[str]] = []
    custom_properties: Optional[Dict[str, str]] = {}

def classify_category(name: str) -> str:
    nl = name.lower()
    if any(w in nl for w in ["thiet_bi", "mang", "network", "firewall", "switch", "router", "wifi"]):
        return "network"
    if any(w in nl for w in ["may_chu", "server", "ao_hoa", "vmware", "hypervisor", "esxi", "idrac", "ilo"]):
        return "server"
    if any(w in nl for w in ["quan_tri", "admin", "domain", "active_directory", "root"]):
        return "admin"
    if any(w in nl for w in ["co_so_du_lieu", "database", "sql", "oracle", "postgres", "mysql"]):
        return "database"
    if any(w in nl for w in ["dich_vu", "web", "app", "portal", "hrm", "erp", "crm"]):
        return "webapp"
    if any(w in nl for w in ["ban_quyen", "license", "serial", "product_key"]):
        return "license"
    if any(w in nl for w in ["chung_thu", "ssl", "ten_mien", "domain", "cert"]):
        return "certificate"
    return "other"

def serialize_entry(entry) -> Dict[str, Any]:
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

    custom_props = {}
    for k, v in entry.custom_properties.items():
        custom_props[k] = v

    return {
        "uuid": entry.uuid.hex,
        "title": entry.title or "",
        "username": entry.username or "",
        "password": entry.password or "",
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
        "custom_properties": custom_props
    }

# ==========================================
# API ENDPOINTS
# ==========================================
@app.get("/", response_class=HTMLResponse)
async def index_page(request: Request):
    return templates.TemplateResponse(request, "index.html", {
        "is_unlocked": vault_session.is_unlocked
    })

@app.get("/api/status")
async def get_status():
    return {
        "is_unlocked": vault_session.is_unlocked,
        "vault_path": VAULT_PATH,
        "vault_exists": os.path.exists(VAULT_PATH)
    }

@app.post("/api/unlock")
async def unlock_vault(req: UnlockRequest):
    if vault_session.unlock(req.password):
        return {"success": True, "message": "Đã mở khóa thành công"}
    raise HTTPException(status_code=400, detail="Mật khẩu Master không chính xác!")

@app.post("/api/lock")
async def lock_vault():
    vault_session.lock_vault()
    return {"success": True, "message": "Đã khóa kho mật khẩu"}

@app.get("/api/dashboard")
async def get_dashboard():
    kp = vault_session.get_kp()
    
    total_clients = 0
    total_entries = 0
    stats_by_type = {
        "network": 0,
        "server": 0,
        "admin": 0,
        "database": 0,
        "webapp": 0,
        "license": 0,
        "certificate": 0,
        "other": 0
    }
    expired_items = []
    expiring_soon_items = []
    weak_items = []

    for g in kp.root_group.subgroups:
        if "template" in g.name.lower() or "recycle" in g.name.lower():
            continue
        total_clients += 1
        client_name = g.name.replace("KhachHang_", "").replace("_", " ")

        for sub in g.subgroups:
            c_type = classify_category(sub.name)
            for entry in sub.entries:
                e_data = serialize_entry(entry)
                e_data["client_name"] = client_name
                e_data["category_name"] = sub.name
                e_data["category_type"] = c_type
                total_entries += 1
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
            c = len(sub.entries)
            counts[c_type] = counts.get(c_type, 0) + c
            counts["total"] += c

        clients.append({
            "uuid": g.uuid.hex,
            "raw_name": g.name,
            "display_name": g.name.replace("KhachHang_", "").replace("_", " "),
            "notes": g.notes or "",
            "counts": counts
        })
    return clients

@app.post("/api/clients")
async def create_client(req: CreateClientRequest):
    kp = vault_session.get_kp()
    safe_name = "KhachHang_" + req.name.strip().replace(" ", "_")

    for g in kp.root_group.subgroups:
        if g.name.lower() == safe_name.lower():
            raise HTTPException(status_code=400, detail="Khách hàng này đã tồn tại!")

    # Khởi tạo Khách hàng với 7 Nhóm Hạ Tầng Chuyên Sâu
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
        entries = [serialize_entry(e) for e in sub.entries]
        
        # Display name gọn gàng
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

@app.post("/api/entries")
async def create_entry(req: CreateEntryRequest):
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

    # Xóa và cập nhật custom properties
    existing_keys = list(entry.custom_properties.keys())
    for ek in existing_keys:
        entry.delete_custom_property(ek)

    if req.custom_properties:
        for k, v in req.custom_properties.items():
            if k and v is not None:
                is_protect = any(sec in k.lower() for sec in ["secret", "key", "password", "token", "private"])
                entry.set_custom_property(k, str(v), protect=is_protect)

    vault_session.save_kp(kp)
    return {"success": True, "entry": serialize_entry(entry)}

@app.delete("/api/entries/{entry_uuid}")
async def delete_entry(entry_uuid: str):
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
