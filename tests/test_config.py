import copy
import unittest

from engine import config


class ConfigTest(unittest.TestCase):
    def test_gold_loads(self):
        cfg = config.load("gold")
        self.assertEqual(cfg["branch"]["instagram"], "@goodrich_gold")
        self.assertEqual(cfg["publish"]["mode"], "approval")

    def test_bad_names_blocked(self):
        for bad in ("../x", "a/b", "..", ".hidden", "a\\b", ""):
            with self.assertRaises(config.ConfigError):
                config.safe_name(bad)
        self.assertEqual(config.safe_name("2026-12-19_수수료개편"), "2026-12-19_수수료개편")

    def test_validate_catches_errors(self):
        cfg = copy.deepcopy(config.load("gold"))
        cfg["script_rules"]["scenes"] = 5
        cfg["colors"]["primary"] = "gold"
        cfg["voice"]["speed"] = 1.5
        errs = config.validate(cfg)
        self.assertEqual(len(errs), 3, errs)

    def test_missing_account(self):
        with self.assertRaises(config.ConfigError):
            config.load("nope")


if __name__ == "__main__":
    unittest.main()
