# Echo Show 5 display shift workaround

> **Vibe-coded with OpenAI Codex.** This project uses AI-generated code. Only KD_INX and INX have been tested on hardware.

[Инструкция на русском](README.ru.md) · [Download ZIP](https://github.com/den4ikmega/echo-show-5-display-fix/archive/refs/heads/main.zip)

Does the whole picture jump sideways for a single frame roughly once a second? On one first-generation Echo Show 5 with a KD_INX panel, increasing the DSI horizontal front porch (HFP) to **248** stopped the visible jumps during a short test. The trade-off is a lower refresh rate, roughly **45 Hz**. A second device with an INX panel needed **HFP 352 (~40 Hz)**. This is an experimental workaround. The cause and long-term stability are unknown.

## Compatibility

- Amazon Echo Show 5 (2019), `checkers`, **KD_INX or INX**. The installer checks the full LCM name and vendor ID (4 for KD_INX, 2 for INX).
- [echo-dot-assist](https://github.com/Gamer92000/echo-dot-assist/tree/main/devices/checkers) already installed, working root ADB (`adb shell id -u` returns 0), MediaTek PanelMaster at `/sys/kernel/debug/fbconfig`. Tested with ARM Linux 4.9.77.
- Python 3.9+ and [Android SDK Platform-Tools](https://developer.android.com/tools/releases/platform-tools). No pip dependencies. Put the extracted `platform-tools` directory beside `fix.py` or on PATH. The parent directory is also searched.

The script changes live display timing and edits a shell configuration executed as root. Review the code first. Keep USB ADB available for recovery if the screen goes blank. No flashing or bootloader changes. Four other Checkers panels are experimental. Stock Fire OS and other generations are unsupported.

## Interactive tuning

Wait one minute after startup. Run **tune.cmd** on Windows and select English, or run `python fix.py tune` in a writable checkout. Watch stationary text for 15–20 seconds after each change. The tool verifies HFP readback. You judge the visible result.

| Input | Action |
| --- | --- |
| 1 | Jumps remain. Increase HFP to try a lower refresh rate |
| 2 | Stable. Save the setting locally |
| 3 | Repeat this step |
| 0 | Cancel and restore the starting HFP |

After saving, **1** installs or replaces and enables startup. **Enter** leaves the live setting in place until reset without changing startup. If all settings fail, the tool attempts to restore the starting HFP. Reboot if the USB link drops or the display stops responding.

Profiles are in `profiles/` beside the script, keyed by panel and a hash of the ADB serial. Keep this folder when upgrading. Run `python fix.py test --saved` to reapply or `python fix.py install --saved` to enable at startup. Updates archive the previous installation in `p45.*.previous` on the Echo.

## Changing settings

Edit `DEFAULT_HFP` in [tuning.py](tuning.py) for preset values and `STEPS` for the calibration sequence. For a one-off override use `python fix.py test --hfp 288` or persist it with `python fix.py install --hfp 288`. Manual overrides allow multiples of four from 52 through 592 for KD_INX or 560 for INX. These are software limits. Individual values may be unstable.

## Experimental panels

`python fix.py report` prints panel, vendor ID, timing and kernel information without setting HFP. **PROTOKD (0), KD_CTP (1), TRULY (3) and KD_HSD (5)** have experimental support based on the [kernel driver](https://github.com/amazon-oss/android_kernel_amazon_mt8163/blob/cronos/lineage-18.1/drivers/misc/mediatek/lcm/st7701s_wsvga_dsi_vdo_checkers/st7701s_wsvga_dsi_vdo_checkers.c). No presets are provided.

Use `python fix.py tune --experimental` and keep USB connected. The experimental HFP ceiling is 352. To install a previously calibrated result use `python fix.py install --saved --experimental`. If timing checks fail, please report the timing values instead of bypassing the checks.

## Try it

Connect only the target device by USB with its normal power supply. On Windows run **install.cmd** for the guided installation, or use these commands from the extracted directory. On macOS/Linux use `python3` instead of `python`.

```sh
python fix.py status
python fix.py test
```

`test` applies the matching HFP once and leaves startup untouched. Reboot to clear it on a device without the startup hook. Watch a fixed edge for a minute. If it helps, install and reboot the device manually.

```sh
python fix.py install
```

Wait about a minute after reboot, then run `python fix.py status`. For presets expect `Startup hook: present`, `Disabled: False` and `HFP=248` (KD_INX) or `HFP=352` (INX). To select one device explicitly use `python fix.py install --serial SERIAL`. Use `--adb PATH` for a specific adb executable.

## Undo

Run `python fix.py uninstall` and reboot. This removes the exact hook, preserves other edits, and retains the original config and disabled files under a private `p45.*.removed` directory. If the hook was manually edited, the installer refuses to overwrite it. For emergency disable with a single USB device run the following and reboot.

```sh
adb -d shell touch /data/local/hassmic/panel45/disabled
```

## How it works

The ARM executable uses [MediaTek fbconfig ioctls](https://github.com/amazon-oss/android_kernel_amazon_mt8163/blob/cronos/lineage-18.1/drivers/misc/mediatek/video/mt8163/videox/fbconfig_kdebug_platform.c). For KD_INX it checks PLL 220, HBP 30, VACT 960, VFP/VBP 20 and the current HFP. For INX it checks PLL 212, HBP 20, VACT 960, VFP/VBP 20/16 and the current HFP. It writes only HFP, reads it back and closes PanelMaster. The installer reads the config into host memory and stages the updated copy in a temporary directory on the PC. No configuration is sent to GitHub.

The installer saves `/data/local/hassmic/panel45/hassmic.conf.orig` and appends a background launch to `/data/local/hassmic/hassmic.conf` for the satellite role. The script checks the setting 5, 15 and 35 seconds after Android boot completion, then exits. See `/data/local/hassmic/panel45/boot.log`. Early boot, recovery and fastboot are unaffected. A display reset or configuration update may undo the workaround.

On **INX** (ID 2) HFP 224 still showed jumps at about 46.5 Hz. HFP **352** was visually stable at about **40 Hz** in a short test. The following measurements apply to KD_INX only.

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
