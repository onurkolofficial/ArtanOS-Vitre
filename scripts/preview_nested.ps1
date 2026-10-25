<#
.SYNOPSIS
    Artan Linux / Vitre Desktop - WSLg Nested Canlı Geliştirme Oturumu Başlatıcı (PowerShell)
.DESCRIPTION
    Windows 11 üzerinde WSL2 + WSLg kullanarak Arvit Wayland Kompozitörü ve
    Vitre Shell masaüstü ortamını (Dock, Üst Bar, Uygulamalar, Alt+Tab, Frosted Blur)
    canlı pencere olarak başlatır.
#>

param(
    [string]$Distro = "Debian"
)

$ErrorActionPreference = "Stop"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Definition
$ProjectRoot = Split-Path -Parent $ScriptDir

Write-Host "============================================================" -ForegroundColor Cyan
Write-Host "  ✨ Artan Linux / Vitre Desktop - WSLg Nested Geliştirme" -ForegroundColor Cyan
Write-Host "============================================================" -ForegroundColor Cyan

# Check if WSL is available
if (-not (Get-Command "wsl.exe" -ErrorAction SilentlyContinue)) {
    Write-Error "WSL (Windows Subsystem for Linux) bulunamadı. Lütfen WSL2 ve WSLg'nin yüklü olduğundan emin olun."
    exit 1
}

# Resolve WSL path for project root
$WslProjectRoot = $ProjectRoot.Replace("\", "/").Replace("C:", "/mnt/c").Replace("c:", "/mnt/c")

Write-Host "-> Dağıtım: $Distro" -ForegroundColor Gray
Write-Host "-> Proje Dizini (WSL): $WslProjectRoot" -ForegroundColor Gray
Write-Host "-> Nested Vitre oturumu başlatılıyor..." -ForegroundColor Green
Write-Host "-> 💡 İpucu: Windows Alt+Tab'ı yakaladığı için Vitre pencere menüsünü 'Ctrl+Tab' veya 'F6' ile kontrol edebilirsiniz." -ForegroundColor Cyan
Write-Host "-> (Sonlandırmak için oturum penceresini kapatın veya Ctrl+C yapın)`n" -ForegroundColor Yellow

# Ensure LF line endings on the runner scripts in case git modified them
wsl -d $Distro bash -c "sed -i 's/\r$//' '$WslProjectRoot/scripts/run_wsl_nested.sh' '$WslProjectRoot/scripts/nested_autostart.sh' 2>/dev/null || true; chmod +x '$WslProjectRoot/scripts/run_wsl_nested.sh' '$WslProjectRoot/scripts/nested_autostart.sh'"

# Run the nested session
wsl -d $Distro bash -l -c "cd '$WslProjectRoot' && ./scripts/run_wsl_nested.sh"
