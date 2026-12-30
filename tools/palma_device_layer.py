#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""
Add the Palma device layer (plan P4) to a copy of a recipe output (tools/palma_recipe.py), host only. Each file is
written inside the image by exact path (debugfs) with the mode, owner and SELinux label of the named file already in
the image that plays the same role, then read back byte for byte with its label.

Layer so far (device/palma/):
  palma-sfclient.sh + .rc   client composition from SurfaceFlinger's start (the kernel e-paper hook needs one
                            full-screen buffer per frame; 2026-11-19 DSU panic)
  epdbridge.device          "palma1": the shared display daemon's device profile (it starts at boot from the recipe's
                            epdbridge.rc). ebcmin (P4.5) and palettewatch retired 2026-11-20, sources kept.
Edits of files already in the image (EDITS: each old text must occur exactly once; mode, owner, label kept):
  product build.prop        portrait (the panel is landscape 1648x824; stock rotates with ro.sf.hwrotation=270, which
                            Android 17 ignores) and density 320 (REQUIREMENTS)
  system build.prop         ginkgo's SM6125 phone tuning (radio, IMS, DPM, CNE, RIL) out; identity Boox Palma
  booxboot.sh               the About model and the OEM fingerprint say Palma, not Go 7

  python3 -I tools/palma_device_layer.py IN.img OUT.img
  BOOKEDOS_PALMA=palma2 python3 -I tools/palma_device_layer.py IN.img OUT.img     the Palma 2: a file in device/palma2/ goes in
                            instead of the one of the same name in device/palma/, and the image names itself a Palma 2
