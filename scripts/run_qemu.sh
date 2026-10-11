#!/usr/bin/env bash
# ==============================================================================
# Artan Linux - QEMU Live ISO Test Runner
# Launches the compiled Artan Linux Live ISO in QEMU with hardware acceleration,
# standard VGA display, USB tablet cursor, audio, and network.
#
# Usage:
#   ./scripts/run_qemu.sh [ISO_PATH] [--uefi] [--disk] [--ram MB] [--cores N] [--vga TYPE]
# ==============================================================================

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

RAM="${RAM:-4096}"          # MB (default: 4GB)
CORES="${CORES:-4}"         # CPU cores
VGA=""
ISO_PATH=""

usage() {
  cat <<USAGE
Artan Linux QEMU Test Başlatıcı

Kullanım: $0 [ISO_PATH] [seçenekler]

Seçenekler:
  --iso PATH     Çalıştırılacak ISO dosyası (öntanımlı: build-iso/output/*.iso)
  --uefi         OVMF ile UEFI modunda başlat
  --disk         Calamares kurulumu için 20G qcow2 test diski bağla
  --ram MB       Bellek miktarı (öntanımlı: $RAM)
  --cores N      CPU çekirdek sayısı (öntanımlı: $CORES)
  --vga TYPE     QEMU VGA tipi: std | virtio | qxl (öntanımlı: std [BIOS] / virtio [UEFI])
  -h, --help     Bu yardımı göster
USAGE
}

while [ $# -gt 0 ]; do
  case "$1" in
    --iso)    ISO_PATH="$2"; shift 2 ;;
    --uefi)   USE_UEFI=1; shift ;;
    --disk)   CREATE_DISK=1; shift ;;
    --ram)    RAM="$2"; shift 2 ;;
    --cores)  CORES="$2"; shift 2 ;;
    --vga)    VGA="$2"; shift 2 ;;
    -h|--help) usage; exit 0 ;;
    -*)       echo "[-] Bilinmeyen seçenek: $1"; usage; exit 1 ;;
    *)        ISO_PATH="$1"; shift ;;
  esac
done

# Determine VGA default: std for BIOS (reliable SeaBIOS VBE), virtio for UEFI (Wayland/KMS)
if [ -z "$VGA" ]; then
  if [ "$USE_UEFI" = "1" ]; then
    VGA="virtio"
  else
    VGA="std"
  fi
fi

DEFAULT_ISO="$PROJECT_ROOT/build-iso/output/Artan-Linux-1.0.0.202610-amd64.iso"
DISK_IMAGE="$PROJECT_ROOT/build-iso/output/artan-test-disk.qcow2"
DISK_SIZE="20G"

# Resolve ISO path (argument > default name > first ISO in output/)
ISO_PATH="${ISO_PATH:-$DEFAULT_ISO}"
if [ ! -f "$ISO_PATH" ]; then
  FOUND_ISO=$(ls -1 "$PROJECT_ROOT/build-iso/output"/*.iso 2>/dev/null | head -n 1 || true)
  if [ -n "$FOUND_ISO" ] && [ -f "$FOUND_ISO" ]; then
    ISO_PATH="$FOUND_ISO"
  fi
fi

echo "============================================================"
echo "  🖥️  Artan Linux QEMU Test Başlatıcı"
echo "============================================================"

# Check if QEMU is installed
if ! command -v qemu-system-x86_64 &>/dev/null; then
  echo "[-] Hata: qemu-system-x86_64 bulunamadı."
  echo "[+] Yüklemek için:"
  echo "    Debian/Ubuntu/WSL: sudo apt update && sudo apt install -y qemu-system-x86 qemu-utils ovmf"
  echo "    Arch Linux:       sudo pacman -S qemu-desktop edk2-ovmf"
  echo "    Fedora:           sudo dnf install qemu-system-x86 edk2-ovmf"
  exit 1
fi

# Check if ISO exists
if [ ! -f "$ISO_PATH" ]; then
  echo "[-] Hata: ISO dosyası bulunamadı: $ISO_PATH"
  echo "    Lütfen önce ISO dosyasını derleyin:"
  echo "    cd build-iso && sudo ./build.sh   (veya: make iso)"
  exit 1
fi

echo "  📦 ISO Dosyası  : $ISO_PATH"
echo "  ⚡ Bellek (RAM) : ${RAM} MB"
echo "  🧠 CPU Çekirdek : ${CORES} Çekirdek"

# Determine KVM hardware acceleration
QEMU_ACCEL_OPTS=()
if [ -e /dev/kvm ] && [ -r /dev/kvm ] && [ -w /dev/kvm ]; then
  echo "  🚀 Donanım İvmelendirme : KVM Aktif (En Yüksek Performans)"
  QEMU_ACCEL_OPTS+=("-enable-kvm" "-cpu" "host")
else
  echo "  ⚠️  Donanım İvmelendirme : KVM Yok (TCG Yazılımsal Emülasyon)"
  # "max" yerine somut bir model kullan: TCG altında llvmpipe'in LLVM JIT'i
  # "64-bit code requested on a subtarget that doesn't support it" ile segfault
  # edebiliyor. Skylake-Client iyi bir 64-bit alt hedef sağlar.
  QEMU_ACCEL_OPTS+=("-cpu" "Skylake-Client")
fi

# Detect UEFI firmware (OVMF)
UEFI_OPTS=()
if [ "$USE_UEFI" = "1" ]; then
  OVMF_PATHS=(
    "/usr/share/OVMF/OVMF_CODE.fd"
    "/usr/share/edk2-ovmf/x64/OVMF_CODE.fd"
    "/usr/share/edk2/ovmf/OVMF_CODE.fd"
    "/usr/share/ovmf/OVMF.fd"
  )
  for p in "${OVMF_PATHS[@]}"; do
    if [ -f "$p" ]; then
      echo "  🛡️  Boot Modu     : UEFI (OVMF: $p)"
      UEFI_OPTS+=("-bios" "$p")
      break
    fi
  done
  if [ ${#UEFI_OPTS[@]} -eq 0 ]; then
    echo "  [!] Uyarı: OVMF UEFI firmware dosyası bulunamadı, BIOS modunda başlatılıyor."
  fi
else
  echo "  💿 Boot Modu     : Standart BIOS / Hybrid MBR"
fi

# Optional test disk for Calamares installation testing
DISK_OPTS=()
if [ "$CREATE_DISK" = "1" ]; then
  if [ ! -f "$DISK_IMAGE" ]; then
    echo "  💾 Sanal Disk    : ${DISK_SIZE} QCOW2 oluşturuluyor ($DISK_IMAGE)..."
    qemu-img create -f qcow2 "$DISK_IMAGE" "$DISK_SIZE" >/dev/null
  else
    echo "  💾 Sanal Disk    : Mevcut disk bağlanıyor ($DISK_IMAGE)"
  fi
  DISK_OPTS+=("-drive" "file=$DISK_IMAGE,format=qcow2,if=virtio")
fi

# Audio configuration
AUDIO_OPTS=()
if qemu-system-x86_64 -audiodev help 2>&1 | grep -q "pa"; then
  AUDIO_OPTS+=("-audiodev" "pa,id=snd0" "-device" "intel-hda" "-device" "hda-duplex,audiodev=snd0")
elif qemu-system-x86_64 -audiodev help 2>&1 | grep -q "alsa"; then
  AUDIO_OPTS+=("-audiodev" "alsa,id=snd0" "-device" "intel-hda" "-device" "hda-duplex,audiodev=snd0")
else
  AUDIO_OPTS+=("-device" "intel-hda" "-device" "hda-duplex")
fi

# WSLg workaround: Weston shared-memory hatası yüzünden GTK GL "COPY MODE"a düşüp
# ekran güncellemelerini bozuyor. WSL içindeyken GL'yi kapat (native Linux'ta dokunma).
DISPLAY_OPTS=()
if grep -qiE 'microsoft|wsl' /proc/version 2>/dev/null; then
  DISPLAY_OPTS+=("-display" "gtk,gl=off")
fi

echo "============================================================"
echo "  ▶️  QEMU Sanal Makinesi Başlatılıyor..."
echo "  💡 İpucu: Fareyi pencereden çıkarmak için Ctrl+Alt tuşlarına basabilirsiniz."
echo "============================================================"

# Execute QEMU
qemu-system-x86_64 \
  "${DISPLAY_OPTS[@]}" \
  "${QEMU_ACCEL_OPTS[@]}" \
  -m "$RAM" \
  -smp "$CORES" \
  "${UEFI_OPTS[@]}" \
  -cdrom "$ISO_PATH" \
  -boot d \
  "${DISK_OPTS[@]}" \
  -vga "$VGA" \
  -device usb-ehci,id=ehci \
  -device usb-tablet \
  -nic user,model=virtio-net-pci \
  "${AUDIO_OPTS[@]}"
