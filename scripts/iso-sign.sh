#!/usr/bin/env bash
# ==============================================================================
# ArtanOS - ISO GPG İmza Betiği
# Derlenen ISO dosyasını GPG ile imzalar ve imza dosyasını aynı klasöre yazar.
# ==============================================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

ISO_DIR="$PROJECT_ROOT/build-iso/output"
GPG_EMAIL="${GPG_EMAIL:-}"   # Ortam değişkeninden veya argümandan alınır
GPG_KEY_ID="${GPG_KEY_ID:-}"

usage() {
  echo "Kullanım: $0 [GPG_EMAIL_ANAHTAR_ID]"
  echo ""
  echo "Ortam değişkenleri:"
  echo "  GPG_EMAIL   İmzalamak için kullanılacak GPG e-posta / anahtar kimliği"
  echo ""
  echo "Örnek:"
  echo "  GPG_EMAIL=security@artan.os $0"
  echo "  $0 security@artan.os"
  exit 1
}

# Argüman olarak GPG kimliği verilmişse ortam değişkenine ata
if [ $# -ge 1 ]; then
  GPG_EMAIL="$1"
fi

if [ -z "$GPG_EMAIL" ]; then
  echo "[-] Hata: GPG e-posta veya anahtar kimliği belirtilmedi."
  usage
fi

# ISO dosyasını bul
ISO_FILE=$(ls -1 "$ISO_DIR"/*.iso 2>/dev/null | head -n 1 || true)
if [ -z "$ISO_FILE" ] || [ ! -f "$ISO_FILE" ]; then
  echo "[-] Hata: $ISO_DIR klasöründe .iso dosyası bulunamadı."
  echo "    Önce 'make iso' ile ISO derlemeniz gerekir."
  exit 1
fi

# gpg kontrolü
if ! command -v gpg >/dev/null 2>&1; then
  echo "[-] Hata: 'gpg' komutu bulunamadı. GnuPG kurulu olduğundan emin olun."
  echo "    Debian/Ubuntu: sudo apt-get install gnupg"
  exit 1
fi

# Anahtarın mevcut olup olmadığını kontrol et
if ! gpg --list-secret-keys "$GPG_EMAIL" >/dev/null 2>&1; then
  echo "[-] Hata: '$GPG_EMAIL' için gizli anahtar anahtar çubugunda bulunamadı."
  echo "    Mevcut gizli anahtarlar:"
  gpg --list-secret-keys --keyid-format LONG || true
  exit 1
fi

SIG_FILE="${ISO_FILE}.asc"

echo "============================================================"
echo "  🔐 ArtanOS ISO GPG İmza İşlemi"
echo "============================================================"
echo "  ISO dosyası : $ISO_FILE"
echo "  GPG anahtarı: $GPG_EMAIL"
echo "  İmza dosyası: $SIG_FILE"
echo "------------------------------------------------------------"

# Ayırtımlı (detached) ASCII zengin metin imza oluştur
gpg --armor --detach-sign --default-key "$GPG_EMAIL" --output "$SIG_FILE" "$ISO_FILE"

echo "============================================================"
echo "  ✅ Başarılı! İmza dosyası oluşturuldu:"
echo "  📁 $SIG_FILE"
echo "============================================================"

# İmzanın hemen doğrulanması (opsiyonel, önce anahtarın alıcı tarafında olmalı)
if gpg --verify "$SIG_FILE" "$ISO_FILE" >/dev/null 2>&1; then
  echo "  ✅ İmza doğrulama testi başarılı."
else
  echo "  [!] İmza doğrulama testi atlandı (alıcı tarafında 'gpg --import' ile ortak anahtarı içe aktarın)."
fi
