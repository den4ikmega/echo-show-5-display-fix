# Echo Show 5 display shift workaround

[Инструкция на русском](README.ru.md) · [Download ZIP](https://github.com/den4ikmega/echo-show-5-display-fix/archive/refs/heads/main.zip)

Does the whole picture jump sideways for a single frame roughly once a second? On one first-generation Echo Show 5, increasing the DSI horizontal front porch (HFP) to **248** stopped the visible jumps during a short test. The trade-off is a lower refresh rate, roughly **45 Hz**. This is an experimental workaround. The cause and long-term stability are unknown.

## Compatibility

- Amazon Echo Show 5 (2019), `checkers`, **KD_INX only**. The installer checks the full LCM name and `nt35521_id=4`.
- [echo-dot-assist](https://github.com/Gamer92000/echo-dot-assist/tree/main/devices/checkers) already installed, working root ADB (`adb shell id -u` returns 0), MediaTek PanelMaster at `/sys/kernel/debug/fbconfig`. Tested with ARM Linux 4.9.77.
- Python 3.9+ and [Android SDK Platform-Tools](https://developer.android.com/tools/releases/platform-tools). No pip dependencies. Put the extracted `platform-tools` directory beside `fix.py` or on PATH. The parent directory is also searched.

The script changes live display timing and edits a shell configuration executed as root. Review the code first. Keep USB ADB available for recovery if the screen goes blank. No flashing or bootloader changes. Other panels, stock Fire OS and other generations are unsupported.

## Try it

Connect only the target device by USB with its normal power supply. On Windows run **install.cmd** for the guided installation, or use these commands from the extracted directory. On macOS/Linux use `python3` instead of `python`.

```sh
python fix.py status
python fix.py test
```

`test` applies HFP 248 once and leaves startup untouched. Reboot to clear it on a device without the startup hook. Watch a fixed edge for a minute. If it helps, install and reboot the device manually.

```sh
python fix.py install
```

Wait about a minute after reboot, then run `python fix.py status`. Expect `Startup hook: present`, `Disabled: False` and `HFP=248`. To select one device explicitly use `python fix.py install --serial SERIAL`. Use `--adb PATH` for a specific adb executable.

## Undo

Run `python fix.py uninstall` and reboot. This removes the exact hook, preserves other edits, and retains the original config and disabled files under a private `p45.*.removed` directory. If the hook was manually edited, the installer refuses to overwrite it. For emergency disable with a single USB device run the following and reboot.

```sh
adb -d shell touch /data/local/hassmic/panel45/disabled
```

## How it works

The ARM executable uses [MediaTek fbconfig ioctls](https://github.com/amazon-oss/android_kernel_amazon_mt8163/blob/cronos/lineage-18.1/drivers/misc/mediatek/video/mt8163/videox/fbconfig_kdebug_platform.c). It checks PLL 220, HBP 30, VACT 960, VFP/VBP 20 and HFP 52, 592 or 248. It writes only HFP, reads it back and closes PanelMaster. The installer reads the config into host memory and stages the updated copy in a temporary directory on the PC. No configuration is sent to GitHub.

The installer saves `/data/local/hassmic/panel45/hassmic.conf.orig` and appends a background launch to `/data/local/hassmic/hassmic.conf` for the satellite role. The script checks the setting 5, 15 and 35 seconds after Android boot completion, then exits. See `/data/local/hassmic/panel45/boot.log`. Early boot, recovery and fastboot are unaffected. A display reset or configuration update may undo the workaround.

| HFP | Approx. RDMA transfers/s | Visual observation on one unit |
| ---: | ---: | --- |
| 52 | 59 | Repeated jumps |
| 96 | 55 | Still visible |
| 164 | 50 | Small jumps |
| 248 | 45–46 | No jumps noticed on repeat |
| 592 | 32 | Stable |

Rates are differences between RDMA0 transfer counts divided by elapsed time, not direct panel measurements. To report results, include panel name, kernel version, HFP and what you saw. Please omit serial numbers and private configuration.

## Build and check

A static ARMv7 binary is included. Built with ST Arm Clang 21.1.1 and LLD. Equivalent commands with LLVM:

```sh
clang --target=armv7a-linux-gnueabi -marm -mfloat-abi=soft -ffreestanding -fomit-frame-pointer -fno-stack-protector -fno-pic -O2 -c panel.c -o panel.o
ld.lld --threads=1 -static -e _start -o panel panel.o
python -m unittest -v
```

Different toolchain versions may produce different bytes. For a trusted local build, update the expected SHA-256 in `fix.py` after reviewing the result.
