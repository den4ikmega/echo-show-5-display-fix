import contextlib
import io
import tempfile
import unittest
from pathlib import Path

import fix
import tuning


class Calibration(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "device.json"
        self.writes = []

    def calibrate(self, answers, current=None, mode="inx"):
        answers = iter(answers)
        with contextlib.redirect_stdout(io.StringIO()):
            return tuning.tune(mode, fix.PROFILES[mode][-1], self.writes.append,
                               current or (lambda: self.writes[-1]), self.path,
                               ask=lambda _: next(answers), wait=lambda _: None)

    def test_select_and_install(self):
        self.assertEqual(self.calibrate(["1", "3", "2", "1"]), 164)
        self.assertEqual(self.writes, [96, 164, 164])
        self.assertEqual(tuning.load(self.path, "inx"), 164)
        with self.assertRaises(ValueError):
            tuning.load(self.path, "kd_inx")

    def test_decline(self):
        self.assertIsNone(self.calibrate(["2", ""]))
        self.assertEqual(tuning.load(self.path, "inx"), 96)
        self.assertEqual(self.writes, [96])

    def test_rollback(self):
        for mode, settings in tuning.STEPS.items():
            for answers in (["1"] * len(settings), ["0"]):
                self.assertIsNone(self.calibrate(answers, mode=mode))
                self.assertEqual(self.writes[-1], fix.PROFILES[mode][-1])
                self.assertFalse(self.path.exists())

    def test_driver_override(self):
        with self.assertRaises(RuntimeError):
            self.calibrate([], lambda: 30)
        self.assertEqual(self.writes, [96, 30])
        self.assertFalse(self.path.exists())

    def test_panels(self):
        for mode, (vendor, *_) in fix.PROFILES.items():
            lcm = "lcm=1-st7701s_wsvga_dsi_vdo_checkers_st_" + mode
            self.assertEqual(fix.identify([lcm, f"nt35521_id={vendor}"]), mode)
            with self.assertRaises(RuntimeError):
                fix.identify([lcm, "nt35521_id=9"])
            self.assertTrue(all(tuning.valid(mode, x) for x in tuning.STEPS[mode]))
            self.assertEqual(mode in tuning.DEFAULT_HFP, mode not in tuning.EXPERIMENTAL)
        for value in (0, 30, 55, 564, "352", True):
            self.assertFalse(tuning.valid("inx", value))
        self.assertNotEqual(tuning.profile_path("a","inx"), tuning.profile_path("b","inx"))
