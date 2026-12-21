# -*- mode: python ; coding: utf-8 -*-
# ===== 理砚·SIGN-BEGIN =====
# 理砚数据工坊 · PyInstaller 打包配置
# 作者：李炎（AdamsLy） · 原创作品，保留署名权
# 用法（在 理砚电脑端 目录下执行）：
#   C:\Users\DongYD\.workbuddy\binaries\python\envs\default\Scripts\python.exe -m PyInstaller tools\liyan_studio.spec --noconfirm
# 产物：dist\理砚数据工坊\ 整个目录（拷走即可用，无需装 Python）
# ===== 理砚·SIGN-END =====

import os

block_cipher = None

ROOT = os.path.dirname(SPECPATH)   # spec 在 tools\ 下，工程根是其上一级

a = Analysis(
    [os.path.join(ROOT, 'app', 'main.py')],
    pathex=[ROOT],
    binaries=[],
    datas=[],
    hiddenimports=[
        # PySide6 按需导入，静态分析可能漏掉的子模块
        'PySide6.QtCore', 'PySide6.QtGui', 'PySide6.QtWidgets',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        # 明确排除用不到的大件，压体积
        'tkinter', 'matplotlib', 'numpy', 'pandas', 'PyQt5', 'PyQt6',
    ],
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='理砚数据工坊',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,          # GUI 程序，不开控制台
    disable_windowed_traceback=False,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=False,
    name='理砚数据工坊',
)
