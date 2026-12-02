"""Deterministic tests for scripts/check_fonts.py.

Run:  python3 -I tests/test_check_fonts.py
`probe` is tested with soffice/pdffonts mocked out, so these pass without
LibreOffice installed; see the plugin README for a real end-to-end check.
"""
import importlib.util
import json
import os
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("check_fonts", os.path.join(HERE, "..", "scripts", "check_fonts.py"))
check_fonts = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check_fonts)


class ProbeTests(unittest.TestCase):
    def test_missing_soffice_is_reported_not_raised(self):
        with mock.patch.object(check_fonts.shutil, "which", return_value=None):
            result = check_fonts.probe("Helvetica")
        self.assertIn("error", result)
        self.assertIn("soffice", result["error"])

    def test_missing_pdffonts_is_reported_not_raised(self):
        with mock.patch.object(check_fonts.shutil, "which", side_effect=lambda name: "/usr/bin/soffice" if name == "soffice" else None):
            result = check_fonts.probe("Helvetica")
        self.assertIn("error", result)
        self.assertIn("pdffonts", result["error"])

    def test_substituted_font_is_not_a_match(self):
        """Reproduces the real bug: soffice succeeds but renders a fallback font."""
        def fake_run(cmd, **kwargs):
            if cmd[0] == "soffice":
                outdir = cmd[cmd.index("--outdir") + 1]
                open(os.path.join(outdir, "probe.pdf"), "w").close()
                return mock.Mock(returncode=0, stderr="")
            # pdffonts
            return mock.Mock(returncode=0, stdout="name  type  emb  sub  uni  object ID\n----  ----  ---  ---  ---  ---------\nBAAAAA+LinuxLibertineG  TrueType  yes  yes  yes  7 0\n")

        with mock.patch.object(check_fonts.shutil, "which", return_value="/usr/bin/x"), \
             mock.patch.object(check_fonts.subprocess, "run", side_effect=fake_run):
            result = check_fonts.probe("Helvetica")
        self.assertFalse(result["matched"])
        self.assertEqual(result["found"], ["BAAAAA+LinuxLibertineG"])

    def test_matching_font_is_a_match(self):
        def fake_run(cmd, **kwargs):
            if cmd[0] == "soffice":
                outdir = cmd[cmd.index("--outdir") + 1]
                open(os.path.join(outdir, "probe.pdf"), "w").close()
                return mock.Mock(returncode=0, stderr="")
            return mock.Mock(returncode=0, stdout="name  type  emb  sub  uni  object ID\n----  ----  ---  ---  ---  ---------\nBAAAAA+Helvetica  TrueType  yes  yes  yes  7 0\n")

        with mock.patch.object(check_fonts.shutil, "which", return_value="/usr/bin/x"), \
             mock.patch.object(check_fonts.subprocess, "run", side_effect=fake_run):
            result = check_fonts.probe("Helvetica")
        self.assertTrue(result["matched"])

    def test_conversion_failure_is_reported(self):
        def fake_run(cmd, **kwargs):
            if cmd[0] == "soffice":
                return mock.Mock(returncode=1, stderr="boom")
            return mock.Mock(returncode=0, stdout="")

        with mock.patch.object(check_fonts.shutil, "which", return_value="/usr/bin/x"), \
             mock.patch.object(check_fonts.subprocess, "run", side_effect=fake_run):
            result = check_fonts.probe("Helvetica")
        self.assertIn("error", result)
        self.assertIn("boom", result["error"])


class FontconfigAndSettingsTests(unittest.TestCase):
    def test_write_fontconfig_lists_macos_font_dirs(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "nested", "fonts.conf")
            result = check_fonts.write_fontconfig(path)
            self.assertEqual(result["written"], path)
            content = open(path, encoding="utf-8").read()
            self.assertIn("/System/Library/Fonts", content)
            self.assertIn("/Library/Fonts", content)

    def test_set_env_creates_settings_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, ".claude", "settings.local.json")
            check_fonts.set_env(path, "FONTCONFIG_FILE", "/x/fonts.conf")
            data = json.load(open(path, encoding="utf-8"))
            self.assertEqual(data["env"]["FONTCONFIG_FILE"], "/x/fonts.conf")

    def test_set_env_preserves_other_keys(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "settings.local.json")
            with open(path, "w", encoding="utf-8") as fh:
                json.dump({"permissions": {"allow": ["Bash(ls:*)"]}, "existingKey": "keepme"}, fh)
            check_fonts.set_env(path, "FONTCONFIG_FILE", "/x/fonts.conf")
            data = json.load(open(path, encoding="utf-8"))
            self.assertEqual(data["existingKey"], "keepme")
            self.assertEqual(data["permissions"], {"allow": ["Bash(ls:*)"]})
            self.assertEqual(data["env"]["FONTCONFIG_FILE"], "/x/fonts.conf")

    def test_set_env_merges_into_existing_env_block(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "settings.local.json")
            with open(path, "w", encoding="utf-8") as fh:
                json.dump({"env": {"OTHER_VAR": "1"}}, fh)
            check_fonts.set_env(path, "FONTCONFIG_FILE", "/x/fonts.conf")
            data = json.load(open(path, encoding="utf-8"))
            self.assertEqual(data["env"]["OTHER_VAR"], "1")
            self.assertEqual(data["env"]["FONTCONFIG_FILE"], "/x/fonts.conf")


if __name__ == "__main__":
    unittest.main()
