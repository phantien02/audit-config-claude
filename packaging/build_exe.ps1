# Build AuditConfig.exe (GUI) bằng PyInstaller.
# Dùng: chạy từ đâu cũng được, script tự chuyển về thư mục gốc repo.
#   powershell -ExecutionPolicy Bypass -File packaging\build_exe.ps1
$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

# 1) Dò Python hợp lệ (né PATH lệch: python/pip trần có thể trỏ sai).
function Find-Python {
    $py = Get-Command py -ErrorAction SilentlyContinue
    if ($py) {
        & py -3 -c "import sys" 2>$null
        if ($LASTEXITCODE -eq 0) { return @{ Exe = "py"; Pre = @("-3") } }
    }
    $wa = Join-Path $env:LOCALAPPDATA "Microsoft\WindowsApps\python.exe"
    if (Test-Path $wa) { return @{ Exe = $wa; Pre = @() } }
    $p = Get-Command python -ErrorAction SilentlyContinue
    if ($p) { return @{ Exe = $p.Source; Pre = @() } }
    throw "Khong tim thay Python 3. Cai Python 3 roi chay lai."
}
$PY = Find-Python
Write-Host "Dung Python: $($PY.Exe) $($PY.Pre -join ' ')"

# 2) Cai phu thuoc build: offline neu co packaging\vendor, khong thi online.
# Luu y: $ErrorActionPreference="Stop" KHONG bat loi tu native exe (pip/PyInstaller)
# theo ma thoat != 0, nen phai kiem tra $LASTEXITCODE thu cong sau moi lenh.
$vendor = Join-Path $PSScriptRoot "vendor"
if (Test-Path $vendor) {
    Write-Host "Cai OFFLINE tu $vendor"
    & $PY.Exe @($PY.Pre) -m pip install --no-index --find-links $vendor pyinstaller openpyxl
} else {
    Write-Host "Cai ONLINE pyinstaller + openpyxl"
    & $PY.Exe @($PY.Pre) -m pip install pyinstaller openpyxl
}
if ($LASTEXITCODE -ne 0) { throw "pip install that bai (ma thoat $LASTEXITCODE). Kiem tra mang hoac packaging\vendor." }

# 3) Build .exe (mot file, khong console den).
& $PY.Exe @($PY.Pre) -m PyInstaller --onefile --windowed --name AuditConfig `
    --hidden-import openpyxl --collect-submodules openpyxl `
    app.py
if ($LASTEXITCODE -ne 0) { throw "PyInstaller that bai (ma thoat $LASTEXITCODE)." }

$exe = Join-Path $root "dist\AuditConfig.exe"
if (Test-Path $exe) {
    Write-Host "XONG. File: $exe"
} else {
    throw "Build khong tao ra $exe"
}
