#!/bin/sh
# Takes the Mali r54p1 userspace driver out of Samsung SM-A175F firmware and patches its
# DT_NEEDED entries for an Android 12 (SDK 31) MT6789 vendor. Every file is checked against
# donor.txt before and after patching.
#
#   ./extract.sh SOURCE OUT_DIR
#
# SOURCE  the firmware zip (SAMFW/SamFW style: contains AP_*.tar.md5), an AP_*.tar.md5,
#         a super.img (raw or sparse), a vendor.img (EROFS), or an extracted vendor directory
# OUT_DIR gets lib64/ and lib/ with egl/mt6789/libGLES_mali.so, libgpud.so and
#         mt6789/libmtk_mali_user.so, ready to install
#
# Needs: unzip, tar, lz4, simg2img, lpunpack (AOSP otatools or a compatible tool),
#        fsck.erofs (erofs-utils), python3, sha256sum. Free space: about 25 GB for a zip.
set -eu
HERE=$(cd "$(dirname "$0")" && pwd)
SRC=$1 OUT=$2
WORK=$(mktemp -d "${TMPDIR:-/tmp}/mali-extract.XXXXXX")
trap 'rm -rf "$WORK"' EXIT
say() { echo "extract: $*"; }

case "$SRC" in
*.zip)
	say "AP tar from $SRC"
	ap=$(unzip -Z1 "$SRC" | grep '^AP_.*\.tar\.md5$' | head -1)
	[ -n "$ap" ] || { echo "no AP_*.tar.md5 in $SRC"; exit 1; }
	unzip -p "$SRC" "$ap" | tar -xO super.img.lz4 | lz4 -dc > "$WORK/super.img"
	SRC=$WORK/super.img ;;
*.tar.md5|*.tar)
	tar -xOf "$SRC" super.img.lz4 | lz4 -dc > "$WORK/super.img"
	SRC=$WORK/super.img ;;
esac
case "$SRC" in
*super*.img)
	if file "$SRC" | grep -q 'sparse'; then
		say "unsparse super"; simg2img "$SRC" "$WORK/super.raw"; rm -f "$WORK/super.img"; SRC=$WORK/super.raw
	fi
	say "vendor from super"
	mkdir -p "$WORK/parts"
	lpunpack -p vendor "$SRC" "$WORK/parts"
	SRC=$WORK/parts/vendor.img ;;
esac
if [ -f "$SRC" ]; then
	say "extract EROFS vendor"
	mkdir -p "$WORK/vendor"
	fsck.erofs --extract="$WORK/vendor" "$SRC" >/dev/null
	SRC=$WORK/vendor
fi

grep -v '^#' "$HERE/donor.txt" | while read -r path sha patched drop; do
	[ -n "$path" ] || continue
	f=$SRC/$path
	[ -f "$f" ] || { echo "missing $path in the donor vendor"; exit 1; }
	[ "$(sha256sum < "$f" | cut -d' ' -f1)" = "$sha" ] || { echo "$path: sha256 differs from donor.txt (other firmware?)"; exit 1; }
	mkdir -p "$OUT/$(dirname "$path")"
	if [ "$drop" = - ]; then
		cp "$f" "$OUT/$path"
	else
		python3 "$HERE/../common/patch_needed.py" "$f" "$OUT/$path" "$drop" >/dev/null
	fi
	[ "$(sha256sum < "$OUT/$path" | cut -d' ' -f1)" = "$patched" ] || { echo "$path: patched sha256 differs"; exit 1; }
	say "ok $path"
done
say "done: $OUT"
