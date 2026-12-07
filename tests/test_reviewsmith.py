import io
import json
import os
import re
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from reviewsmith import cli, polish
from reviewsmith.pitch import PitchOptions, build_pitch, featured_review
from reviewsmith.render import render_site
from reviewsmith.schema import load_business, validate

ROOT = Path(__file__).resolve().parent.parent
EXAMPLES = sorted((ROOT / "examples").glob("*.json"))


def sample():
    return json.loads((ROOT / "examples" / "cedar-loop-pool-care.json").read_text())


class SchemaTests(unittest.TestCase):
    def test_examples_are_valid(self):
        self.assertEqual(len(EXAMPLES), 3)
        for p in EXAMPLES:
            load_business(p)

    def test_missing_reviews_rejected(self):
        d = sample()
        del d["reviews"]
        self.assertTrue(any("reviews" in e for e in validate(d)))

    def test_empty_reviews_rejected(self):
        d = sample()
        d["reviews"] = []
        self.assertTrue(validate(d))

    def test_full_name_attribution_rejected(self):
        d = sample()
        d["reviews"][0]["name"] = "Jim Nelson Jr. 123 Main St"
        self.assertTrue(validate(d))

    def test_unknown_field_rejected(self):
        d = sample()
        d["secret"] = 1
        self.assertTrue(any("unknown field" in e for e in validate(d)))

    def test_bad_phone_and_color(self):
        d = sample()
        d["phone"] = "call me"
        d["brand"]["colors"]["primary"] = "blue"
        self.assertEqual(len(validate(d)), 2)

    def test_matches_jsonschema_if_installed(self):
        try:
            import jsonschema
        except ImportError:
            self.skipTest("jsonschema not installed")
        schema = json.loads((ROOT / "schema" / "business.schema.json").read_text())
        for p in EXAMPLES:
            jsonschema.validate(json.loads(p.read_text()), schema)


class RenderTests(unittest.TestCase):
    def test_every_review_is_rendered_verbatim(self):
        for p in EXAMPLES:
            d = load_business(p)
            page = render_site(d, base_dir=p.parent)
            for rv in d["reviews"]:
                self.assertIn(rv["quote"].replace("&", "&amp;").replace("'", "&#x27;").replace('"', "&quot;"), page)
                self.assertIn(rv["name"], page)

    def test_html_is_escaped(self):
        d = sample()
        d["business_name"] = "<script>alert(1)</script> Pools"
        page = render_site(d)
        self.assertNotIn("<script>alert(1)</script>", page)
        self.assertIn("&lt;script&gt;", page)

    def test_page_is_self_contained(self):
        for p in EXAMPLES:
            page = render_site(load_business(p), base_dir=p.parent)
            self.assertEqual(re.findall(r'(?:src|action)="https?://[^"]+"', page), [])
            self.assertNotIn("<link", page)
            self.assertNotIn("<script", page)

    def test_low_rating_badge_hidden(self):
        d = sample()
        d["rating"]["value"] = 3.2
        self.assertNotIn('class="badge"', render_site(d))

    def test_logo_is_embedded(self):
        d = sample()
        with tempfile.TemporaryDirectory() as tmp:
            logo = Path(tmp) / "mark.png"
            # 1x1 PNG, generated here so examples ship with no logo files
            logo.write_bytes(
                bytes.fromhex(
                    "89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c489"
                    "0000000a49444154789c63000100000500010d0a2db40000000049454e44ae426082"
                )
            )
            d["brand"]["logo"] = "mark.png"
            page = render_site(d, base_dir=Path(tmp))
        self.assertIn("data:image/png;base64,", page)


class PitchTests(unittest.TestCase):
    def test_quote_comes_from_input(self):
        for p in EXAMPLES:
            d = load_business(p)
            pitch = build_pitch(d)
            self.assertIn(featured_review(d)["quote"], [r["quote"] for r in d["reviews"]])
            self.assertIn(pitch["review_used"]["quote"], pitch["chat"])

    def test_email_has_address_and_opt_out(self):
        pitch = build_pitch(sample(), PitchOptions(mailing_address="1 Test St, Phoenix, AZ 85001"))
        self.assertIn("1 Test St, Phoenix, AZ 85001", pitch["email_body"])
        self.assertIn("do not want emails", pitch["email_body"])
        self.assertIn("STOP", pitch["sms"])


class PolishTests(unittest.TestCase):
    def test_off_without_key(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            copy, mode = polish.polish_copy(sample(), request=lambda p: self.fail("must not call API"))
        self.assertEqual(mode, "template")

    def test_uses_grok_reply_and_never_sends_reviews(self):
        seen = {}

        def fake(payload):
            seen["payload"] = json.dumps(payload)
            return {"choices": [{"message": {"content": '{"tagline": "Pool care you can count on", "hero_sub": "Serving the whole Valley"}'}}]}

        d = sample()
        d["tagline"] = None
        with mock.patch.dict(os.environ, {"XAI_API_KEY": "test-key"}):
            copy, mode = polish.polish_copy(d, request=fake)
        self.assertEqual(mode, "grok")
        self.assertEqual(copy["tagline"], "Pool care you can count on")
        for rv in d["reviews"]:
            self.assertNotIn(rv["quote"], seen["payload"])

    def test_bad_reply_falls_back(self):
        with mock.patch.dict(os.environ, {"XAI_API_KEY": "test-key"}):
            _, mode = polish.polish_copy(sample(), request=lambda p: {"choices": [{"message": {"content": "no json"}}]})
            self.assertEqual(mode, "template")
            _, mode = polish.polish_copy(sample(), request=lambda p: (_ for _ in ()).throw(OSError("offline")))
            self.assertEqual(mode, "template")


class CliTests(unittest.TestCase):
    def test_build_all_end_to_end_without_key(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, {}, clear=True):
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = cli.main(["build-all", str(ROOT / "examples"), "--out", tmp])
            self.assertEqual(rc, 0)
            for p in EXAMPLES:
                slug = json.loads(p.read_text())["slug"]
                self.assertTrue((Path(tmp) / slug / "index.html").is_file())
                self.assertTrue((Path(tmp) / slug / "pitch.md").is_file())
            manifest = json.loads((Path(tmp) / "manifest.json").read_text())
            self.assertTrue(all(m["copy_mode"] == "template" for m in manifest))

    def test_invalid_file_returns_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "bad.json"
            bad.write_text("{}")
            self.assertEqual(cli.main(["validate", str(bad)]), 2)


if __name__ == "__main__":
    unittest.main()
