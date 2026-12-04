#!/usr/bin/env python3
"""Check that the donor Mali libraries load on a target vendor, before flashing anything.

For each donor library (after the DT_NEEDED changes patch_needed.py makes) it walks the
dependency closure the way the dynamic linker would see it on the device and reports:
  - DT_NEEDED libraries that do not exist on the target,
  - undefined symbols no library in the closure defines,
  - libc++ (std::__1) symbols that neither the vendor libc++ nor libmali_vendor.so export.
    Other vendor libraries sometimes export stray copies of libc++ symbols; the linker on the
    phone did not resolve to them, so they do not count.

  depcheck.py --abi lib64 --donor DONOR_VENDOR --vendor TARGET_VENDOR --vndk VNDK_DIR \\
              --bionic BIONIC_DIR --shim SHIM_OUT_DIR [--system TARGET_SYSTEM] [--readelf PATH]

  DONOR_VENDOR   extracted donor vendor partition (e.g. SM-A175F), contains lib64/, lib/
  TARGET_VENDOR  extracted vendor partition of the target phone
  VNDK_DIR       VNDK APEX payload of the target's VNDK version (lib64/, lib/)
  BIONIC_DIR     com.android.runtime APEX payload (lib64/bionic/, lib/bionic/)
  SHIM_OUT_DIR   libmali_vendor build output (lib64/libmali_vendor.so, lib/...)
  TARGET_SYSTEM  extracted system (the /system dir) for the other LLNDK libraries

Exit status 1 when anything is missing.
"""
import argparse, glob, os, re, shutil, subprocess, sys

DROP = {'android.hardware.graphics.allocator-V2-ndk.so', 'android.hardware.graphics.common-V6-ndk.so',
        'vendor.mediatek.hardware.graphics-V1-ndk.so'}
ADD = 'libmali_vendor.so'
PATCHED = ('libGLES_mali.so', 'libgpud.so', 'libmtk_mali_user.so')
LLNDK = {'ld-android.so', 'libc.so', 'libm.so', 'libdl.so', 'liblog.so', 'libnativewindow.so', 'libsync.so',
         'libbinder_ndk.so', 'libvndksupport.so', 'libandroid_net.so', 'libmediandk.so', 'libvulkan.so',
         'libEGL.so', 'libGLESv1_CM.so', 'libGLESv2.so', 'libGLESv3.so', 'libcgrouprc.so', 'libft2.so',
         'libselinux.so', 'libRS.so', 'libapexsupport.so', 'libdl_android.so', 'libneuralnetworks.so',
         'libbinder_rpc_unstable.so'}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--abi', choices=('lib64', 'lib'), default='lib64')
    for k in ('donor', 'vendor', 'vndk', 'bionic', 'shim'):
        ap.add_argument(f'--{k}', required=True)
    ap.add_argument('--system')
    ap.add_argument('--readelf', default=shutil.which('llvm-readelf') or 'readelf')
    a = ap.parse_args()
    A = a.abi
    new = {
        'libGLES_mali.so': f'{a.donor}/{A}/egl/mt6789/libGLES_mali.so',
        'libgpud.so': f'{a.donor}/{A}/libgpud.so',
        'libmtk_mali_user.so': f'{a.donor}/{A}/mt6789/libmtk_mali_user.so',
        ADD: f'{a.shim}/{A}/{ADD}',
    }
    cache = {}

    def info(path):
        if path not in cache:
            out = subprocess.run([a.readelf, '-d', '--dyn-syms', '-W', path],
                                 capture_output=True, text=True, check=True).stdout
            needed, defs, undefs = [], set(), set()
            for ln in out.splitlines():
                if '(NEEDED)' in ln:
                    needed.append(ln.split('[')[1].rstrip(']'))
                p = ln.split()
                if len(p) >= 8 and p[0].endswith(':') and p[0][:-1].isdigit():
                    sym = p[7].split('@')[0]
                    if p[6] == 'UND':
                        if p[4] != 'WEAK':
                            undefs.add(sym)
                    elif p[4] in ('GLOBAL', 'WEAK', 'UNIQUE'):
                        defs.add(sym)
            cache[path] = (needed, defs, undefs)
        return cache[path]

    def link(p, d):
        t = os.readlink(p)
        q = os.path.normpath(os.path.join(d, t)) if not t.startswith('/') else \
            os.path.join(a.vendor, t[len('/vendor/'):]) if t.startswith('/vendor/') else None
        return q if q and os.path.exists(q) else None

    def find(name):
        if name in new:
            return new[name]
        for d in (f'{a.vendor}/{A}', f'{a.vendor}/{A}/mt6789', f'{a.vendor}/{A}/hw', f'{a.vndk}/{A}'):
            p = f'{d}/{name}'
            if os.path.lexists(p):
                return link(p, d) if os.path.islink(p) else p
        if name in LLNDK:
            p = f'{a.bionic}/{A}/bionic/{name}'
            if os.path.exists(p):
                return p
            if a.system:
                p = f'{a.system}/{A}/{name}'
                if os.path.exists(p) and not os.path.islink(p):
                    return p
                for p in glob.glob(f'{a.system}/apex/**/{A}/{name}', recursive=True):
                    return p
            if name == 'ld-android.so':
                return 'builtin'
        return None

    bad = 0
    cxx = info(find('libc++.so'))[1] | info(new[ADD])[1]
    for name in PATCHED:
        root = new[name]
        seen, queue, missing, defs = {root}, [root], [], set()
        while queue:
            p = queue.pop(0)
            if p == 'builtin':
                continue
            n, d, _ = info(p)
            defs |= d
            if p in (new[x] for x in PATCHED):
                n = [x for x in n if x not in DROP] + [ADD]
            for x in n:
                q = find(x)
                if q is None:
                    missing.append(x)
                elif q not in seen:
                    seen.add(q)
                    queue.append(q)
        und = sorted(info(root)[2] - defs)
        std = sorted(x for x in info(root)[2] - cxx if re.match(r'_Z(N|NK|TV|TT|TI|TS)St3__1', x))
        bad += bool(missing or und or std)
        print(f'== {A}/{name}: {len(seen)} libraries in the closure')
        print('  missing NEEDED:', sorted(set(missing)) or 'none')
        print(f'  unresolved symbols ({len(und)}):', ' '.join(und[:40]) or 'none')
        print(f'  libc++ symbols not in libc++/libmali_vendor ({len(std)}):', ' '.join(std[:40]) or 'none')
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