"""
import re
import hashlib, os, shutil, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEBUGFS = "/opt/homebrew/opt/e2fsprogs/sbin/debugfs"
E2FSCK = "/opt/homebrew/opt/e2fsprogs/sbin/e2fsck"
DEVICE = os.environ.get("BOOKEDOS_PALMA", "palma1")
if DEVICE not in ("palma1", "palma2"):
    sys.exit("BOOKEDOS_PALMA is palma1 or palma2, not " + DEVICE)
MODEL = "Palma2" if DEVICE == "palma2" else "Palma"
NAME = "Boox Palma 2" if DEVICE == "palma2" else "Boox Palma"
LAYER = [  # (source in device/palma, path in the image, file whose mode/owner/label it takes)
    ("palma-sfclient.sh", "/system/bin/palma-sfclient.sh", "/system/bin/booxboot.sh"),
    ("palma-sfclient.rc", "/system/etc/init/palma-sfclient.rc", "/system/etc/init/booxboot.rc"),
    ("palma-power.rc", "/system/etc/init/palma-power.rc", "/system/etc/init/booxboot.rc"),   # qcc-trd stopped (speed and battery step 4)
    ("fts_ts.idc", "/system/usr/idc/fts_ts.idc", "/system/usr/idc/AVRCP.idc"),   # touch axes rotated with the display
    ("epdbridge.device", "/system/etc/epdbridge.device", "/system/etc/hosts"),   # epdbridge's device profile: palma1
    ("palma-hardware.xml", "/system/etc/sysconfig/palma-hardware.xml", "/system/etc/sysconfig/bookedclock.xml"),   # no fingerprint reader
    # 2026-12-27: location and Bluetooth off on a fresh device (device/palma/overlay-defaults)
    ("../../downloads/palma-overlays/BooxOsDefaultsOverlay.apk", "/system/system_ext/overlay/BooxOsDefaultsOverlay.apk", "/system/system_ext/overlay/BooxOsRotationOverlay.apk", "bcfd4526469f51cc"),
    # 2026-11-20: ebcmin and palettewatch retired from the image: the shared epdbridge with the Palma profile refreshes
    # the panel and keeps the palette (their sources stay in device/palma; image palma-trial4-layer4 is the fallback)
]
# Apps added in a folder of their own (2026-11-29, the camera plan M4): (local file, folder, file in it, folder whose mode,
# owner and label the new folder takes, file whose mode/owner/label the APK takes, sha256 prefix)
APPS = [
    ("downloads/palma-inputs/BookedCamera.apk.f48752e05bb3", "/system/product/app/BookedCamera", "BookedCamera.apk",
     "/system/product/app/BookedCalculator", "/system/product/app/BookedCalculator/BookedCalculator.apk", "f48752e05bb3"),
]
# Files that REPLACE the recipe's (2026-11-20): the Palma's own builds of the three overlays that carry device pictures
# (tools/palma_overlays.sh: the Go 7's sources plus a Palma picture layer); each keeps the original's mode, owner and label,
# and must match its pin (a stale build is refused).
REPLACE = [  # (local file, path in the image, sha256 prefix)
    ("downloads/palma-overlays/BooxOsSettingsOverlay.apk", "/system/system_ext/overlay/BooxOsSettingsOverlay.apk", "2a0c48e0b44ce59b"),   # 2026-11-23: setup's Wi-Fi footer white (was 2bdbdd27f8e18f6a)
    ("downloads/palma-overlays/BooxOsLineageSetupWizardOverlay.apk", "/system/system_ext/overlay/BooxOsLineageSetupWizardOverlay.apk", "f0c085086a0ff503"),   # 2026-12-27: no location page
    ("downloads/palma-overlays/BooxOsLineageSystemUiOverlay.apk", "/system/system_ext/overlay/BooxOsLineageSystemUiOverlay.apk", "91f4405948de49dc"),
    ("downloads/palma-overlays/BooxOsRotationOverlay.apk", "/system/system_ext/overlay/BooxOsRotationOverlay.apk", "842dc2016802b2b6"),   # 2026-12-27: Android's idle mode on
    # setup's welcome page at the Palma's size (2026-11-21: the rolling wordmark; device/palma/welcome, built by
    # tools/palma_welcome.sh). Since 2026-11-22 the recipe carries the Go 7's (same package, static in its overlay config).
    ("downloads/palma-overlays/BooxOsLineageSetupWizardWelcome.apk", "/system/system_ext/overlay/BooxOsLineageSetupWizardWelcome.apk", "31401084ca21db99"),
]
if DEVICE == "palma2":   # its own rotation overlay names the fingerprint reader (BOOKEDOS_PALMA=palma2 sh tools/palma_overlays.sh rotation)
    PALMA2_ROTATION = ""   # the sha256 prefix of the overlay that was tested; empty: refused
    REPLACE = [("downloads/palma2-overlays/BooxOsRotationOverlay.apk", d, PALMA2_ROTATION or "not pinned yet") if d.endswith("/BooxOsRotationOverlay.apk") else (f, d, h)
               for f, d, h in REPLACE]
# First-boot ART (speed and battery plan step 3, 2026-11-24). odrefresh on the Palma said why it threw away the system's
# precompiled boot image and system-server code and recompiled all of it on every fresh install (44 s): "Userfaultfd GC
# check failed (build_enable_uffd_gc: true, kernel_supports_uffd: false)": the image is built for the userfaultfd collector,
# the Palma's 4.19 kernel has no userfaultfd, so nothing on /system can be used. The fix: the build flag says false (the
# runtime already runs the other collector on this kernel), and the system carries the code the Palma itself compiled
# (downloads/palma-art/<tag>, pulled from a test system's /data/misc/apexdata/com.android.art/dalvik-cache), which is valid
# only for the exact jars and APEXes it was compiled against: compiled-against.sha256 is checked file by file first.
ART_DIR = "downloads/palma-art/guest24"
UFFD = ("ro.dalvik.vm.enable_uffd_gc=true\n", "ro.dalvik.vm.enable_uffd_gc=false\n")
PORTRAIT = ("\n# Palma device layer (tools/palma_device_layer.py): the panel is landscape 1648x824; portrait UI as on stock\n"
            "ro.surface_flinger.primary_display_orientation=ORIENTATION_270\n"
            "ro.sf.lcd_density=320\n")
SM6125 = re.compile(r"####################################\n# from device/xiaomi/sm6125-common/system\.prop\n"
                    r"####################################\n.*?(?=####################################\n# from variable )", re.S)
IDENTITY = [("ro.product.system.brand=Xiaomi\n", "ro.product.system.brand=BOOX\n"),
            ("ro.product.system.device=ginkgo\n", f"ro.product.system.device={MODEL}\n"),
            ("ro.product.system.manufacturer=Xiaomi\n", "ro.product.system.manufacturer=Onyx\n"),
            ("ro.product.system.model=Redmi Note 8\n", f"ro.product.system.model={NAME}\n"),
            ("ro.product.system.name=lineage_ginkgo\n", "ro.product.system.name=bookedos_%s\n" % MODEL.lower())]


def edit_system_prop(t):
    m = SM6125.findall(t)
    if len(m) != 1:
        sys.exit("system build.prop: the sm6125-common block is not there exactly once")
    t = t.replace(m[0], "# (Palma device layer: ginkgo's sm6125-common phone tuning removed; the Palma vendor sets its own)\n")
    for old, new in IDENTITY:
        if t.count(old) != 1:
            sys.exit("system build.prop: %r not there exactly once" % old)
        t = t.replace(old, new)
    # 2026-12-27: the trace recorders wait for nobody (set it to 1 to record a trace)
    return edit_once("persist.traced.enable=1\n", "persist.traced.enable=0\n")(t)


def edit_once(old, new):
    def f(t):
        if t.count(old) != 1:
            sys.exit("%r occurs %d times" % (old, t.count(old)))
        return t.replace(old, new)
    return f


# Go 7-only storage writers, out of the image the Palma installs (the same set make-dsu-guest.py takes out of a test
# guest): the updater (its boot guard rewrites the super LP table with dd for the GO 7 layout; SystemSwap writes Go 7
# slots), the early guard and engine, bootdump (up to 0.9 GB into /metadata per boot) and the charger hooks (Go 7
# pictures, /metadata/bootdump). A Palma updater is a later, separate piece of work.
REMOVE = ["/system/etc/init/bookedos-updater.rc", "/system/etc/init/bootdump.rc",
          "/system/bin/bookedos-bootguard.sh", "/system/bin/bookedos-earlyguard", "/system/bin/bookedos-engine.sh",
          "/system/bin/booxcharger.sh", "/system/bin/bootdump.sh",
          "/system/etc/bookedos/channel.json",    # 2026-12-26: it named another model's update feed; the Palma has no updater yet
          # 2026-12-26: another panel's e-ink table, its maker's property. The Palma never uses it: its display controller holds
          # its own table, and a full boot log has none of the lines the kernel prints when it asks for this file.
          "/waveform/eink_waveform.wbf"]
REMOVE_DIRS = ["/system/priv-app/BookedUpdater",
               "/system/product/app/ApertureLensLauncher"]   # 2026-12-27: a stub under Google Camera's name that opens Aperture, which is off
# Kept off at every boot (booxtheme.sh's list). The shared list names Google's packages, which this base does not have, so
# all of these were on (found by review 2026-12-27). cellbroadcastservice stays: it runs as the network stack's own user.
KEEP_OFF = ["org.codeaurora.snapcam", "org.lineageos.aperture",
            "com.android.cellbroadcastreceiver", "com.android.cellbroadcastreceiver.module",   # alerts from a mobile network: no modem
            "com.android.devicelockcontroller",                                                # locks financed phones
            "com.android.adservices.api", "com.android.ondevicepersonalization.services", "com.android.federatedcompute.services",   # ads
            "com.android.healthconnect.controller", "com.android.health.connect.backuprestore",
            "com.stevesoltys.seedvault", "org.calyxos.backup.contacts",                        # Android's backup service is not on this device
            "com.android.devicediagnostics", "com.android.apps.tag"]
INITRC_GO7 = ["/metadata/bookedos/", "bookedos-earlycheck", "bookedos-earlywatch", "# BookedOS: the boot guard first",
              "# binary: nothing that loads through", "# Breadcrumbs written by init itself"]
# writers that may remain: AOSP's own (as make-dsu-guest.py)
ALLOWED = {"init/lpdumpd.rc", "init/prefetch.rc", "init/aconfigd.rc", "init/gsid.rc", "init/hw/init.rc",
           "bin/backuptool_ab.sh"}


def free_blocks(img):
    """[(first, count)] of the image's free 4096-byte blocks."""
    t = subprocess.run([E2FSCK.replace("e2fsck", "dumpe2fs"), img], capture_output=True, text=True, check=True).stdout
    if not re.search(r"^Block size: +4096$", t, re.M):
        sys.exit("another block size")
    out = []
    for line in re.findall(r"^  Free blocks: (.+)$", t, re.M):
        for r in line.split(", "):
            a, _, z = r.partition("-")
            out.append((int(a), int(z or a) - int(a) + 1))
    if sum(n for _, n in out) != int(re.search(r"^Free blocks: +(\d+)$", t, re.M)[1]):
        sys.exit("the free blocks do not add up")
    return out


