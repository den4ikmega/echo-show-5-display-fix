"""HFP settings and the interactive calibration loop. No third-party dependencies."""
import hashlib
import json
from pathlib import Path
import time

DEFAULT_HFP = {"kd_inx": 248, "inx": 352}
EXPERIMENTAL = ("protokd", "kd_ctp", "truly", "kd_hsd")
STEPS = {
    "kd_inx": (96, 164, 248, 352, 464, 592),
    "inx": (96, 164, 224, 288, 352, 448, 560),
    **{mode: (96, 164, 224, 288, 352) for mode in EXPERIMENTAL},
}


def valid(mode, hfp):
    return (mode in STEPS and type(hfp) is int and 52 <= hfp <= {"kd_inx": 592, "inx": 560}.get(mode, 352)
            and hfp % 4 == 0)


def profile_path(serial, mode):
    key = hashlib.sha256(serial.encode()).hexdigest()[:20]
    return Path(__file__).resolve().parent / "profiles" / f"{mode}-{key}.json"


def save(path, mode, hfp):
    if not valid(mode, hfp):
        raise ValueError("Invalid HFP")
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps({"mode": mode, "hfp": hfp}) + "\n", encoding="utf-8")
    tmp.replace(path)


def load(path, mode):
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("mode") != mode or not valid(mode, data.get("hfp")):
        raise ValueError("Invalid saved profile")
    return data["hfp"]


def tune(mode, original, apply, current, path, ru=False, ask=input, wait=time.sleep):
    """Return a value only on explicit consent to install or replace startup."""
    steps = STEPS[mode]
    if not steps or any(not valid(mode, v) for v in steps):
        raise ValueError("Check STEPS in tuning.py")
    def message(en, ru_text):
        return ru_text if ru else en

    print(message("Watch a fixed edge for 15-20 seconds at each step.",
                  "На каждом шаге смотри на край текста или значка 15–20 секунд."))
    keep = False
    try:
        for value in steps:
            while True:
                print(f"\nHFP {value}", flush=True)
                apply(value)
                wait(2)
                if current() != value:
                    raise RuntimeError("Driver changed HFP. Wait for startup to finish and retry.")
                reply = ask(message(
                    "Still jumping? [1] Yes, lower rate  [2] No, save  [3] Repeat  [0] Cancel > ",
                    "Есть рывки? [1] Да, снизить частоту  [2] Нет, сохранить  [3] Повторить  [0] Отмена > "
                )).strip()
                if reply == "0":
                    return None
                if reply not in ("1", "2"):
                    continue
                if current() != value:
                    print(message("HFP changed. Repeating.", "HFP изменился. Повторяем."))
                    continue
                if reply == "1":
                    break
                save(path, mode, value)
                keep = True
                print(message("Saved", "Сохранено"), path)
                answer = ask(message(
                    "Install or replace startup with this value? [1] Yes  [Enter] No > ",
                    "Добавить в автозагрузку или заменить прежнюю настройку? [1] Да  [Enter] Нет > "
                )).strip()
                if answer == "1":
                    return value
                print(message("Live setting kept until reset. Startup unchanged.",
                              "Режим оставлен до сброса. Автозагрузка не изменена."))
                return None
        print(message("No stable setting found.", "Стабильный режим не найден."))
    finally:
        if not keep:
            apply(original)
            if current() != original:
                raise RuntimeError("Restore failed. Reboot the device.")
            print(message("Restored HFP", "Восстановлен HFP"), original)
