# -*- mode: python ; coding: utf-8 -*-


a = Analysis(
    ['service_entry.py'],
    pathex=['C:/dev/sandbox/JEV-NPC'],
    binaries=[],
    datas=[],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['transformers', 'matplotlib', 'IPython', 'pandas', 'scipy', 'cv2', 'triton', 'torchaudio', 'torchvision', 'pytest', 'tensorboard'],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='JEV-NPC-service',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=['C:/dev/sandbox/JEV-NPC/assets/app/icon.ico'],
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='JEV-NPC-service',
)
