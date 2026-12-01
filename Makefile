# Artan OS - Unified Task Runner (Linux / WSL)
# Windows kullanıcıları npm betiklerini kullanabilir: npm run build:deb, npm test, npm run qemu

PYTHON ?= python3
CURSOR_DIR = $(shell pwd)/config/cursors
CURSOR_THEMES = vitre_dark_24 vitre_dark_48 vitre_light_24 vitre_light_48 \
                 vitre_white_glass_24 vitre_white_glass_48 vitre_black_glass_24 vitre_black_glass_48

.PHONY: help preview preview-arvit preview-switcher deb locales test test-services test-build iso iso-clean iso-sha iso-sha-file iso-sign iso-verify qemu qemu-uefi qemu-disk clean install-cursors uninstall-cursors

help: ## Kullanılabilir hedefleri listele
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-18s\033[0m %s\n", $$1, $$2}'

install-cursors: ## Cursor theme'leri ~/.local/share/icons/ altına symlink'le (dev preview için)
	@echo "  Cursor themes -> ~/.local/share/icons/"
	@mkdir -p ~/.local/share/icons
	@for theme in $(CURSOR_THEMES); do \
		ln -sfn "$(CURSOR_DIR)/$$theme" ~/.local/share/icons/$$theme 2>/dev/null || true; \
	done

uninstall-cursors: ## Cursor theme symlink'lerini kaldır
	@echo "  Removing cursor theme symlinks..."
	@for theme in $(CURSOR_THEMES); do \
		rm -f ~/.local/share/icons/$$theme 2>/dev/null || true; \
	done

preview: install-cursors ## Native (PySide6) masaüstü kabuğunu önizleme olarak başlat
	$(PYTHON) src/vitre_shell/main.py

preview-arvit: install-cursors ## Arvit kompozitorü + PySide6 shell'i iç içe (nested) başlat (Linux / WSLg)
	./scripts/run_wsl_nested.sh

preview-switcher: ## Alt+Tab pencere değiştirici ekranını test pencereleriyle doğrudan başlat
	$(PYTHON) scripts/preview_switcher.py

preview-installer:
	$(PYTHON) src/vitre_installer/main.py --simulate

deb: ## Tüm Debian (.deb) paketlerini dist/ klasörüne derle
	$(PYTHON) scripts/build_deb.py

arvit: ## Arvit Kompositör Build
	$(PYTHON) scripts/build_arvit.py

locales: ## Çoklu dil kataloglarını (.pot, .po, .mo) derle
	$(PYTHON) scripts/compile_locales.py

test: ## Tüm testleri çalıştır (bellek optimizasyonlu runner)
	$(PYTHON) scripts/run_tests.py

test-services: ## Shell servis testlerini çalıştır
	$(PYTHON) -m unittest tests.test_services -v

test-build: ## Paket derleme ve bütünlük testini çalıştır
	$(PYTHON) -m unittest tests.test_build -v

iso: ## Boot edilebilir Debian Live ISO imajını derle (root gerektirir)
	cd build-iso && sudo ./build.sh

iso-clean: ## ISO derleme çalışma alanını ve çıktıları temizle
	cd build-iso && sudo ./build.sh clean

ISO_DIR = build-iso/output
ISO_FILE = $(wildcard $(ISO_DIR)/*.iso)

iso-sha: ## Derlenen ISO'nun SHA-256 özetini ekrana yazdır
	@if [ -z "$(ISO_FILE)" ]; then \
		echo "[-] Hata: $(ISO_DIR)/ klasöründe .iso dosyası bulunamadı."; \
		exit 1; \
	fi
	@echo "=== SHA-256 özeti: $(ISO_FILE) ==="
	@sha256sum $(ISO_FILE)

iso-sha-file: ## ISO'nun yanına <dosya>.sha256 şeklinde SHA-256 imza dosyası oluşturur
	@if [ -z "$(ISO_FILE)" ]; then \
		echo "[-] Hata: $(ISO_DIR)/ klasöründe .iso dosyası bulunamadı."; \
		exit 1; \
	fi
	@sha256sum $(ISO_FILE) > "$(ISO_FILE).sha256"
	@echo "[+] SHA-256 dosyası oluşturuldu: $(ISO_FILE).sha256"
	@cat "$(ISO_FILE).sha256"

iso-sign: ## ISO dosyasını GPG ile imzalar (.iso.asc dosyasını build-iso/output/ altına yazar)
	./scripts/iso-sign.sh $(GPG_EMAIL)

iso-verify: ## ISO imzasını doğrular (.iso.asc dosyası ile)
	@if [ -z "$(ISO_FILE)" ]; then \
		echo "[-] Hata: $(ISO_DIR)/ klasöründe .iso dosyası bulunamadı."; \
		exit 1; \
	fi
	@if [ ! -f "$(ISO_FILE).asc" ]; then \
		echo "[-] Hata: İmza dosyası $(ISO_FILE).asc bulunamadı."; \
		exit 1; \
	fi
	gpg --verify "$(ISO_FILE).asc" "$(ISO_FILE)"

generate-boot: ## Boot üretim
	$(PYTHON) scripts/generate_boot_splash.py

generate-grub: ## Grub üretim
	$(PYTHON) scripts/generate_grub_theme.py

qemu: ## Derlenen ISO'yu QEMU'da başlat
	./scripts/run_qemu.sh

qemu-uefi: ## ISO'yu QEMU'da UEFI (OVMF) modunda başlat
	./scripts/run_qemu.sh --uefi

qemu-disk: ## ISO'yu QEMU'da 20G test diski ile başlat (Calamares kurulumu)
	./scripts/run_qemu.sh --disk

clean: ## Geçici derleme çıktıları ve önbellekleri temizle
	rm -rf dist build_deb_tmp
	find . -type d -name __pycache__ -not -path "./.git/*" -exec rm -rf {} +
