// SPDX-License-Identifier: Apache-2.0
/*
 * The two symbols libGLES_mali takes from android.hardware.graphics.allocator-V2-ndk.
 * The Android 12 vendor has no AIDL allocator (only HIDL allocator@4.0), so the driver's
 * AServiceManager_checkService(IAllocator::descriptor + "/default") returns null and
 * fromBinder() is handed a null binder; the real fromBinder() returns an empty pointer
 * then, and so does this one. libGLES_mali then uses the HIDL allocator/mapper.
 */
#include <stddef.h>

#define EXPORT __attribute__((visibility("default")))

namespace ndk {
class SpAIBinder;
}

namespace aidl::android::hardware::graphics::allocator {

/* same size and return convention as std::shared_ptr<IAllocator> (non-trivial: returned
 * through a hidden pointer) */
struct AllocatorPtr {
	void *ptr = nullptr;
	void *ctrl = nullptr;
	~AllocatorPtr() {}
};

class EXPORT IAllocator {
public:
	static const char *descriptor;
	static AllocatorPtr fromBinder(const ndk::SpAIBinder &binder);
};

const char *IAllocator::descriptor = "android.hardware.graphics.allocator.IAllocator";

AllocatorPtr IAllocator::fromBinder(const ndk::SpAIBinder &)
{
	return AllocatorPtr();
}

} // namespace aidl::android::hardware::graphics::allocator
