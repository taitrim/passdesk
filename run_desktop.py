#!/usr/bin/env python3
"""
PassDesk - Native Desktop Application Launcher
Cửa sổ ứng dụng Windows độc lập (Edge Chromium WebView2)
Thiết kế giao diện Liquid Glass lấy cảm hứng từ TwinDesk
"""

import os
import sys
import time
import socket
import threading
import ctypes
import traceback

# Đặt thư mục làm việc về thư mục chứa file thực thi / script
if getattr(sys, 'frozen', False):
    BASE_DIR = os.path.dirname(sys.executable)
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
os.chdir(BASE_DIR)
sys.path.insert(0, BASE_DIR)

def show_error(title, message):
    try:
        ctypes.windll.user32.MessageBoxW(0, str(message), str(title), 0x10)
    except:
        print(f"[{title}] {message}", file=sys.stderr)

try:
    import webview
    import uvicorn
    from src.app import app
except Exception as e:
    err_msg = traceback.format_exc()
    with open(os.path.join(BASE_DIR, "desktop_error.log"), "w", encoding="utf-8") as f:
        f.write(err_msg)
    show_error("PassDesk Lỗi Khởi Động", f"Không thể nạp thư viện cần thiết:\n{e}\n\nVui lòng xem file desktop_error.log")
    sys.exit(1)

def find_free_port():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(('127.0.0.1', 0))
        return s.getsockname()[1]

def run_backend(port):
    try:
        uvicorn.run(app, host="127.0.0.1", port=port, log_level="error")
    except Exception as e:
        with open(os.path.join(BASE_DIR, "desktop_error.log"), "a", encoding="utf-8") as f:
            f.write(f"Backend error: {traceback.format_exc()}\n")

def main():
    port = find_free_port()
    server_thread = threading.Thread(target=run_backend, args=(port,), daemon=True)
    server_thread.start()

    # Chờ 0.6s để server backend sẵn sàng
    time.sleep(0.6)

    try:
        # Mở cửa sổ Desktop App Native Windows (WebView2)
        window = webview.create_window(
            title="PassDesk - Quản Lý Mật Khẩu & Tài Sản Doanh Nghiệp",
            url=f"http://127.0.0.1:{port}",
            width=1320,
            height=840,
            min_size=(960, 640),
            background_color="#0c0d12",
            text_select=True
        )
        webview.start(private_mode=False)
    except Exception as e:
        err_msg = traceback.format_exc()
        with open(os.path.join(BASE_DIR, "desktop_error.log"), "a", encoding="utf-8") as f:
            f.write(f"GUI error: {err_msg}\n")
        show_error("PassDesk Lỗi Giao Diện", f"Lỗi khởi tạo cửa sổ Desktop:\n{e}")

if __name__ == "__main__":
    main()
