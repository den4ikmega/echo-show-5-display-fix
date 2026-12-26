"""USB ADB installer for an already rooted Echo Show 5 running echo-dot-assist."""
import argparse
import hashlib
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
BASE = "/data/local/hassmic"
DIR = BASE + "/panel45"
CONF = BASE + "/hassmic.conf"
LCM = "st7701s_wsvga_dsi_vdo_checkers_st_kd_inx"
SHA = "9f38fbd0a7fa27e06c1d450917562ba2eb16cc5ec29bbe3a31123430b08c45a8"
FILES = ("panel", "panel-start.sh", "panel-hook.conf")
HOOK = (ROOT / FILES[2]).read_bytes().replace(b"\r\n", b"\n")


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
        if old.count(HOOK) != 1 or old.count(b"/panel45/") != HOOK.count(b"/panel45/"):
            raise RuntimeError("Hook missing or modified. Refusing to rewrite configuration.")
        return old.replace(HOOK, b"", 1)
    if b"/panel45/" in old or b"# checkers KD_INX 45 Hz" in old:
        raise RuntimeError("Existing hook detected. Use status or uninstall first.")
    return old + HOOK


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["status", "test", "install", "uninstall"], default="status", nargs="?")
    parser.add_argument("--adb", default=find_adb())
    parser.add_argument("--serial")
    args = parser.parse_args()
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
    panel = next((v for v in tokens if v.startswith("lcm=")), "unknown")
    print("checkers", panel)
    if panel != "lcm=1-" + LCM or "nt35521_id=4" not in tokens:
        raise RuntimeError("Unsupported panel. Only KD_INX (ID 4) has been tested.")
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
        print("Startup hook:", "present" if HOOK in old else "absent")
        print("Directory:", "present" if installed else "absent")
        if installed:
            print("Disabled:", exists(DIR + "/disabled"))
            print(shell(f"{DIR}/panel").decode().strip())
        return
    remove = args.action == "uninstall"
    if args.action == "install" and installed:
        raise RuntimeError("panel45 already exists. Use status or uninstall first.")
    if remove and not installed:
        raise RuntimeError("No panel45 installation found.")
    if args.action == "install":
        shell("test -f /system/hassmic/main.sh && grep -Fq '. $CONF' /system/hassmic/main.sh")
    new = changed(old, remove) if args.action != "test" else None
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
            values = shell(stage + "/panel").decode().splitlines()
            print(*values, sep="\n")
            if not {"PLL=220", "HBP=30", "VACT=960", "VFP=20", "VBP=20"}.issubset(values):
                raise RuntimeError("Unexpected timing profile.")
            if args.action == "test":
                print(shell(stage + "/panel boot").decode().strip())
                print("Temporary setting. Reboot to reset. No startup changes.")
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
            shell(f"cd {stage} && test ! -e {DIR} && ./panel boot && "
                  f"mv {stage} {DIR} && ( {commit} || {{ mv {DIR} {stage}; exit 1; }} ) && sync")
            print("Installed. Original configuration saved at", DIR + "/hassmic.conf.orig")
        if read(CONF) != new:
            raise RuntimeError("Configuration verification failed. Check status.")
        print("Reboot the Echo Show to verify startup.")
    finally:
        shell(f"if [ -d {stage} ]; then cd {stage} && "
              f"rm -f panel panel-start.sh panel-hook.conf new hassmic.conf.orig && rmdir {stage}; fi")


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, OSError, subprocess.TimeoutExpired) as exc:
        sys.exit(f"Error: {exc}")
