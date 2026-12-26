"""USB ADB installer for an already rooted Echo Show 5 running echo-dot-assist."""
import argparse
import hashlib
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import tuning

ROOT = Path(__file__).resolve().parent
BASE = "/data/local/hassmic"
DIR = BASE + "/panel45"
CONF = BASE + "/hassmic.conf"
SHA = "94a9da16dde538aee63c67a616963da096fe635a282f69e13105c0dfdbf5b096"
# vendor ID, PLL, HBP, VFP, VBP, original HFP
PROFILES = {
    "kd_inx": (4, 220, 30, 20, 20, 52),
    "inx": (2, 212, 20, 20, 16, 30),
    "protokd": (0, 213, 12, 6, 6, 50),
    "kd_ctp": (1, 212, 20, 20, 16, 30),
    "truly": (3, 209, 20, 20, 20, 20),
    "kd_hsd": (5, 212, 30, 16, 20, 20),
}
FILES = ("panel", "panel-start.sh", "panel-hook.conf")
HOOK = (ROOT / FILES[2]).read_bytes().replace(b"\r\n", b"\n")
HOOKS = (HOOK, HOOK.replace(b"# checkers panel45", b"# checkers KD_INX 45 Hz"))


def find_adb():
    for parent in (ROOT, ROOT.parent):
        path = parent / "platform-tools" / ("adb.exe" if sys.platform == "win32" else "adb")
        if path.is_file():
            return str(path)
    return shutil.which("adb")


def run(*args):
    p = subprocess.run(args, stdout=subprocess.PIPE, timeout=30)
    if p.returncode:
        raise RuntimeError(f"ADB failed (exit {p.returncode}). Check root, USB and device permissions.")
    return p.stdout


def select(devices, serial):
    rows = [line.split() for line in devices.splitlines() if line.strip() and
            not line.startswith(("List of devices", "*"))]
    if serial:
        rows = [r for r in rows if r[0] == serial]
    if len(rows) != 1 or rows[0][1:2] != ["device"]:
        raise RuntimeError("Connect one authorized device or use --serial SERIAL. Check adb devices.")
    return rows[0][0]


def changed(old, remove=False):
    if remove:
        matches = [hook for hook in HOOKS if old.count(hook) == 1]
        if len(matches) != 1 or old.count(b"/panel45/") != HOOK.count(b"/panel45/"):
            raise RuntimeError("Hook missing or modified. Refusing to rewrite configuration.")
        return old.replace(matches[0], b"", 1)
    if b"/panel45/" in old or b"# checkers KD_INX 45 Hz" in old:
        raise RuntimeError("Existing hook detected. Use status or uninstall first.")
    return old + HOOK


