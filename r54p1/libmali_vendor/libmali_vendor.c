// SPDX-License-Identifier: Apache-2.0
/*
 * libmali_vendor.so - symbols the Mali r54p1 userspace driver (from Samsung SM-A175F
 * firmware) imports that the stock INOI A75 vendor libraries do not export.
 *
 *   libged      ged_fr_swd_mark_frame, ged_fr_swd_frame_destroy
 *   libgpu_aux  GpuAuxBlitAHardwareBuffer
 *
 * libGLES_mali.so gets this library as an extra DT_NEEDED (patchelf --add-needed).
 * Approach and stub behaviour follow libr54shim from the itel RS4 (S666LN) device
 * tree, Apache-2.0: github.com/riza220201/device_itel_S666LN (mali/libr54shim.c).
 *
 * ged_fr_swd_mark_frame is called once per frame; the real one only does work when a
 * debug flag is set, so an empty stub behaves the same. It logs once.
 * The other two log every call: they are not no-ops in the real libraries.
 */
#include <android/log.h>

#define EXPORT __attribute__((visibility("default"), used))
#define TAG "mali_vendor"

EXPORT void ged_fr_swd_mark_frame(void *a, void *b, void *c, void *d)
{
	static volatile char seen;

	(void)a; (void)b; (void)c; (void)d;
	if (!seen) {
		seen = 1;
		__android_log_print(ANDROID_LOG_WARN, TAG,
				    "ged_fr_swd_mark_frame stub (logged once, called per frame)");
	}
}

EXPORT void ged_fr_swd_frame_destroy(void *a, void *b, void *c, void *d)
{
	(void)a; (void)b; (void)c; (void)d;
	__android_log_print(ANDROID_LOG_WARN, TAG,
			    "ged_fr_swd_frame_destroy stub hit (not a no-op in the real libged)");
}

EXPORT int GpuAuxBlitAHardwareBuffer(void *a, void *b, void *c, void *d)
{
	(void)a; (void)b; (void)c; (void)d;
	__android_log_print(ANDROID_LOG_ERROR, TAG,
			    "GpuAuxBlitAHardwareBuffer stub hit: blit not done, returning -1");
	return -1;
}
