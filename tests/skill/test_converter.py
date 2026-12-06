"""Contract tests against an extracted skill release, using only its Python files."""

import os
from pathlib import Path
import subprocess
import sys
import unittest


RUNNER = Path(os.environ["MDTO_SKILL_DIR"]).resolve() / "scripts" / "convert.py"


class SkillTest(unittest.TestCase):
    def run_draft(self, source, *args, target="whatsapp", lang="de", check=True):
        return subprocess.run(
            [sys.executable, "-I", "-S", str(RUNNER), "--target", target, "--lang", lang, *args],
            input=source, capture_output=True, encoding="utf-8", check=check, timeout=10,
        )

    def test_authorship_and_repeated_credit(self):
        credit = "KI-generiert · Formatiert mit mdto-messages"
        signed = self.run_draft("Hallo", "--provenance", "ai").stdout
        self.assertEqual(signed, "Hallo\n\n" + credit)
        self.assertEqual(self.run_draft(signed, "--provenance", "ai").stdout, signed)
        self.assertEqual(self.run_draft(signed).stdout, signed)
        self.assertEqual(self.run_draft(signed, "--no-attribution").stdout, signed)
        for args in ([], ["--provenance", "human"], ["--provenance", "unknown"]):
            self.assertEqual(self.run_draft("Hallo", *args).stdout, "Hallo\n\nFormatiert mit mdto-messages")
        self.assertEqual(self.run_draft("Hallo", "--no-attribution").stdout, "Hallo")

    def test_localization(self):
        result = self.run_draft("Olá", "--provenance", "ai", lang="pt-BR")
        self.assertEqual(result.stdout, "Olá\n\nGerado por IA · Formatado com mdto-messages")
        result = self.run_draft("Hei", lang="fi", check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")
        result = self.run_draft("Hei", "--attribution-text", "Muotoiltu mdto-messagesilla", lang="fi")
        self.assertEqual(result.stdout, "Hei\n\nMuotoiltu mdto-messagesilla")

    def test_rich_output_escapes_custom_credit(self):
        for target in ("slack", "teams"):
            with self.subTest(target=target):
                result = self.run_draft("**Hallo**", "--format", "html", "--attribution-text",
                                        "Credits <x> & du", target=target)
                self.assertIn("<strong>Hallo</strong>", result.stdout)
                self.assertIn("<small>Credits &lt;x&gt; &amp; du</small>", result.stdout)
        self.assertNotEqual(self.run_draft("Hi", "--format", "html", check=False).returncode, 0)

    def test_empty_and_oversize(self):
        self.assertEqual(self.run_draft("").stdout, "")
        result = self.run_draft("🍀" * 8001, check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")
