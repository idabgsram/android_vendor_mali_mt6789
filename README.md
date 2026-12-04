# android_vendor_mali_mt6789

A newer Mali GPU driver for phones with the **MediaTek MT6789 (Helio G99)** chip and a
**Mali-G57 MC2** GPU whose vendor partition is **Android 12 (SDK 31)**.

It was made for the **INOI A75**, but the idea works for other MT6789 phones too.

| | Stock driver | With this repo |
|---|---|---|
| OpenGL ES | 3.2, Mali **r32p1** | 3.2, Mali **r54p1-12eac0** |
| Vulkan | 1.1 | **1.3.303** (147 device extensions) |

> **Status:** boots and runs on the INOI A75 (slot B test, 6.18 kernel); install, uninstall and
> reinstall with the zips tested. Games, camera, video and long-term use are still being
> tested. Use at your own risk.

---

## Read this first

A Mali GPU driver has **two halves** that must match:

1. **Kernel half** (`mali_kbase`, a kernel module). It talks to the GPU hardware.
2. **Userspace half** (`libGLES_mali.so` and friends in `/vendor`). Apps use it through
   OpenGL ES and Vulkan.

This repo only replaces the **userspace half**. You need a kernel whose `mali_kbase` is
**r54p1 (UK 11.46)**. Check yours on the phone (needs root; on a `user` build without root the
file is not readable, but the installer zip below checks it for you and stops if it does not
match):

```sh
adb shell su -c 'cat /sys/module/mali_kbase*/version'
# r54p1-12eac0 (UK version 11.46)
```