def wipe_free(img, write=True):
    """Zero what removed and replaced files left behind: debugfs frees their blocks and keeps the bytes. Returns how many."""
    n = 0
    with open(img, "r+b" if write else "rb") as f:
        for first, count in free_blocks(img):
            for b in range(first, first + count):
                f.seek(b * 4096)
                if any(f.read(4096)):
                    n += 1
                    if write:
                        f.seek(b * 4096); f.write(bytes(4096))
    return n


def drop_lines(needles, expect):
    def f(t):
        lines = t.split("\n")
        keep = [l for l in lines if not any(n in l for n in needles)]
        if len(lines) - len(keep) != expect:
            sys.exit("expected to drop %d lines, would drop %d" % (expect, len(lines) - len(keep)))
        return "\n".join(keep)
    return f


EDITS = [
    ("/system/etc/init/hw/init.rc", drop_lines(INITRC_GO7, 9)),
    ("/system/etc/init/booxboot.rc", drop_lines(["booxcharger.sh", "property:ro.bootmode=charger", "on charger"], 5)),
    # 2026-11-20: epdbridge starts at boot again (its Palma profile exists; /system/etc/epdbridge.device says palma1)
    # the Palma is a reading device, not a phone: "tablet" lets the Go 7's device-wording overlays apply (the walk found
    # "phone" in the PIN skip dialog, tethering, Watch Unlock, parental controls) (2026-11-20)
    ("/system/product/etc/build.prop", lambda t: edit_once(*UFFD)(edit_once("ro.build.characteristics=default\n", "ro.build.characteristics=tablet\n")(t)) + PORTRAIT),
    ("/system/build.prop", edit_system_prop),
    # 2026-11-29 (camera plan M4): the vendor's Snapdragon Camera cannot open a session on Android 17 (black preview):
    # kept off at every boot by booxtheme.sh's list, so the drawer shows the working cameras only. 2026-12-02 (asked for:
    # no Aperture): LineageOS's Aperture is kept in the image as a fallback but off too, so the drawer has one Camera.
    ("/system/etc/booxos/disabled.txt", lambda t: t + ("" if t.endswith("\n") else "\n") + "".join(f"package {p}\n" for p in KEEP_OFF)),
    # 2026-12-26: the image says what it is (the shared recipe writes its own model); a Palma updater reads this later
    ("/system/etc/bookedos/version.json", lambda t: edit_once('"device": "Go7"', f'"device": "{MODEL}"')(edit_once('"device_id": "go7"', f'"device_id": "{DEVICE}"')(
        edit_once('"channel_family": "go7-lineage"', f'"channel_family": "{DEVICE}-lineage"')(t)))),
    # 2026-12-26: the Palma's own display defaults: our scrolling with the 1-bit dither flag and the Regal finish are another
    # panel's. 2026-12-27: every app starts in our Auto; Boox's Regal, HD and Speed are choices beside it
    ("/system/etc/booxos/epd.conf.default", lambda t: re.sub(r"# 2026-12-02, the 4\.3\.1 kernel, chosen by eye.*?scroll_finish_cap=0\n", "", edit_once("live=-1\n", "live=0\n")(
        # 2026-12-27 (asked for): closed cover = its sensor on, an opening wakes; after 30 min deep sleep (sensor, Wi-Fi, Bluetooth
        # off: the power button wakes), which the Quick Panel says, with how to turn it off
        edit_once("deep_sleep_min=15\n", "deep_sleep_min=30\n")(edit_once("sleep_fast=1\n", "sleep_fast=0\n")(
        edit_once("idle_clean_s=1\n", "idle_clean_s=3\n")(edit_once("stock_system=regal\nstock_other=regal\n", "stock_system=auto\nstock_other=auto\n")(t))))), flags=re.S)),
    # the welcome overlay's static line is in the recipe's overlay config since 2026-11-22; 2026-12-27: the first-start values'
    ("/system/system_ext/overlay/config/config.xml", edit_once('    <overlay package="com.bookedos.overlay.rotation" mutable="false" enabled="true" />\n',
        '    <overlay package="com.bookedos.overlay.rotation" mutable="false" enabled="true" />\n'
        '    <overlay package="com.bookedos.overlay.defaults" mutable="false" enabled="true" />\n')),
    ("/system/bin/booxboot.sh", lambda t: edit_once('$RP -n ro.product.model "Boox Go 7"', f'$RP -n ro.product.model "{NAME}"')(
        edit_once('BookedOS/Go7/', f'BookedOS/{MODEL}/')(t))),    # 2026-11-20 (asked for): Android's "Viewing full screen" notice, shown each time an app
    # goes full screen, is marked as already confirmed at every boot (after the blur line, the same kind of setting)
    ("/system/bin/booxtheme.sh", lambda t: edit_once('[ "$(settings get global disable_window_blurs 2>/dev/null)" = 1 ] || settings put global disable_window_blurs 1\n',
        '[ "$(settings get global disable_window_blurs 2>/dev/null)" = 1 ] || settings put global disable_window_blurs 1\n'
        '[ "$(settings get secure immersive_mode_confirmations 2>/dev/null)" = confirmed ] || settings put secure immersive_mode_confirmations confirmed   # no "Viewing full screen" notice (Palma layer)\n')(t)),
    # 2026-12-26: no person's name in an image others get (a comment line, nothing else)
    ("/system/etc/booxos/pif.env", lambda t: edit_once(re.search(r"on \w+'s request", t)[0], "on the owner's request")(t)),
    # the launcher steps' wait for the end of setup (2026-11-21) is in the shared booxtheme.sh since 2026-11-22
]


