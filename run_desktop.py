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
    webview.settings['ALLOW_DOWNLOADS'] = True
    webview.settings['ALLOW_FILE_URLS'] = True
    import uvicorn
    from src.app import app, set_desktop_window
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

def watch_and_apply_theme():
    """Tự động đồng bộ giao diện Dark Mode và Icon cho thanh tiêu đề Windows (DWM)"""
    for _ in range(60):
        time.sleep(0.15)
        try:
            user32 = ctypes.windll.user32
            dwmapi = ctypes.windll.dwmapi
            title = "FIX 247 PassDesk - Quản Lý Mật Khẩu & Tài Sản Doanh Nghiệp"
            hwnd = user32.FindWindowW(None, title)
            if hwnd:
                # 1. Dark mode attribute
                val = ctypes.c_int(1)
                res = dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(val), ctypes.sizeof(val))
                if res != 0:
                    dwmapi.DwmSetWindowAttribute(hwnd, 19, ctypes.byref(val), ctypes.sizeof(val))
                
                # 2. Caption color #0f1118 (COLORREF: 0x0018110F)
                caption = ctypes.c_int(0x0018110F)
                dwmapi.DwmSetWindowAttribute(hwnd, 35, ctypes.byref(caption), ctypes.sizeof(caption))
                
                # 3. Text color #f8fafc (COLORREF: 0x00FCFAF8)
                text_col = ctypes.c_int(0x00FCFAF8)
                dwmapi.DwmSetWindowAttribute(hwnd, 36, ctypes.byref(text_col), ctypes.sizeof(text_col))
                
                # 4. Set PassDesk Icon (Check bundled _MEIPASS and BASE_DIR)
                ico_candidates = [
                    os.path.join(getattr(sys, '_MEIPASS', ''), 'passdesk.ico'),
                    os.path.join(BASE_DIR, 'passdesk.ico'),
                    os.path.join(os.path.dirname(__file__) if '__file__' in globals() else '', 'passdesk.ico')
                ]
                ico_path = next((p for p in ico_candidates if p and os.path.exists(p)), None)
                if ico_path:
                    abs_ico = os.path.abspath(ico_path)
                    hicon_sm = user32.LoadImageW(0, abs_ico, 1, 16, 16, 0x00000010)
                    hicon_lg = user32.LoadImageW(0, abs_ico, 1, 32, 32, 0x00000010)
                    if hicon_sm:
                        user32.SendMessageW(hwnd, 0x0080, 0, hicon_sm) # WM_SETICON ICON_SMALL
                    if hicon_lg:
                        user32.SendMessageW(hwnd, 0x0080, 1, hicon_lg) # WM_SETICON ICON_BIG
                    # Permanent class icon binding
                    try:
                        SetClassLong = getattr(user32, 'SetClassLongPtrW', getattr(user32, 'SetClassLongW', None))
                        if SetClassLong and hicon_lg:
                            SetClassLong(hwnd, -14, hicon_lg) # GCLP_HICON
                        if SetClassLong and hicon_sm:
                            SetClassLong(hwnd, -34, hicon_sm) # GCLP_HICONSM
                    except Exception:
                        pass
                break
        except Exception:
            pass

def main():
    port = find_free_port()
    server_thread = threading.Thread(target=run_backend, args=(port,), daemon=True)
    server_thread.start()

    # Chờ 0.6s để server backend sẵn sàng
    time.sleep(0.6)

    try:
        # Khởi động thread đồng bộ màu thanh tiêu đề Windows
        threading.Thread(target=watch_and_apply_theme, daemon=True).start()

        # Mở cửa sổ Desktop App Native Windows (WebView2 Frameless macOS 27 Style)
        window = webview.create_window(
            title="FIX 247 PassDesk - Quản Lý Mật Khẩu & Tài Sản Doanh Nghiệp",
            url=f"http://127.0.0.1:{port}",
            width=1320,
            height=840,
            min_size=(960, 640),
            frameless=True,
            easy_drag=False,
            background_color="#0b0d12",
            text_select=True
        )
        set_desktop_window(window)
        webview.start(private_mode=False)
    except Exception as e:
        err_msg = traceback.format_exc()
        with open(os.path.join(BASE_DIR, "desktop_error.log"), "a", encoding="utf-8") as f:
            f.write(f"GUI error: {err_msg}\n")
        show_error("PassDesk Lỗi Giao Diện", f"Lỗi khởi tạo cửa sổ Desktop:\n{e}")

if __name__ == "__main__":
    main()