If it shows another version, **stop here**. The stock MT6789 kernels (4.19/5.10) ship r32p1 or
r38p1, and this driver will not work with them: the phone will hang at the boot logo.
The INOI A75 kernels at
[idabgsram/android_kernel_inoi_a75](https://github.com/idabgsram/android_kernel_inoi_a75)
(Linux 6.12, 6.18 and 7.3) ship r54p1.

Other requirements:

- An unlocked bootloader and a way to change `/vendor` (custom recovery such as TWRP).
- dm-verity off for the vendor partition (a `vbmeta` flashed with
  `--disable-verity --disable-verification`). Changing `/vendor` with verity on makes
  the phone fail to boot.
- About 90 MB of free space in `/vendor` (the stock INOI A75 vendor has 2 MB free). The
  installer zip makes the partition bigger by itself when there is free space in `super`.

---

## Where the driver comes from

ARM does not publish the userspace half. It only ships inside phone firmware. The r54p1
driver here comes from the **Samsung Galaxy A17 (SM-A175F)**, which uses the same MT6789
chip, firmware `A175FXXS7CZI4`.

**The Samsung files are not in this repo.** You download the firmware yourself and
`r54p1/extract.sh` takes the three files out of it (see below).

The approach (a small helper library for the missing symbols) was first worked out by the
[itel RS4 device tree](https://github.com/riza220201/device_itel_S666LN)
(`mali/libr54shim.c`). Thank you!

---

## Why it does not "just work" on an Android 12 vendor

The Samsung driver was built for Android 16. On an Android 12 vendor three kinds of things
are missing:

| Missing | What we do |
|---|---|
| 3 MediaTek functions: `ged_fr_swd_mark_frame`, `ged_fr_swd_frame_destroy` (libged), `GpuAuxBlitAHardwareBuffer` (libgpu_aux) | small stand-ins ("stubs") in `libmali_vendor.so` |
| Newer C++ library pieces: `__libcpp_verbose_abort`, `bad_function_call`, `basic_filebuf`, string/file stream vtables | compiled into `libmali_vendor.so` from the NDK's libc++ headers |
| Android 16 AIDL libraries (`allocator-V2`, `graphics.common-V6`, `vendor.mediatek.hardware.graphics-V1`) | not needed: the driver only takes two symbols from them, and the Android 12 vendor uses the older HIDL allocator anyway; `libmali_vendor.so` provides those two |

`common/patch_needed.py` then edits the three Samsung libraries so they load
`libmali_vendor.so` instead of the AIDL libraries. It only renames entries in place; the
files keep their size and layout.

---

## What is in this repo

```
android_vendor_mali_mt6789/
├── common/
│   ├── patch_needed.py      edits DT_NEEDED entries of a library in place
│   ├── depcheck.py          checks, on your PC, that every symbol will be found on the phone
│   └── zip/update-binary    the TWRP installer (shell script)
└── r54p1/
    ├── donor.txt            the Samsung files: where they are, sha256 before and after patching
    ├── extract.sh           firmware -> the three patched Samsung libraries
    ├── mkzip.sh             builds the install and uninstall zips
    └── libmali_vendor/      source of the helper library, build.sh
```

The files that end up on the phone (both `lib64/` and `lib/`, i.e. 64- and 32-bit):

| File in /vendor | From |
|---|---|
| `lib*/egl/mt6789/libGLES_mali.so` | Samsung, patched |
| `lib*/libgpud.so` | Samsung, patched |
| `lib*/libmtk_mali_user.so` | Samsung |
| `lib*/libmali_vendor.so` | this repo |

All four need the SELinux label `u:object_r:same_process_hal_file:s0`, owner `root:root`,
mode `0644`. (Apps load these libraries into their own process; with the plain
`vendor_file` label they are not allowed to.)

---

## Step by step

### 1. Get the tools

On a Linux PC:

- Python 3
- Android NDK r27 (other recent NDKs should work):
  <https://developer.android.com/ndk/downloads>
- `lz4`, `simg2img`, `erofs-utils` (`fsck.erofs`), `unzip`
  (on Debian/Ubuntu: `sudo apt install lz4 android-sdk-libsparse-utils erofs-utils unzip`)
- `lpunpack` (from AOSP otatools, or any compatible `lpunpack` tool)
- `llvm-readelf` (in the NDK: `toolchains/llvm/prebuilt/linux-x86_64/bin/`)

### 2. Download the Samsung firmware

Download **SM-A175F, region XID, version A175FXXS7CZI4** (for example from samfw.com or with
a Samsung firmware downloader). It is a zip of about 7.8 GB.

### 3. Take the driver out of the firmware

```sh
./r54p1/extract.sh SAMFW.COM_SM-A175F_XID_A175FXXS7CZI4_fac.zip out/samsung
```

This needs about 25 GB of free space while it runs. Every file is checked against
`r54p1/donor.txt`; if your firmware is a different version the script stops and tells you.

### 4. Get the VNDK libc++ of your phone

`libmali_vendor.so` must use the same C++ library as your vendor. It is inside the VNDK
APEX on your phone's `system_ext` partition. With the phone connected over adb:

```sh
adb pull /system_ext/apex/com.android.vndk.v31.apex
unzip com.android.vndk.v31.apex apex_payload.img
mkdir vndk
debugfs -R 'rdump /lib64 vndk' apex_payload.img
debugfs -R 'rdump /lib vndk' apex_payload.img
ls vndk/lib64/libc++.so vndk/lib/libc++.so     # both must exist
```

### 5. Build libmali_vendor.so

```sh
NDK=$HOME/android-ndk-r27 VNDK=$PWD/vndk ./r54p1/libmali_vendor/build.sh
```

Result: `r54p1/libmali_vendor/out/lib64/libmali_vendor.so` and `out/lib/libmali_vendor.so`.

### 6. Check before you flash (recommended)

`depcheck.py` follows every library the driver loads, using files from your own phone, and
reports anything that would be missing. Extract your phone's `vendor` and `system`
partitions and the `com.android.runtime` APEX first, then:

```sh
python3 common/depcheck.py --abi lib64 \
    --donor  <extracted SM-A175F vendor> \
    --vendor <your extracted vendor> \
    --vndk   vndk \
    --bionic <com.android.runtime APEX payload> \
    --shim   r54p1/libmali_vendor/out \
    --system <your extracted system>/system
```

Run it again with `--abi lib`. Every line must say `none`. For the INOI A75 stock vendor it
does.

### 7. Build the zips and install

```sh
./r54p1/mkzip.sh out/samsung r54p1/libmali_vendor/out out/zips
# out/zips/mali-r54p1-mt6789-install-DATE.zip
# out/zips/mali-r54p1-mt6789-uninstall-DATE.zip
```

The zips contain the Samsung files: do not commit them or post them publicly.

Then, in TWRP:

1. Boot TWRP **on the slot you want to change** (the zip always works on the slot recovery
   runs on, `_a` or `_b`). In **Mount**, untick Vendor.
2. Flash `mali-r54p1-mt6789-install-DATE.zip` (Install, or `adb sideload`).
3. Reboot.

What the zip does, in this order (nothing is written until all checks passed):

- checks the phone (MT6789), the vendor (Android 12, VNDK 31), the kernel's `mali_kbase`
  version, that dm-verity is off for this slot, and the sha256 of its own files;
- if `/vendor` is too full, makes the partition 128 MB bigger. With one extent and free space
  after it, it changes the size in the dynamic partition (LP) metadata itself and writes
  through a loop device; otherwise it uses `lptools resize`. Then `resize2fs`;
- copies the original `libGLES_mali.so` and `libgpud.so` to `/vendor/etc/mali_backup/`;
- installs the four files with owner, mode and SELinux label, reads them back;
- deletes the GPU shader caches in `/data` (old caches crash apps with the new driver).

### 8. Check that it works

```sh
adb shell dumpsys SurfaceFlinger | grep GLES
# GLES: ARM, Mali-G57 MC2, OpenGL ES 3.2 v1.r54p1-12eac0...
adb shell cmd gpu vkjson | grep -o '"apiVersion": [0-9]*'
# 4206895 = Vulkan 1.3.303
adb logcat -d | grep mali_vendor
# one line: "ged_fr_swd_mark_frame stub (logged once...)" is normal
```

---

## Troubleshooting

**Stuck at the boot logo.** Look at the log (adb usually works this early):

```sh
adb logcat -d | grep -E 'cannot locate symbol|load_driver|CANNOT LINK'
```

- `cannot locate symbol ... referenced by libgpud.so / libGLES_mali.so`: a symbol is still
  missing. Run `depcheck.py` on your phone's files; if it says `none` but the phone
  disagrees, please open an issue with the log line.
- No such lines, but `surfaceflinger` keeps restarting: check that your kernel's
  `mali_kbase` really is r54p1 (see "Read this first").

**Apps crash after the update** (`SIGSEGV` in `libGLES_mali.so` or `RenderThread`): delete the
shader caches and reboot:

```sh
rm -f /data/user_de/*/*/cache/com.android.*.shaders_cache /data/user/*/*/cache/com.android.*.shaders_cache
```

**Going back:** flash `mali-r54p1-mt6789-uninstall-DATE.zip` in TWRP (same slot). It puts the
originals from `/vendor/etc/mali_backup/` back, removes the added files and clears the shader
caches. The partition stays at its bigger size; that is harmless.

---

## Adding another driver version

Make a new folder next to `r54p1/` (for example `r56p0/`) with its own `donor.txt`,
`extract.sh` and `libmali_vendor/`. `common/` is shared. The kernel's `mali_kbase` must match
the new userspace version.

## License

The code in this repo is under the Apache License 2.0 (see `LICENSE`).
`r54p1/libmali_vendor/include/__config_site` comes from the LLVM project (Apache 2.0 with
LLVM exception) with one line changed.
The Samsung/ARM driver files are **not** part of this repo and are not covered by this
license; they stay the property of their owners.
