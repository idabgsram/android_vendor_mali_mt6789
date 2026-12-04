// SPDX-License-Identifier: Apache-2.0
/*
 * libc++ symbols the r54p1 libraries (built against Android 16's libc++) import that the
 * Android 12 VNDK v31 libc++ does not export:
 *   std::__1::__libcpp_verbose_abort(const char*, ...)
 *   std::__1::bad_function_call::~bad_function_call(), its vtable
 * Built with -nostdinc++ (RTTI on, so the vtable points at a real typeinfo): the classes are declared here with the libc++ (std::__1) layout.
 * std::exception's destructor and typeinfo come from the VNDK libc++.
 */
#include <android/log.h>
#include <stdarg.h>
#include <stdlib.h>

#define EXPORT __attribute__((visibility("default")))

namespace std {

/* libc++abi: std::exception is in plain std, not std::__1 */
class exception {
public:
	virtual ~exception() noexcept;
	virtual const char *what() const noexcept;
};

inline namespace __1 {

class EXPORT bad_function_call : public exception {
public:
	~bad_function_call() noexcept override;
	const char *what() const noexcept override;
};

bad_function_call::~bad_function_call() noexcept {}

const char *bad_function_call::what() const noexcept
{
	return "std::bad_function_call";
}

[[noreturn]] EXPORT void __libcpp_verbose_abort(const char *fmt, ...)
{
	va_list ap;

	va_start(ap, fmt);
	__android_log_vprint(ANDROID_LOG_FATAL, "libc++", fmt, ap);
	va_end(ap);
	abort();
}

} // namespace __1
} // namespace std
