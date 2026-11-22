# src/routers/schemas.py
"""
Router Quản lý Cấu hình Schema Thuộc tính Hạ tầng (Dynamic Schema Builder).
Cho phép tùy biến các trường thông tin theo từng phân nhóm hạ tầng (Router, Server, VPN, DB, App...).
"""

import logging
from typing import Optional, List, Dict, Any
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from src.core.config import load_schemas, save_schemas
from src.core.vault_session import require_admin

logger = logging.getLogger("PassDesk.Router.Schemas")
router = APIRouter(tags=["Schema Builder"])

class UpdateSchemaRequest(BaseModel):
    name: Optional[str] = None
    color: Optional[str] = None
    icon: Optional[str] = None
    fields: List[Dict[str, Any]]

@router.get("/api/schemas")
async def get_schemas():
    return load_schemas()

@router.put("/api/schemas/{category_key}")
async def update_category_schema(category_key: str, req: UpdateSchemaRequest):
    require_admin()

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
    logger.info(f"[SCHEMA] Đã cập nhật schema cho danh mục '{category_key}'")
    return {"success": True, "schema": schemas[category_key]}

@router.post("/api/schemas/reset")
async def reset_schemas():
    require_admin()
    try:
        from scripts.generate_vault_template import DEFAULT_SCHEMAS_DICT
        save_schemas(DEFAULT_SCHEMAS_DICT)
        return {"success": True, "schemas": DEFAULT_SCHEMAS_DICT}
    except Exception as e:
        logger.error(f"[SCHEMA] Lỗi khôi phục schema mặc định: {e}")
        raise HTTPException(status_code=500, detail="Không thể khôi phục schema mặc định")
