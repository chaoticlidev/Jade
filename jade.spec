# -*- mode: python ; coding: utf-8 -*-

block_cipher = None

a = Analysis(
    ['jade_cli.py'],
    pathex=[],
    binaries=[],
    datas=[
        ('config', 'config'),          # Bakes your config folder into the exe
        ('jade', 'jade'),              # Bakes your entire jade package folder
    ],
    hiddenimports=[
        'jade.database',
        'jade.security',
        'jade.logging_setup',
        'keyring',
        'structlog',
        'jade.portfolio',
        'jade.data.providers',
        'jade.tui',
        'jade.web',
        'textual',
        'uvicorn.logging',
        'uvicorn.loops',
        'uvicorn.loops.auto',
        'uvicorn.protocols',
        'uvicorn.protocols.http',
        'uvicorn.protocols.http.auto',
        'uvicorn.protocols.websockets',
        'uvicorn.protocols.websockets.auto',
        'uvicorn.lifespan',
        'uvicorn.lifespan.on',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='Jade',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=True, # Keeps the black terminal window open so you can see errors
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='Jade',
)