/*
 * gpu.c — F4 GPU vendor detection and driver quirks.
 */
#include "arvit.h"
#include <GLES2/gl2.h>
#include <wlr/render/gles2.h>

void arvit_detect_gpu(struct arvit_server *srv) {
	memset(&srv->gpu, 0, sizeof(srv->gpu));
	srv->gpu.vendor = ARVIT_GPU_UNKNOWN;
	srv->gpu.has_hw_cursor = true;
	srv->gpu.needs_no_hw_cursor = false;

	if (!srv->renderer || !wlr_renderer_is_gles2(srv->renderer)) {
		srv->gpu.vendor = ARVIT_GPU_UNKNOWN;
		srv->gpu.needs_no_hw_cursor = true;
		setenv("WLR_NO_HARDWARE_CURSORS", "1", 1);
		return;
	}

	const char *renderer = (const char *)glGetString(GL_RENDERER);
	const char *vendor_str = (const char *)glGetString(GL_VENDOR);
	if (renderer) {
		strncpy(srv->gpu.renderer_string, renderer,
			sizeof(srv->gpu.renderer_string) - 1);
	}
	if (vendor_str) {
		strncpy(srv->gpu.vendor_name, vendor_str,
			sizeof(srv->gpu.vendor_name) - 1);
	}

	const char *r = srv->gpu.renderer_string;
	if (strstr(r, "NVIDIA") || strstr(r, "nvidia") ||
	    strstr(r, "NVK") || strstr(r, "nvk")) {
		srv->gpu.vendor = ARVIT_GPU_NVIDIA;
		srv->gpu.needs_no_hw_cursor = true;
		wlr_log(WLR_INFO, "Arvit: NVIDIA GPU detected (%s)", r);
	} else if (strstr(r, "AMD") || strstr(r, "ATI") ||
		   strstr(r, "Radeon") || strstr(r, "radeonsi")) {
		srv->gpu.vendor = ARVIT_GPU_AMD;
		wlr_log(WLR_INFO, "Arvit: AMD GPU detected (%s)", r);
	} else if (strstr(r, "Intel") || strstr(r, "Intel(R)") ||
		   strstr(r, "Mesa Intel")) {
		srv->gpu.vendor = ARVIT_GPU_INTEL;
		wlr_log(WLR_INFO, "Arvit: Intel GPU detected (%s)", r);
	} else if (strstr(r, "freedreno") || strstr(r, "kgsl")) {
		srv->gpu.vendor = ARVIT_GPU_QUALCOMM;
		wlr_log(WLR_INFO, "Arvit: Qualcomm GPU detected (%s)", r);
	} else if (strstr(r, "panfrost") || strstr(r, "Mali")) {
		srv->gpu.vendor = ARVIT_GPU_ARM_MALI;
		wlr_log(WLR_INFO, "Arvit: ARM Mali GPU detected (%s)", r);
	} else if (strstr(r, "virgl") || strstr(r, "virtio")) {
		srv->gpu.vendor = ARVIT_GPU_BOCHS_VIRTIO;
		srv->gpu.needs_no_hw_cursor = true;
		wlr_log(WLR_INFO, "Arvit: virtio-gpu detected (%s)", r);
	} else if (strstr(r, "vmwgfx") || strstr(r, "SVGA3D")) {
		srv->gpu.vendor = ARVIT_GPU_VMWARE;
		srv->gpu.needs_no_hw_cursor = true;
		wlr_log(WLR_INFO, "Arvit: VMware GPU detected (%s)", r);
	} else if (strstr(r, "Chromium") || strstr(r, "Soft") ||
		   strstr(r, "llvmpipe") || strstr(r, "SWRast")) {
		srv->gpu.vendor = ARVIT_GPU_VIRTUALBOX;
		srv->gpu.needs_no_hw_cursor = true;
		wlr_log(WLR_INFO, "Arvit: Software/VM renderer detected (%s)", r);
	} else {
		wlr_log(WLR_INFO, "Arvit: Unknown GPU renderer: %s", r);
	}

	const char *nhc = getenv("WLR_NO_HARDWARE_CURSORS");
	if (!nhc && srv->gpu.needs_no_hw_cursor) {
		wlr_log(WLR_INFO, "Arvit: auto-setting WLR_NO_HARDWARE_CURSORS=1 "
			"for %s GPU", srv->gpu.vendor_name);
		setenv("WLR_NO_HARDWARE_CURSORS", "1", 1);
	}
}