def dfs(img, cmds, write=False):
    r = subprocess.run([DEBUGFS] + (["-w"] if write else []) + ["-f", "-", img], input="\n".join(cmds) + "\n",
                       capture_output=True, text=True)
    return r.stdout + r.stderr


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    src, out = sys.argv[1:]
    shutil.copyfile(src, out)
    w = tempfile.mkdtemp(prefix="palma-layer-")
    cmds, want = [], {}
    for name, dest, like, *pin in LAYER:
        local = os.path.normpath(os.path.join(ROOT, "device", "palma", name))
        own = os.path.join(ROOT, "device", "palma2", name)
        if DEVICE == "palma2" and os.path.isfile(own):
            local = own
        if pin and hashlib.sha256(open(local, "rb").read()).hexdigest()[:16] != pin[0]:
            sys.exit(f"{name} does not match its pin {pin[0]}")
        st = dfs(out, [f"stat {like}"])
        if "File not found" in st:
            sys.exit("reference file missing in the image: " + like)
        mode = [l for l in st.splitlines() if "Mode:" in l][0].split("Mode:")[1].split()[0]
        lab = f"{w}/{os.path.basename(name)}.label"
        dfs(out, [f"ea_get -f {lab} {like} security.selinux"])
        if not os.path.getsize(lab):
            sys.exit("no SELinux label on " + like)
        if "File not found" not in dfs(out, [f"stat {dest}"]):
            sys.exit("already in the image (refusing to overwrite): " + dest)
        cmds += [f"write {local} {dest}", f"set_inode_field {dest} mode 0100{mode[-3:]}",
                 f"set_inode_field {dest} uid 0", f"set_inode_field {dest} gid 0", f"ea_set -f {lab} {dest} security.selinux"]
        want[dest] = (open(local, "rb").read(), open(lab, "rb").read(), mode[-3:])
    for i, (rel, folder, fname, like_dir, like_file, pin) in enumerate(APPS):
        local = os.path.join(ROOT, rel)
        if hashlib.sha256(open(local, "rb").read()).hexdigest()[:len(pin)] != pin:
            sys.exit(f"{rel} does not match its pin {pin}")
        if "File not found" not in dfs(out, [f"stat {folder}"]):
            sys.exit("already in the image (refusing to overwrite): " + folder)
        dst = dfs(out, [f"stat {like_dir}"]); fst = dfs(out, [f"stat {like_file}"])
        if "File not found" in dst or "File not found" in fst:
            sys.exit("reference missing in the image: " + like_dir)
        dmode = [l for l in dst.splitlines() if "Mode:" in l][0].split("Mode:")[1].split()[0]
        fmode = [l for l in fst.splitlines() if "Mode:" in l][0].split("Mode:")[1].split()[0]
        dlab = f"{w}/appdir{i}.label"; flab = f"{w}/appfile{i}.label"
        dfs(out, [f"ea_get -f {dlab} {like_dir} security.selinux", f"ea_get -f {flab} {like_file} security.selinux"])
        if not os.path.getsize(dlab) or not os.path.getsize(flab):
            sys.exit("no SELinux label on " + like_dir)
        dest = f"{folder}/{fname}"
        cmds += [f"mkdir {folder}", f"set_inode_field {folder} mode 040{dmode[-3:]}", f"set_inode_field {folder} uid 0",
                 f"set_inode_field {folder} gid 0", f"ea_set -f {dlab} {folder} security.selinux",
                 f"write {local} {dest}", f"set_inode_field {dest} mode 0100{fmode[-3:]}", f"set_inode_field {dest} uid 0",
                 f"set_inode_field {dest} gid 0", f"ea_set -f {flab} {dest} security.selinux"]
        want[dest] = (open(local, "rb").read(), open(flab, "rb").read(), fmode[-3:])
    for i, (rel, dest, pin) in enumerate(REPLACE):
        local = os.path.join(ROOT, rel)
        if hashlib.sha256(open(local, "rb").read()).hexdigest()[:16] != pin:
            sys.exit(f"{rel} does not match its pin {pin}")
        st = dfs(out, [f"stat {dest}"])
        if "File not found" in st:
            sys.exit("nothing to replace in the image: " + dest)
        mode = [l for l in st.splitlines() if "Mode:" in l][0].split("Mode:")[1].split()[0]
        lab = f"{w}/repl{i}.label"
        dfs(out, [f"ea_get -f {lab} {dest} security.selinux"])
        if not os.path.getsize(lab):
            sys.exit("no SELinux label on " + dest)
        cmds += [f"rm {dest}", f"write {local} {dest}", f"set_inode_field {dest} mode 0100{mode[-3:]}",
                 f"set_inode_field {dest} uid 0", f"set_inode_field {dest} gid 0", f"ea_set -f {lab} {dest} security.selinux"]
        want[dest] = (open(local, "rb").read(), open(lab, "rb").read(), mode[-3:])
    # step 3: the Palma-compiled ART code, after checking it was compiled against exactly this image's jars and APEXes
    art = os.path.join(ROOT, ART_DIR)
    against = [l.split() for l in open(os.path.join(art, "compiled-against.sha256")) if l.strip()]
    chk = f"{w}/against"; os.makedirs(chk)
    dfs(out, [f"dump /system/{rel} {chk}/{i}" for i, (_, rel) in enumerate(against)])
    for i, (h, rel) in enumerate(against):
        if not os.path.exists(f"{chk}/{i}") or hashlib.sha256(open(f"{chk}/{i}", "rb").read()).hexdigest() != h:
            sys.exit(f"ART code in {ART_DIR} was compiled against another /system/{rel}: compile it again on a test system")
    print("[ok]  ART code in %s: all %d jars and APEXes it was compiled against are this image's" % (ART_DIR, len(against)))
    shutil.rmtree(chk)
    def art_label(like, tag):
        lab = f"{w}/art-{tag}.label"
        dfs(out, [f"ea_get -f {lab} {like} security.selinux"])
        if not os.path.exists(lab) or not os.path.getsize(lab):
            sys.exit("no SELinux label on " + like)
        return lab
    def art_put(local, dest, lab):
        cmds.extend([f"write {local} {dest}", f"set_inode_field {dest} mode 0100644", f"set_inode_field {dest} uid 0",
                     f"set_inode_field {dest} gid 0", f"ea_set -f {lab} {dest} security.selinux"])
        want[dest] = (open(local, "rb").read(), open(lab, "rb").read(), "644")
    for isa in ("arm", "arm64"):
        old = [l.split("/")[5] for l in dfs(out, [f"ls -p /system/framework/{isa}"]).splitlines() if len(l.split("/")) >= 7]
        boot = [f for f in old if f.startswith("boot") and f.rsplit(".", 1)[-1] in ("art", "oat", "vdex")]
        if "boot.art" not in boot:
            sys.exit(f"no boot image in /system/framework/{isa}")
        lab = art_label(f"/system/framework/{isa}/boot.art", isa)
        cmds.extend(f"rm /system/framework/{isa}/{f}" for f in boot)   # the multi-image set built for the other collector
        for f in sorted(os.listdir(os.path.join(art, isa))):
            if f.startswith("boot"):
                art_put(os.path.join(art, isa, f), f"/system/framework/{isa}/{f}", lab)
    lab = art_label("/system/framework/oat/arm64/am.odex", "oat")
    n_ss = 0
    for f in sorted(os.listdir(os.path.join(art, "arm64"))):
        if f.startswith("system@framework@"):          # system@framework@services.jar@classes.odex -> oat/arm64/services.odex
            jar, ext = f.split("@")[2], f.rsplit(".", 1)[-1]
            dest = f"/system/framework/oat/arm64/{jar[:-4]}.{ext}"
        elif f.startswith("apex@"):
            dest = f"/system/framework/oat/arm64/{f}"
        else:
            continue
        if "File not found" not in dfs(out, [f"stat {dest}"]):
            cmds.append(f"rm {dest}")
        art_put(os.path.join(art, "arm64", f), dest, lab); n_ss += 1
    print("[ok]  ART code queued: boot image both ABIs, %d system-server files" % n_ss)
    for i, (dest, fn) in enumerate(EDITS):
        orig = f"{w}/edit{i}.orig"
        dfs(out, [f"dump {dest} {orig}"])
        if not os.path.exists(orig):
            sys.exit("cannot read " + dest)
        st = dfs(out, [f"stat {dest}"])
        mode = [l for l in st.splitlines() if "Mode:" in l][0].split("Mode:")[1].split()[0]
        lab = f"{w}/edit{i}.label"
        dfs(out, [f"ea_get -f {lab} {dest} security.selinux"])
        if not os.path.getsize(lab):
            sys.exit("no SELinux label on " + dest)
        new = fn(open(orig).read()).encode()
        local = f"{w}/edit{i}.new"
        open(local, "wb").write(new)
        cmds += [f"rm {dest}", f"write {local} {dest}", f"set_inode_field {dest} mode 0100{mode[-3:]}",
                 f"set_inode_field {dest} uid 0", f"set_inode_field {dest} gid 0", f"ea_set -f {lab} {dest} security.selinux"]
        want[dest] = (new, open(lab, "rb").read(), mode[-3:])
    for p in REMOVE:
        cmds.append(f"rm {p}")
    def rm_dir(d):
        for l in dfs(out, [f"ls -p {d}"]).splitlines():
            parts = l.split("/")
            # a listing line starts with "/": debugfs also echoes the command, whose path has slashes of its own
            if len(parts) >= 7 and parts[0] == "" and parts[5] not in (".", ".."):
                if parts[2].startswith("04"):
                    rm_dir(f"{d}/{parts[5]}")
                elif parts[2].startswith("10"):
                    cmds.append(f"rm {d}/{parts[5]}")
                else:
                    sys.exit("neither a file nor a folder: %s/%s" % (d, parts[5]))
        cmds.append(f"rmdir {d}")
    for d in REMOVE_DIRS:
        rm_dir(d)
    dfs(out, cmds, write=True)
    for p in REMOVE + REMOVE_DIRS:
        if "File not found" not in dfs(out, [f"stat {p}"]):
            sys.exit("still present: " + p)
    print("[ok]  removed the Go 7 storage writers: %d files, %d folder(s)" % (len(REMOVE), len(REMOVE_DIRS)))
    for dest, (data, label, mode) in want.items():
        got = f"{w}/check"
        if os.path.exists(got):
            os.unlink(got)
        dfs(out, [f"dump {dest} {got}"])
        dfs(out, [f"ea_get -f {got}.label {dest} security.selinux"])
        st = dfs(out, [f"stat {dest}"])
        ok = (os.path.exists(got) and open(got, "rb").read() == data and open(got + ".label", "rb").read() == label
              and f"Mode:  0{mode}" in st.replace("Mode:  00", "Mode:  0"))
        print(("[ok]  " if ok else "[!!]  ") + "%s (%d bytes, mode %s, label %s)" % (dest, len(data), mode, label.rstrip(b"\0").decode()))
        if not ok:
            sys.exit("read-back differs: " + dest)
    # rescan every init .rc and /system/bin shell script for block-device and /metadata writers
    scan = f"{w}/scan"
    os.makedirs(f"{scan}/init"); os.makedirs(f"{scan}/bin")
    dfs(out, [f"rdump /system/etc/init {scan}/init"])
    for l in dfs(out, ["ls -p /system/bin"]).splitlines():
        p = l.split("/")
        if len(p) >= 7 and p[5].endswith(".sh"):
            dfs(out, [f"dump /system/bin/{p[5]} {scan}/bin/{p[5]}"])
    pat = re.compile(r"by-name|of=/dev/block|/dev/block/(sd|mmcblk|dm)|/metadata/")
    flagged, n = set(), 0
    for root, _, files in os.walk(scan):
        for fn in files:
            fp = os.path.join(root, fn)
            if os.path.islink(fp) or not os.path.isfile(fp):
                continue
            n += 1
            if pat.search(open(fp, errors="replace").read()):
                flagged.add(os.path.relpath(fp, scan).replace("init/init/", "init/"))
    if n < 60:
        sys.exit("rescan saw only %d files" % n)
    if flagged - ALLOWED:
        sys.exit("writers still in the image: %s" % sorted(flagged - ALLOWED))
    print("[ok]  rescan of %d init/script files: only AOSP's own writers remain (%s)" % (n, ", ".join(sorted(flagged))))
    r = subprocess.run([E2FSCK, "-f", "-n", out], capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit("e2fsck: " + r.stdout[-500:])
    wiped = wipe_free(out)
    if subprocess.run([E2FSCK, "-f", "-n", out], capture_output=True).returncode != 0:
        sys.exit("e2fsck after the free space was wiped")
    print(f"[ok]  {wiped} free blocks still held old bytes; zeroed")
    h = hashlib.sha256(open(out, "rb").read()).hexdigest()
    print("[ok]  e2fsck clean; %s sha256 %s" % (out, h))


if __name__ == "__main__":
    main()
