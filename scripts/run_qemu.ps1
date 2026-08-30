<#
.SYNOPSIS
    LinOS Linux - QEMU ISO Test Runner for Windows (PowerShell)
.DESCRIPTION
    Runs the compiled LinOS Live ISO in QEMU on Windows with WHPX / TCG acceleration,
    standard VGA display, USB tablet mouse integration, audio, and network.
#>

param(
    [string]$IsoPath = "",
    [int]$RamMB = 4096,
    [int]$Cores = 4,
    # VGA adapter: "std" for BIOS (reliable SeaBIOS VBE/GRUB), "virtio" for UEFI (Wayland/KMS)
    [string]$Vga = "",
    [switch]$Uefi,
    [switch]$CreateDisk
)

$ErrorActionPreference = "Stop"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Definition
$ProjectRoot = Split-Path -Parent $ScriptDir

# Determine default VGA: std for BIOS (SeaBIOS VBE), virtio for UEFI
if (-not $Vga) {
    if ($Uefi) {
        $Vga = "virtio"
    } else {
        $Vga = "std"
    }
}

# Single source of truth: package.json version (e.g. "1.0.0" -> "1.0")
$PkgVersion = (Get-Content (Join-Path $ProjectRoot "package.json") -Raw | ConvertFrom-Json).version
$DistroVersion = ($PkgVersion -split '\.')[0..1] -join '.'

# Locate ISO (argument > versioned default name > first ISO in output/)
if (-not $IsoPath) {
    $DefaultIso = Join-Path $ProjectRoot "build-iso\output\LinOS-$DistroVersion-amd64.iso"
    if (Test-Path $DefaultIso) {
        $IsoPath = $DefaultIso
    } else {
        $Found = Get-ChildItem (Join-Path $ProjectRoot "build-iso\output\*.iso") -ErrorAction SilentlyContinue | Select-Object -First 1
        if ($Found) {
            $IsoPath = $Found.FullName
        } else {
            $IsoPath = $DefaultIso
        }
    }
}

Write-Host "============================================================" -ForegroundColor Cyan
Write-Host "  🖥️  LinOS QEMU Windows Test Başlatıcı" -ForegroundColor Cyan
Write-Host "============================================================" -ForegroundColor Cyan

# Locate QEMU executable
$QemuExe = $null
$QemuCandidates = @(
    "qemu-system-x86_64.exe",
    "C:\Program Files\qemu\qemu-system-x86_64.exe",
    "C:\Program Files (x86)\qemu\qemu-system-x86_64.exe",
    "$env:LOCALAPPDATA\Programs\qemu\qemu-system-x86_64.exe"
)

foreach ($c in $QemuCandidates) {
    $cmd = Get-Command $c -ErrorAction SilentlyContinue
    if ($cmd) {
        $QemuExe = $cmd.Source
        break
    } elseif (Test-Path $c) {
        $QemuExe = $c
        break
    }
}

if (-not $QemuExe) {
    Write-Host "[-] Hata: qemu-system-x86_64.exe bulunamadı." -ForegroundColor Red
    Write-Host "[+] QEMU'yu Windows'a yüklemek için:" -ForegroundColor Yellow
    Write-Host "    winget install SoftwareFreedomConservancy.QEMU" -ForegroundColor White
    Write-Host "    veya https://www.qemu.org/download/#windows adresinden indirin." -ForegroundColor White
    exit 1
}

# Check if ISO exists
if (-not (Test-Path $IsoPath)) {
    Write-Host "[-] Hata: ISO dosyası bulunamadı: $IsoPath" -ForegroundColor Red
    Write-Host "    Lütfen önce ISO dosyasını WSL veya Linux ortamında derleyin:" -ForegroundColor Yellow
    Write-Host "    wsl -d Debian -e bash -c 'cd /mnt/c/Onur/_LinOS_Linux/build-iso && sudo ./build.sh'" -ForegroundColor White
    exit 1
}

