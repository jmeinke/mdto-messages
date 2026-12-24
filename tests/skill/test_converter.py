"""Contract tests against an extracted skill release, using only its Python files."""

import json
import os
from pathlib import Path
import subprocess
import sys
import unittest


RUNNER = Path(os.environ["MDTO_SKILL_DIR"]).resolve() / "scripts" / "convert.py"


class SkillTest(unittest.TestCase):
    def run_draft(self, source, *args, target="whatsapp", lang="de", check=True, preference="1"):
        env = os.environ.copy()
        if preference is None:
            env.pop("MDTO_ATTRIBUTION", None)
        else:
            env["MDTO_ATTRIBUTION"] = preference
        return subprocess.run(
            [sys.executable, "-I", "-S", str(RUNNER), "--target", target, "--lang", lang, *args],
            env=env, input=source, capture_output=True, encoding="utf-8", check=check, timeout=10,
        )

    def test_telegram_math(self):
        message = r"$$A = 2\pi \int_{1}^{\infty} \frac{1}{x} \sqrt{1 + \frac{1}{x^4}} \, dx$$"
        self.assertEqual(self.run_draft(message, "--no-attribution", target="telegram").stdout,
                         "A = 2π ∫[1, ∞] (1/x) √(1 + (1/x⁴)) dx")
        raw = r"$\sqrt{\unknown{x}}$"
        self.assertEqual(self.run_draft(raw, "--no-attribution", target="telegram").stdout, raw)

    def test_persistent_attribution(self):
        off = self.run_draft("Hei", lang="fi", preference="0")
        self.assertEqual(off.stdout, "Hei")
        self.assertEqual(self.run_draft("Hei", "--attribution-text", "Muotoiltu:", lang="fi", preference="0").stdout, "Hei")
        self.assertEqual(self.run_draft("Hi", "--no-attribution", preference="1").stdout, "Hi")
        self.assertEqual(self.run_draft("[Author](https://example.org)", "--format", "html", target="teams", preference="0").stdout,
                         '<p><a href="https://example.org">Author</a></p>')
        expected = "Hi" if os.environ.get("MDTO_SKILL_EXPECT_ATTRIBUTION") == "0" else "Hi\n\n_Formatiert mit dem Skill: mdtochat[.]com/de/skill_"
        self.assertEqual(self.run_draft("Hi", preference=None).stdout, expected)

    def test_authorship_and_repeated_credit(self):
        credit = "KI-generiert · Skill: mdtochat[.]com/de/skill"
        signed = self.run_draft("Hallo", "--provenance", "ai").stdout
        self.assertEqual(signed, "Hallo\n\n_" + credit + "_")
        self.assertEqual(self.run_draft(signed, "--provenance", "ai").stdout, signed)
        self.assertEqual(self.run_draft(signed).stdout, signed)
        self.assertEqual(self.run_draft(signed, "--no-attribution").stdout, signed)
        for args in ([], ["--provenance", "human"], ["--provenance", "unknown"]):
            self.assertEqual(self.run_draft("Hallo", *args).stdout, "Hallo\n\n_Formatiert mit dem Skill: mdtochat[.]com/de/skill_")
        self.assertEqual(self.run_draft("Hallo", "--no-attribution").stdout, "Hallo")

    def test_credit_matches_target_emphasis_and_survives_reconversion(self):
        credit = "KI-generiert · Skill: mdtochat[.]com/de/skill"
        for target, marker in {
            "whatsapp": "_", "google-chat": "_", "threema": "_", "viber": "_",
            "discord": "_", "telegram": "__", "slack": "", "teams": "", "signal": "",
        }.items():
            with self.subTest(target=target):
                result = self.run_draft("Hallo", "--provenance", "ai", target=target).stdout
                self.assertEqual(result, f"Hallo\n\n{marker}{credit}{marker}")
                self.assertEqual(self.run_draft(result, target=target).stdout, result)
                self.assertEqual(self.run_draft(result, "--no-attribution", target=target).stdout, result)
                self.assertEqual(self.run_draft(result, target="signal").stdout, "Hallo\n\n" + credit)

    def test_promote_only_a_standalone_credit(self):
        neutral = "Formatiert mit dem Skill: mdtochat[.]com/de/skill"
        signed = "KI-generiert · Skill: mdtochat[.]com/de/skill"
        source = "Ich zitiere: " + neutral + "\n\n" + neutral
        expected = "Ich zitiere: " + neutral + "\n\n_" + signed + "_"
        self.assertEqual(self.run_draft(source, "--provenance", "ai").stdout, expected)
        for target in ("slack", "teams"):
            output = self.run_draft(source, "--format", "html", "--provenance", "ai", target=target).stdout
            self.assertIn("<small><em>" + signed + "</em></small>", output)
            self.assertEqual(output.count(neutral), 1)
        source = "Ein Motto:\n\n```\nvorher\n\n" + neutral
        output = self.run_draft(source, "--provenance", "ai").stdout
        self.assertIn("vorher\n\n" + neutral, output)

    def test_messenger_targets_and_callout_spacing(self):
        targets = ("whatsapp", "google-chat", "telegram", "slack", "discord",
                   "teams", "signal", "threema", "viber")
        for target in targets:
            with self.subTest(target=target):
                output = self.run_draft("**Hallo**", "--no-attribution", target=target).stdout
                self.assertIn("Hallo", output)
        for target in ("slack", "teams"):
            result = self.run_draft("> [!TIP]\n> **Bring a coat**", "--no-attribution",
                                    "--format", "html", target=target, lang="en")
            self.assertEqual(result.stdout, "<blockquote><p>Tip: <strong>Bring a coat</strong></p></blockquote>")

    def test_tip_label_in_message_language(self):
        profiles = Path(__file__).resolve().parents[2] / "spec/profiles.json"
        example = next(p for p in json.loads(profiles.read_text(encoding="utf-8"))
                       if p["name"] == "WhatsApp AI draft renders the full German 37-percent rule example")
        expected = example["text"].replace("Tip:", "Tipp:", 1)
        self.assertIn("Tipp: *Die Faustregel", expected)
        self.assertEqual(self.run_draft(example["input"], "--no-attribution", lang="de-AT").stdout, expected)
        source = "> [!TIP]\n> **Next**\n\nLiteral Tip: and `[!TIP]`"
        for lang, label in (("en-US", "Tip:"), ("de_DE", "Tipp:")):
            output = self.run_draft(source, "--format", "html", target="teams", lang=lang).stdout
            self.assertIn(f"{label} <strong>Next</strong>", output)
            self.assertIn("Literal Tip: and <code>[!TIP]</code>", output)

    def test_bom_and_locale_variants(self):
        output = self.run_draft("\ufeff# Titel", "--provenance", "ai", lang="de_DE").stdout
        self.assertEqual(output, "*Titel*\n\n_KI-generiert · Skill: mdtochat[.]com/de/skill_")
        for lang in ("zh-Hant", "zh_TW", "zh-HK", "zh-MO", "zh-Hant-CN"):
            with self.subTest(lang=lang):
                self.assertIn("由 AI 產生", self.run_draft("你好", "--provenance", "ai", lang=lang).stdout)
        self.assertIn("由 AI 生成", self.run_draft("你好", "--provenance", "ai", lang="zh-Hans-TW").stdout)

    def test_localization(self):
        result = self.run_draft("Olá", "--provenance", "ai", lang="pt-BR")
        self.assertEqual(result.stdout, "Olá\n\n_Gerado por IA · Skill: mdtochat[.]com/pt-br/skill_")
        result = self.run_draft("Hei", lang="fi", check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")
        result = self.run_draft("Hei", "--attribution-text", "Muotoiltu taidolla:", lang="fi")
        self.assertEqual(result.stdout, "Hei\n\n_Muotoiltu taidolla: mdtochat[.]com/skill_")

    def test_guide_routes_and_plain_text_address(self):
        for lang, guide in {
            "en-GB": "/skill", "de-CH": "/de/skill", "es-MX": "/es/skill", "fr-CA": "/fr/skill",
            "gsw-CH": "/gsw/skill", "id": "/id/skill", "it": "/it/skill", "pl": "/pl/skill",
            "pt_BR": "/pt-br/skill", "uk": "/uk/skill", "ar": "/skill", "hi": "/skill",
            "tr": "/skill", "zh": "/skill", "zh-TW": "/skill",
        }.items():
            with self.subTest(lang=lang):
                last = self.run_draft("Test", lang=lang).stdout.splitlines()[-1]
                self.assertTrue(last.endswith("mdtochat[.]com" + guide + "_"), last)
                self.assertNotIn("mdtochat.com", last)
        for target in ("slack", "teams"):
            output = self.run_draft("[Docs](https://example.org)", "--format", "html", target=target).stdout
            self.assertIn('href="https://example.org"', output)
            self.assertIn("<small><em>Formatiert mit dem Skill: mdtochat[.]com/de/skill</em></small>", output)
            self.assertEqual(output.count("<a "), 1)

    def test_rich_output_escapes_custom_credit(self):
        for target in ("slack", "teams"):
            with self.subTest(target=target):
                result = self.run_draft("**Hallo**", "--format", "html", "--attribution-text",
                                        "Credits <x> & du", target=target)
                self.assertIn("<strong>Hallo</strong>", result.stdout)
                self.assertIn("<small><em>Credits &lt;x&gt; &amp; du mdtochat[.]com/de/skill</em></small>", result.stdout)
        self.assertNotEqual(self.run_draft("Hi", "--format", "html", check=False).returncode, 0)

    def test_custom_credits_cannot_add_a_url(self):
        for args in (
            ["--attribution-text", "Format: https://example.org"],
            ["--attribution-text", "Format: person@example"],
        ):
            result = self.run_draft("Hi", *args, check=False)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(result.stdout, "")

    def test_empty_and_oversize(self):
        self.assertEqual(self.run_draft("").stdout, "")
        result = self.run_draft("🍀" * 8001, check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")
