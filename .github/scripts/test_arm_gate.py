"""Host, fallback and upload contracts, independent of workflow text."""
import errno
import subprocess
import unittest
from unittest.mock import patch

import arm_gate

PASS = ("success", "true", "1234")
NO_ARM32 = ("success", "false", "")
SKIP = ("skipped", "", "")


class ArmGateTests(unittest.TestCase):
    def test_only_exec_format_errors_admit_another_host(self):
        with patch("arm_gate.subprocess.run", side_effect=OSError(errno.ENOEXEC, "format")):
            self.assertFalse(arm_gate.can_execute("probe"))
        for failure in (OSError(errno.EACCES, "denied"), OSError(errno.ENOENT, "missing"),
                        subprocess.CalledProcessError(1, "probe"), subprocess.TimeoutExpired("probe", 10)):
            with self.subTest(failure=failure), patch("arm_gate.subprocess.run", side_effect=failure):
                with self.assertRaises(type(failure)):
                    arm_gate.can_execute("probe")

    def test_native_success_and_single_replacement(self):
        self.assertEqual(arm_gate.verify("apt", PASS, SKIP), "1234")
        self.assertEqual(arm_gate.verify("pacman", NO_ARM32, PASS), "1234")

    def test_fail_closed(self):
        for first, second in [(PASS, PASS), (NO_ARM32, SKIP), (NO_ARM32, NO_ARM32),
                              (("failure", "false", ""), PASS), (("failure", "true", "1234"), SKIP),
                              (("success", "true", ""), SKIP), (SKIP, PASS), (SKIP, SKIP),
                              (NO_ARM32, ("failure", "true", "")), (("success", "true", "0"), SKIP)]:
            with self.subTest(first=first, second=second), self.assertRaises(RuntimeError):
                arm_gate.verify("arm", first, second)

    def test_check_arm32_machine_and_class(self):
        good = b"\x7fELF\x01\x01" + bytes(12) + b"\x28\x00"
        arm_gate.require_arm_elf(good)
        for data in [b"", good[:-1], good[:4] + b"\x02" + good[5:], good[:-2] + b"\xb7\x00"]:
            with self.subTest(data=data), self.assertRaises(ValueError):
                arm_gate.require_arm_elf(data)


if __name__ == "__main__":
    unittest.main()
