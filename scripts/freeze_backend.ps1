$ErrorActionPreference = 'Stop'
$taskRoot = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $taskRoot
$env:PYTHONIOENCODING = 'utf-8'
$env:PYTHONHASHSEED = '0'
$env:PYINSTALLER_CONFIG_DIR = Join-Path $taskRoot '.cache\pyinstaller'
& (Join-Path $taskRoot '.venv\Scripts\python.exe') -B scripts/bounded-python.py --log-dir .cache/build-memory --module PyInstaller -- --noconfirm --onedir --console --name JEV-NPC-service --paths $taskRoot --distpath packaging/backend --workpath packaging/work --specpath packaging --icon (Join-Path $taskRoot 'assets\app\icon.ico') --exclude-module transformers --exclude-module matplotlib --exclude-module IPython --exclude-module pandas --exclude-module scipy --exclude-module cv2 --exclude-module triton --exclude-module torchaudio --exclude-module torchvision --exclude-module pytest --exclude-module tensorboard packaging/service_entry.py
if ($LASTEXITCODE -ne 0) { throw 'Native backend packaging failed' }
