#!/usr/bin/env python3
"""
FastAPI Server Orchestrator - PassDesk Enterprise Credential & Infrastructure Architecture.
Kiến trúc mô-đun hóa cao cấp (Clean Architecture):
- src.core: Cấu hình hệ thống, Mật mã học (Argon2id, AES-256-GCM Envelope, DPAPI, HMAC), Phiên làm việc KDBX
- src.routers.auth: Xác thực, Zero-Knowledge Envelope login, sinh mật khẩu
- src.routers.vault: Vòng đời CSDL, Sao lưu, Hộp thoại chọn tệp, Khôi phục thảm họa, Đổi Master Key
- src.routers.clients: Nhóm khách hàng doanh nghiệp, Dashboard tổng quan
- src.routers.entries: Bản ghi tài sản, Spotlight Search macOS, Kho cá nhân
- src.routers.users: Quản trị người dùng & Phân quyền RBAC nội bộ KDBX
- src.routers.schemas: Dynamic Schema Builder (Tùy biến trường thuộc tính)
- src.routers.system: Cửa sổ Desktop, DWM Theme, Nạp dữ liệu Excel hàng loạt
"""

import os
import sys
import logging
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from src.core.config import (
    TEMPLATES_DIR,
    STATIC_DIR,
    DEFAULT_VAULT_PATH,
    EXE_DIR
)
from src.core.vault_session import (
    vault_session,
    set_desktop_window,
    get_desktop_window
)
from src.routers.auth import router as auth_router
from src.routers.vault import router as vault_router
from src.routers.clients import router as clients_router
from src.routers.entries import router as entries_router
from src.routers.users import router as users_router
from src.routers.schemas import router as schemas_router
from src.routers.system import router as system_router

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("PassDesk.App")

app = FastAPI(title="PassDesk - Enterprise IT Infrastructure & Credential Management")

# Đăng ký thư mục Static Files và Jinja2 Templates
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
templates = Jinja2Templates(directory=TEMPLATES_DIR)

# Đăng ký các Mô-đun Router độc lập
app.include_router(auth_router)
app.include_router(vault_router)
app.include_router(clients_router)
app.include_router(entries_router)
app.include_router(users_router)
app.include_router(schemas_router)
app.include_router(system_router)

@app.get("/", response_class=HTMLResponse)
async def serve_index(request: Request):
    """Phục vụ giao diện Single Page Application (SPA) chuẩn macOS 27."""
    return templates.TemplateResponse(request, "index.html", context={
        "vault_path": vault_session.vault_path,
        "unlocked": vault_session.is_unlocked
    })

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("src.app:app", host="127.0.0.1", port=8000, reload=True)
