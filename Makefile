# Artan Linux - Unified Task Runner (Linux / WSL)
# Windows kullanıcıları npm betiklerini kullanabilir: npm run build:deb, npm test, npm run qemu

PYTHON ?= python3
CURSOR_DIR = $(shell pwd)/config/cursors
CURSOR_THEMES = vitre_dark_24 vitre_dark_48 vitre_light_24 vitre_light_48 \
                 vitre_white_glass_24 vitre_white_glass_48 vitre_black_glass_24 vitre_black_glass_48

.PHONY: help preview preview-arvit preview-switcher deb locales test test-services test-build iso iso-clean qemu qemu-uefi qemu-disk clean install-cursors uninstall-cursors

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

preview-arvit: install-cursors ## Arvit kompozitorü + PySide6 shell'i başlat (Linux)
	@if [ ! -f arvit/build/arvit ]; then \
		echo "  Building arvit..."; \
		$(PYTHON) scripts/build_arvit.py --build-only; \
	fi
	XCURSOR_THEME=vitre_dark XCURSOR_SIZE=28 WAYLAND_DISPLAY=wayland-0 \
		$(PYTHON) src/vitre_shell/main.py & \
	arvit/build/arvit -s /dev/null & \
	wait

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
