#!/bin/sh
# Builds the TWRP zips for the r54p1 driver:
#   OUT_DIR/mali-r54p1-mt6789-install-DATE.zip     installs on the slot recovery runs on
#   OUT_DIR/mali-r54p1-mt6789-uninstall-DATE.zip   puts the original driver back
#
#   ./mkzip.sh SAMSUNG_DIR SHIM_DIR OUT_DIR
# SAMSUNG_DIR  output of extract.sh (lib64/, lib/)
# SHIM_DIR     libmali_vendor build output (libmali_vendor/out)
# The zips contain the Samsung files: share them privately, do not commit them.
set -eu
HERE=$(cd "$(dirname "$0")" && pwd)
SAM=$1 SHIM=$2
mkdir -p "$3"; OUT=$(cd "$3" && pwd)
DATE=$(date +%Y%m%d)
W=$(mktemp -d "${TMPDIR:-/tmp}/mali-zip.XXXXXX")
trap 'rm -rf "$W"' EXIT
mkdir -p "$OUT"

conf() {
	cat <<EOC
MODE=$1
VERSION=r54p1
KBASE=r54p1-12eac0
GROW_MB=128
DEVICE_PROP=
DEVICE_RE=
EOC
}

for a in lib64 lib; do
	mkdir -p "$W/in/mali/$a/egl/mt6789"
	cp "$SAM/$a/egl/mt6789/libGLES_mali.so" "$W/in/mali/$a/egl/mt6789/"
	cp "$SAM/$a/libgpud.so" "$W/in/mali/$a/"
	cp "$SAM/$a/mt6789/libmtk_mali_user.so" "$W/in/mali/$a/"
	cp "$SHIM/$a/libmali_vendor.so" "$W/in/mali/$a/"
done
# files must match donor.txt (after patching)
grep -v '^#' "$HERE/donor.txt" | while read -r path sha patched drop; do
	[ -n "$path" ] || continue
	f=$W/in/mali/$(echo "$path" | sed 's#/mt6789/libmtk#/libmtk#')
	[ "$(sha256sum < "$f" | cut -d' ' -f1)" = "$patched" ] || { echo "$path does not match donor.txt"; exit 1; }
done
(cd "$W/in" && find mali -type f | sort | xargs sha256sum > SHA256SUMS)

for mode in install uninstall; do
	d=$W/$mode
	mkdir -p "$d/META-INF/com/google/android"
	cp "$HERE/../common/zip/update-binary" "$d/META-INF/com/google/android/update-binary"
	echo '#dummy (update-binary is a shell script)' > "$d/META-INF/com/google/android/updater-script"
	conf $mode > "$d/mali.conf"
	if [ $mode = install ]; then
		cp -r "$W/in/mali" "$W/in/SHA256SUMS" "$d/"
	else
		: > "$d/SHA256SUMS"
	fi
	z=$OUT/mali-r54p1-mt6789-$mode-$DATE.zip
	rm -f "$z"
	(cd "$d" && zip -q -r -9 "$z" META-INF mali.conf SHA256SUMS $( [ $mode = install ] && echo mali ))
	echo "$z: $(stat -c %s "$z") bytes"
done
