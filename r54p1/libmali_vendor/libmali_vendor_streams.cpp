// SPDX-License-Identifier: Apache-2.0
/*
 * libc++ stream templates that libgpud and libGLES_mali (built against Android 16's libc++)
 * import and the Android 12 VNDK v31 libc++ keeps hidden:
 *   std::basic_filebuf<char>       ctor, dtor, open()
 *   std::basic_stringbuf<char>     vtable, str() const
 *   std::basic_{i,o,}stringstream<char>, std::basic_ifstream<char>   vtable, VTT
 * Compiled from the NDK's libc++ headers with the ABI namespace switched to std::__1
 * (include/__config_site), so the object layout and the mangled names match the vendor
 * libc++. Only the listed symbols are exported (libmali_vendor.map); what they call comes
 * from the VNDK libc++.
 */
#include <fstream>
#include <sstream>

template class std::basic_filebuf<char>;
template class std::basic_stringbuf<char>;
template class std::basic_istringstream<char>;
template class std::basic_ostringstream<char>;
template class std::basic_stringstream<char>;
template class std::basic_ifstream<char>;