def identify(tokens):
    for mode, (vendor, *_) in PROFILES.items():
        if ("lcm=1-st7701s_wsvga_dsi_vdo_checkers_st_" + mode in tokens
                and f"nt35521_id={vendor}" in tokens):
            return mode
    raise RuntimeError("Unsupported panel or vendor ID.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["status", "test", "install", "uninstall", "tune", "report"], default="status", nargs="?")
    parser.add_argument("--experimental", action="store_true", help="Opt in to untested Checkers panels")
    parser.add_argument("--ru", action="store_true", help="Russian calibration prompts")
    setting = parser.add_mutually_exclusive_group()
    setting.add_argument("--saved", action="store_true", help="Use this device's saved calibration")
    setting.add_argument("--hfp", type=int, help="Override the default on a tested panel")
    parser.add_argument("--adb", default=find_adb())
    parser.add_argument("--serial")
    args = parser.parse_args()
    if (args.saved or args.hfp is not None) and args.action not in ("test", "install"):
        parser.error("--saved and --hfp apply to test/install")
    if not args.adb:
        parser.error("Install Android platform-tools or specify --adb PATH.")
    serial = select(run(args.adb, "devices").decode(), args.serial)
    adb = (args.adb, "-s", serial)

    def shell(cmd):
        return run(*adb, "shell", "-T", cmd).replace(b"\r\n", b"\n")

    def read(path):
        shell("test -r " + path)
        return run(*adb, "exec-out", "cat " + path)

    def exists(path):
        return shell(f"if [ -e {path} ] || [ -L {path} ]; then echo yes; fi").strip() == b"yes"

    def upload(data, dest):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "upload"
            src.write_bytes(data)
            run(*adb, "push", str(src), dest)
        if read(dest) != data:
            raise RuntimeError("Upload verification failed.")

    if shell("id -u").strip() != b"0":
        raise RuntimeError("Root ADB required. This tool cannot root a device.")
    if shell("getprop ro.product.device").strip() != b"checkers":
        raise RuntimeError("Requires Echo Show 5 first generation (checkers).")
    tokens = read("/proc/cmdline").decode().split()
    mode = identify(tokens)
    vendor, pll, hbp, vfp, vbp, stock = PROFILES[mode]
    print(f"checkers {mode.upper()} (ID {vendor})")
    path = tuning.profile_path(serial, mode)
    expected = {f"PLL={pll}", f"HBP={hbp}", f"VFP={vfp}", f"VBP={vbp}", "VACT=960"}
    if mode in tuning.EXPERIMENTAL and args.action in ("tune", "install", "test"):
        if not args.experimental or (args.action != "tune" and not args.saved):
            raise RuntimeError("Untested panel. Start with tune --experimental. No presets.")
        print("EXPERIMENTAL: untested timing. Keep USB connected. Reboot if the display fails.")
    if args.action in ("test", "install"):
        target = tuning.load(path, mode) if args.saved else (
            args.hfp if args.hfp is not None else tuning.DEFAULT_HFP[mode])
        if not tuning.valid(mode, target):
            raise ValueError("Invalid HFP. See tuning.py for limits.")
    shell(f"test ! -L {BASE} && test ! -L {CONF} && test -f {CONF} && "
          f"test ! -L {DIR} && test \"$(stat -c %u {BASE})\" = 0 && "
          f"test \"$(stat -c %u {CONF})\" = 0 && test -f /sys/kernel/debug/fbconfig")
    old = read(CONF)
    if len(old) != int(shell(f"stat -c %s {CONF}")):
        raise RuntimeError("Configuration length mismatch.")
    installed = exists(DIR)
    if installed:
        shell(f"test \"$(stat -c %u:%a {DIR})\" = 0:700")
    if args.action == "status":
        if path.is_file():
            print("Saved locally:", path)
        print("Startup hook:", "present" if any(hook in old for hook in HOOKS) else "absent")
        print("Directory:", "present" if installed else "absent")
        if installed:
            print("Disabled:", exists(DIR + "/disabled"))
            print(shell(f"{DIR}/panel").decode().strip())
        return
    remove = args.action == "uninstall"
    if args.action == "install" and installed and not (args.saved or args.hfp is not None):
        raise RuntimeError("Already installed. Use tune or install --saved to update.")
    if remove and not installed:
        raise RuntimeError("No panel45 installation found.")
    if args.action in ("install", "tune"):
        shell("test -f /system/hassmic/main.sh && grep -Fq '. $CONF' /system/hassmic/main.sh")
        if installed:
            changed(old, True)  # Verify hook, including the legacy version.
            shell(f"test -f {DIR}/hassmic.conf.orig && test -f {DIR}/panel-start.sh")
        else:
            new = changed(old)
    if remove:
        new = changed(old, True)
    stage = shell(f"umask 077; mktemp -d {BASE}/p45.XXXXXX").decode().strip()
    if not re.fullmatch(re.escape(BASE) + r"/p45\.[A-Za-z0-9]{6}", stage):
        raise RuntimeError("Unexpected temporary directory.")
    try:
        if not remove:
            for name in FILES:
                data = (ROOT / name).read_bytes()
                if name == "panel":
                    if hashlib.sha256(data).hexdigest() != SHA:
                        raise RuntimeError("Unexpected panel binary. Check your download.")
                else:
                    data = data.replace(b"\r\n", b"\n")
                upload(data, stage + "/" + name)
            shell(f"cd {stage} && chmod 700 panel && chmod 600 panel-* && sh -n panel-start.sh")
            binary = stage + "/panel"
            values = shell(binary).decode().splitlines()
            print(*values, sep="\n")
            if args.action == "report":
                print("Kernel:", shell("uname -r").decode().strip())
                return
            if not expected.issubset(values):
                raise RuntimeError("Unexpected timing profile.")
            def current():
                return int(dict(line.split("=", 1) for line in shell(binary).decode().splitlines())["HFP"])

            def apply(value):
                if value != stock and not tuning.valid(mode, value):
                    raise ValueError("Invalid HFP")
                if f"applied_HFP={value}" not in shell(f"{binary} {mode} {value}").decode().splitlines():
                    raise RuntimeError("HFP readback failed")

            if args.action == "tune":
                start = current()
                if start != stock and not tuning.valid(mode, start):
                    raise RuntimeError("Unexpected starting HFP. Reboot and retry.")
                target = tuning.tune(mode, start, apply, current, path, args.ru)
                if target is None:
                    return
            if args.action == "test":
                apply(target)
                print("Applied HFP", target)
                print("Temporary setting. Reboot to reset. No startup changes.")
                return
            upload(f"{mode} {target}\n".encode(), stage + "/profile.txt")
            shell(f"cd {stage} && chmod 600 profile.txt")
            if installed:
                # Keep the original backup and hook. Archive the complete old installation.
                archive = stage + ".previous"
                if read(CONF) != old:
                    raise RuntimeError("Configuration changed during setup. Retry.")
                apply(target)
                shell(f"test ! -e {archive} && cp {DIR}/hassmic.conf.orig {stage}/hassmic.conf.orig && "
                      f"chmod 600 {stage}/hassmic.conf.orig && mv {DIR} {archive} && "
                      f"( mv {stage} {DIR} || {{ mv {archive} {DIR}; exit 1; }} ) && sync")
                print("Updated and enabled HFP", target, "Previous installation:", archive)
                return
        upload(new, stage + "/new")
        shell(f"cd {stage} && cp {CONF} hassmic.conf.orig && chmod 600 hassmic.conf.orig && sh -n new")
        if read(stage + "/hassmic.conf.orig") != old:
            raise RuntimeError("Configuration changed during setup. Retry.")
        commit = (f"chmod $(stat -c %a {CONF}) new && cmp hassmic.conf.orig {CONF} && "
                  f"mv new {CONF}")
        if remove:
            archive = stage + ".removed"
            shell(f"cd {stage} && test ! -e {archive} && {commit} && touch {DIR}/disabled && "
                  f"mv {DIR} {archive} && sync")
            print("Startup hook removed. Backup and disabled files retained at", archive)
        else:
            shell(f"cd {stage} && test ! -e {DIR} && ./panel {mode} {target} && "
                  f"mv {stage} {DIR} && ( {commit} || {{ mv {DIR} {stage}; exit 1; }} ) && sync")
            print("Installed HFP", target, "Original configuration saved at", DIR + "/hassmic.conf.orig")
        if read(CONF) != new:
            raise RuntimeError("Configuration verification failed. Check status.")
        print("Reboot the Echo Show to verify startup.")
    finally:
        shell(f"if [ -d {stage} ]; then cd {stage} && "
              f"rm -f panel panel-start.sh panel-hook.conf profile.txt new hassmic.conf.orig && rmdir {stage}; fi")


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        sys.exit("Cancelled.")
    except (ValueError, RuntimeError, OSError, subprocess.TimeoutExpired) as exc:
        sys.exit(f"Error: {exc}")
