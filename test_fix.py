import hashlib
import unittest
import fix


class Checks(unittest.TestCase):
    def test_select(self):
        devices = "List of devices attached\nA\tdevice\nB\tdevice\n"
        with self.assertRaises(RuntimeError):
            fix.select(devices, None)
        self.assertEqual(fix.select(devices, "B"), "B")
        for value in ("", "A\toffline", "A\tunauthorized"):
            with self.assertRaises(RuntimeError):
                fix.select(value, None)

    def test_roundtrip(self):
        for conf in (b"", b"ARGS=abc", b"# comment\nARGS=\n"):
            installed = fix.changed(conf)
            self.assertEqual(fix.changed(installed, True), conf)
            with self.assertRaises(RuntimeError):
                fix.changed(installed)
            with self.assertRaises(RuntimeError):
                fix.changed(installed.replace(b"satellite", b"edited"), True)
        self.assertEqual(fix.changed(fix.changed(b"A=1\n") + b"B=2\n", True), b"A=1\nB=2\n")

    def test_package(self):
        self.assertEqual(fix.changed(b"ARGS=\n" + fix.HOOKS[1], True), b"ARGS=\n")
        self.assertEqual(hashlib.sha256((fix.ROOT / "panel").read_bytes()).hexdigest(), fix.SHA)
        self.assertTrue(fix.HOOK.startswith(b"\n"))
        self.assertTrue(fix.HOOK.endswith(b"\n"))


if __name__ == "__main__":
    unittest.main()
