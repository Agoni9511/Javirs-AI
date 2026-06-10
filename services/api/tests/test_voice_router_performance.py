import unittest
from pathlib import Path


class VoiceRouterPerformanceTests(unittest.TestCase):
    def test_voice_config_reachability_check_is_opt_in(self) -> None:
        source = Path("app/routers/voice.py").read_text(encoding="utf-8")

        self.assertIn("check_reachable: bool = False", source)
        self.assertIn('info["reachabilityChecked"] = check_reachable', source)
        self.assertIn('info["reachable"] = None', source)
        self.assertIn("if check_reachable:", source)
        self.assertIn("await check_voice_reachable()", source)


if __name__ == "__main__":
    unittest.main()
