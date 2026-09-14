# Artan Linux - Unified Task Runner (Linux / WSL)
# Windows kullanıcıları npm betiklerini kullanabilir: npm run build:deb, npm test, npm run qemu

PYTHON ?= python3

.PHONY: help preview preview-switcher deb locales test test-services test-build iso iso-clean qemu qemu-uefi qemu-disk clean

help: ## Kullanılabilir hedefleri listele
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-14s\033[0m %s\n", $$1, $$2}'

preview: ## Native (PySide6) masaüstü kabuğunu önizleme olarak başlat
	$(PYTHON) src/vitre_shell/main.py

preview-switcher: ## Alt+Tab pencere değiştirici ekranını test pencereleriyle doğrudan başlat
	$(PYTHON) scripts/preview_switcher.py

deb: ## Tüm Debian (.deb) paketlerini dist/ klasörüne derle
	$(PYTHON) scripts/build_deb.py

arvit: ## Arvit Kompositör Build
	$(PYTHON) scripts/build_arvit.py

locales: ## Çoklu dil kataloglarını (.pot, .po, .mo) derle
	$(PYTHON) scripts/compile_locales.py

test: ## Tüm testleri çalıştır (servisler + paket derleme)
	$(PYTHON) -m unittest discover -s tests -v

test-services: ## Shell servis testlerini çalıştır
	$(PYTHON) -m unittest tests.test_services -v

test-build: ## Paket derleme ve bütünlük testini çalıştır
	$(PYTHON) -m unittest tests.test_build -v

iso: ## Boot edilebilir Debian Live ISO imajını derle (root gerektirir)
	cd build-iso && sudo ./build.sh

iso-clean: ## ISO derleme çalışma alanını ve çıktıları temizle
	cd build-iso && sudo ./build.sh clean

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
