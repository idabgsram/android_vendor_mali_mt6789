#!/bin/sh
# Builds libmali_vendor.so (arm64 + arm) into out/lib64 and out/lib.
#
#   NDK=/path/to/android-ndk-r27 VNDK=/path/to/vndk-v31 ./build.sh
#
# NDK   Android NDK r27 (any recent NDK should work).
# VNDK  directory holding lib64/libc++.so and lib/libc++.so from the device's VNDK v31 APEX
#       (system_ext/apex/com.android.vndk.v31.apex -> apex_payload.img). The C++ parts link
#       against it: the stock INOI A75 vendor is Android 12 (SDK 31), and its libraries use
#       that libc++ (namespace std::__1).
set -e
cd "$(dirname "$0")"
: "${NDK:?set NDK to the Android NDK directory}"
: "${VNDK:?set VNDK to the directory with lib64/libc++.so and lib/libc++.so from VNDK v31}"
BIN=$(ls -d "$NDK"/toolchains/llvm/prebuilt/*/bin)
CXXINC=$(ls -d "$NDK"/toolchains/llvm/prebuilt/*/sysroot/usr/include/c++/v1)
for t in aarch64-linux-android31:lib64 armv7a-linux-androideabi31:lib; do
	tgt=${t%%:*} d=out/${t##*:}
	mkdir -p $d
	"$BIN/clang" --target=$tgt -O2 -fPIC -fvisibility=hidden -Wall -Werror -c libmali_vendor.c -o $d/c.o
	for f in cxx aidl streams; do
		# include/ first: its __config_site puts libc++ in std::__1 like the vendor libc++
		"$BIN/clang++" --target=$tgt -O2 -fPIC -fvisibility=hidden -Wall -Werror -std=c++17 \
			-fno-exceptions -nostdinc++ -Iinclude -isystem "$CXXINC" \
			-c libmali_vendor_$f.cpp -o $d/$f.o
	done
	"$BIN/clang" --target=$tgt -shared -nostdlib++ -Wl,-soname,libmali_vendor.so \
		-Wl,--version-script=libmali_vendor.map -Wl,-z,max-page-size=4096 -Wl,--no-undefined \
		-o $d/libmali_vendor.so $d/c.o $d/cxx.o $d/aidl.o $d/streams.o "$VNDK/${t##*:}/libc++.so" -llog
	"$BIN/llvm-strip" --strip-unneeded $d/libmali_vendor.so
	rm -f $d/*.o
done
echo "built: $(ls out/*/libmali_vendor.so | tr '\n' ' ')"
