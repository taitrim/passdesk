@echo off
chcp 65001 > nul
title Khởi Động PassDesk
cd /d "%~dp0"
start "" pythonw.exe run_desktop.py