Write-Host "  📦 QEMU Yolu    : $QemuExe" -ForegroundColor Gray
Write-Host "  💿 ISO Dosyası  : $IsoPath" -ForegroundColor Green
Write-Host "  ⚡ Bellek (RAM) : $RamMB MB" -ForegroundColor Gray
Write-Host "  🧠 CPU Çekirdek : $Cores Çekirdek" -ForegroundColor Gray
Write-Host "  🖥️  VGA Tipi     : $Vga" -ForegroundColor Gray

# UEFI firmware detection
$UefiArgs = @()
if ($Uefi) {
    $QemuDir = Split-Path -Parent $QemuExe
    $OvmfCandidates = @(
        (Join-Path $QemuDir "share\edk2-x86_64-code.fd"),
        (Join-Path $QemuDir "share\OVMF.fd"),
        (Join-Path $QemuDir "share\qemu\edk2-x86_64-code.fd"),
        (Join-Path $QemuDir "edk2-x86_64-code.fd"),
        (Join-Path $QemuDir "OVMF.fd"),
        "\\wsl$\Debian\usr\share\OVMF\OVMF_CODE.fd",
        "\\wsl$\Debian\usr\share\ovmf\OVMF.fd",
        "\\wsl$\Arch\usr\share\edk2-ovmf\x64\OVMF_CODE.fd"
    )
    $FoundOvmf = $null
    foreach ($cand in $OvmfCandidates) {
        if (Test-Path $cand) {
            $FoundOvmf = $cand
            break
        }
    }
    if ($FoundOvmf) {
        Write-Host "  🛡️  Boot Modu     : UEFI (OVMF: $FoundOvmf)" -ForegroundColor Cyan
        $UefiArgs = @("-bios", "`"$FoundOvmf`"")
    } else {
        Write-Host "  [!] Uyarı: OVMF UEFI firmware dosyası bulunamadı, BIOS modunda başlatılıyor." -ForegroundColor Yellow
    }
} else {
    Write-Host "  💿 Boot Modu     : Standart BIOS / Hybrid MBR" -ForegroundColor Gray
}

# Acceleration args
$QemuArgs = @(
    "-accel", "whpx",
    "-accel", "tcg",
    # Somut bir CPU modeli: WHPX/TCG altında llvmpipe LLVM JIT çökmesini önler
    "-cpu", "Skylake-Client",
    "-m", "$RamMB",
    "-smp", "$Cores"
) + $UefiArgs + @(
    "-cdrom", "`"$IsoPath`"",
    "-boot", "d",
    "-vga", $Vga,
    "-device", "usb-ehci,id=ehci",
    "-device", "usb-tablet",
    "-nic", "user,model=virtio-net-pci",
    "-audiodev", "dsound,id=snd0",
    "-device", "intel-hda",
    "-device", "hda-duplex,audiodev=snd0"
)

# Optional disk
if ($CreateDisk) {
    $DiskPath = Join-Path $ProjectRoot "build-iso\output\linos-test-disk.qcow2"
    $QemuImg = Join-Path (Split-Path -Parent $QemuExe) "qemu-img.exe"
    if (-not (Test-Path $DiskPath)) {
        if (Test-Path $QemuImg) {
            Write-Host "  💾 20GB Test Diski oluşturuluyor ($DiskPath)..." -ForegroundColor Yellow
            & $QemuImg create -f qcow2 "$DiskPath" 20G | Out-Null
        }
    }
    if (Test-Path $DiskPath) {
        $QemuArgs += @("-drive", "file=`"$DiskPath`",format=qcow2,if=virtio")
    }
}

Write-Host "============================================================" -ForegroundColor Cyan
Write-Host "  ▶️  QEMU Sanal Makinesi Başlatılıyor..." -ForegroundColor Cyan
Write-Host "  💡 İpucu: Fareyi pencereden çıkarmak için Ctrl+Alt tuşlarına basabilirsiniz." -ForegroundColor Yellow
Write-Host "============================================================" -ForegroundColor Cyan

Start-Process -FilePath $QemuExe -ArgumentList ($QemuArgs -join " ") -NoNewWindow -Wait
