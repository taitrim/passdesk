# src/routers/schemas.py
"""
Router Quản lý Cấu hình Schema Thuộc tính Hạ tầng (Dynamic Schema Builder).
Cho phép thêm loại tài khoản mới, tùy biến tên/màu sắc/icon và cấu hình trường thông tin cho từng phân nhóm.
"""

import os
import re
import json
import logging
from typing import Optional, List, Dict, Any
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from src.core.config import BUNDLE_DIR, load_schemas, save_schemas
from src.core.vault_session import require_admin

logger = logging.getLogger("PassDesk.Router.Schemas")
router = APIRouter(tags=["Schema Builder"])

CORE_SCHEMA_KEYS = {
    "network", "vpn", "server", "admin", "database", "webapp", "license", "certificate"
}

class CreateSchemaCategoryRequest(BaseModel):
    key: str
    name: str
    color: Optional[str] = "#0a84ff"
    icon: Optional[str] = "fa-solid fa-folder"
    has_credentials: Optional[bool] = True
    fields: Optional[List[Dict[str, Any]]] = []

class UpdateSchemaRequest(BaseModel):
    name: Optional[str] = None
    color: Optional[str] = None
    icon: Optional[str] = None
    has_credentials: Optional[bool] = None
    fields: List[Dict[str, Any]]

@router.get("/api/schemas")
async def get_schemas():
    return load_schemas()

@router.post("/api/schemas")
async def create_category_schema(req: CreateSchemaCategoryRequest):
    require_admin()

    raw_key = re.sub(r"[^a-z0-9_]+", "_", req.key.strip().lower()).strip("_")
    if not raw_key:
        raise HTTPException(status_code=400, detail="Mã loại tài khoản (Key) không hợp lệ")

    name_clean = req.name.strip()
    if not name_clean:
        raise HTTPException(status_code=400, detail="Tên loại tài khoản không được để trống")

    schemas = load_schemas()
    if raw_key in schemas:
        raise HTTPException(status_code=400, detail=f"Mã loại tài khoản '{raw_key}' đã tồn tại")

    new_cat = {
        "name": name_clean,
        "color": (req.color or "#0a84ff").strip(),
        "icon": (req.icon or "fa-solid fa-folder").strip(),
        "has_credentials": True if req.has_credentials is None else bool(req.has_credentials),
        "is_custom": True,
        "fields": req.fields or []
    }
    schemas[raw_key] = new_cat
    save_schemas(schemas)
    logger.info(f"[SCHEMA] Đã tạo loại tài khoản mới '{raw_key}' ({name_clean})")
    return {"success": True, "key": raw_key, "schema": new_cat, "schemas": schemas}

@router.put("/api/schemas/{category_key}")
async def update_category_schema(category_key: str, req: UpdateSchemaRequest):
    require_admin()

    schemas = load_schemas()
    if category_key not in schemas:
        schemas[category_key] = {
            "name": req.name or category_key,
            "color": req.color or "#0a84ff",
            "icon": req.icon or "fa-solid fa-folder",
            "has_credentials": True if req.has_credentials is None else bool(req.has_credentials),
            "fields": []
        }

    if req.name is not None and req.name.strip():
        schemas[category_key]["name"] = req.name.strip()
    if req.color is not None and req.color.strip():
        schemas[category_key]["color"] = req.color.strip()
    if req.icon is not None and req.icon.strip():
        schemas[category_key]["icon"] = req.icon.strip()
    if req.has_credentials is not None:
        schemas[category_key]["has_credentials"] = bool(req.has_credentials)
    schemas[category_key]["fields"] = req.fields

    save_schemas(schemas)
    logger.info(f"[SCHEMA] Đã cập nhật schema cho danh mục '{category_key}'")
    return {"success": True, "schema": schemas[category_key], "schemas": schemas}

@router.delete("/api/schemas/{category_key}")
async def delete_category_schema(category_key: str):
    require_admin()
    if category_key in CORE_SCHEMA_KEYS:
        raise HTTPException(status_code=400, detail="Không thể xóa 8 loại tài sản hạ tầng mặc định của hệ thống")

    schemas = load_schemas()
    if category_key not in schemas:
        raise HTTPException(status_code=404, detail="Không tìm thấy loại tài khoản cần xóa")

    deleted_name = schemas[category_key].get("name", category_key)
    del schemas[category_key]
    save_schemas(schemas)
    logger.info(f"[SCHEMA] Đã xóa loại tài khoản tùy chỉnh '{category_key}' ({deleted_name})")
    return {"success": True, "message": f"Đã xóa loại tài khoản '{deleted_name}'", "schemas": schemas}

@router.post("/api/schemas/reset")
async def reset_schemas():
    require_admin()
    try:
        bundled_schema = os.path.join(BUNDLE_DIR, "config", "asset_schemas.json")
        if os.path.exists(bundled_schema):
            with open(bundled_schema, "r", encoding="utf-8") as f:
                default_schemas = json.load(f)
            save_schemas(default_schemas)
            return {"success": True, "schemas": default_schemas}
        from scripts.generate_vault_template import DEFAULT_SCHEMAS_DICT
        save_schemas(DEFAULT_SCHEMAS_DICT)
        return {"success": True, "schemas": DEFAULT_SCHEMAS_DICT}
    except Exception as e:
        logger.error(f"[SCHEMA] Lỗi khôi phục schema mặc định: {e}")
        raise HTTPException(status_code=500, detail="Không thể khôi phục schema mặc định")
