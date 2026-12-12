import io
import json
import os
import re
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from reviewsmith import assist, cli, grok, polish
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


class AssistTests(unittest.TestCase):
    def test_good_reply_passes(self):
        d = sample()
        out = assist.validate(d, {"opener": "Customers appreciate how reliably you keep pools clear", "themes": [{"label": "Reliable Tuesday visits", "review_index": 0}]})
        self.assertTrue(out["opener"].endswith("."))
        self.assertEqual(out["themes"][0]["review_index"], 0)

    def test_bad_openers_rejected(self):
        d = sample()
        for bad in ["Voted best pool crew in town", "You have 20 happy customers", 'They said "wow" about you',
                    "Licensed and insured pros", "So glad you exist!", "<b>hi</b>", "x" * 300, ""]:
            self.assertIsNone(assist.validate(d, {"opener": bad, "themes": []}), bad)

    def test_ungrounded_or_out_of_range_themes_dropped(self):
        d = sample()
        out = assist.validate(d, {"opener": "Customers like your reliable weekly service", "themes": [
            {"label": "Lightning fast refunds", "review_index": 0},   # not in the cited review
            {"label": "Reliable Tuesday visits", "review_index": 99},  # no such review
            {"label": "Clear water", "review_index": 0},               # ok
            {"label": "Clear summers", "review_index": 0},             # duplicate review index
        ]})
        self.assertEqual([t["label"] for t in out["themes"]], ["Clear water"])

    def test_payload_numbers_reviews_and_asks_for_schema(self):
        d = sample()
        payload = assist.build_payload(d)
        text = payload["messages"][0]["content"]
        self.assertIn(d["reviews"][0]["quote"], text)
        self.assertEqual(payload["response_format"]["type"], "json_schema")
        self.assertNotIn(d["phone"], text)

    def test_polish_rejects_unsupported_claims(self):
        d = sample()
        d["tagline"] = None
        self.assertIsNone(polish.validate(d, {"tagline": "Professional pool care", "hero_sub": "Serving the area"}))
        self.assertIsNone(polish.validate(d, {"tagline": "Pool care", "hero_sub": "Serving homes and businesses"}))
        self.assertIsNotNone(polish.validate(d, {"tagline": "Pool care in town", "hero_sub": "Serving the creek side"}))


class GrokReplayTests(unittest.TestCase):
    SAMPLES = ROOT / "examples" / "grok-samples"

    def test_saved_samples_are_labeled_and_match_inputs(self):
        for p in EXAMPLES:
            data = json.loads(p.read_text())
            doc = grok.Samples(self.SAMPLES).load(data)
            self.assertIsNotNone(doc, f"stale or missing sample for {p.name}")
            self.assertTrue(doc["sample_output"] and doc["fictional_business"])
            self.assertTrue(doc["notice"].startswith("SAMPLE OUTPUT"))
            self.assertNotIn("sk-", json.dumps(doc))
            self.assertIsNotNone(assist.validate(data, doc["calls"]["pitch_assist"]["reply"]))
            for call in doc["calls"].values():
                self.assertGreater(call["usage"]["prompt_tokens"], 0)

    def test_stale_sample_is_ignored(self):
        data = sample()
        data["business_name"] = "Changed Name"
        self.assertIsNone(grok.Samples(self.SAMPLES).load(data))

    def test_replay_needs_no_key_and_no_network(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, {}, clear=True), \
                mock.patch("reviewsmith.grok.request", side_effect=AssertionError("network used")):
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = cli.main(["build-all", str(ROOT / "examples"), "--out", tmp, "--replay-grok", str(self.SAMPLES)])
            self.assertEqual(rc, 0)
            self.assertIn("no API calls", buf.getvalue())
            manifest = json.loads((Path(tmp) / "manifest.json").read_text())
            self.assertTrue(all(m["copy_mode"] == "grok-sample" and m["pitch_mode"] == "grok-sample" for m in manifest))
            page = (Path(tmp) / "cedar-loop-pool-care" / "index.html").read_text()
            self.assertIn("saved sample output", page)
            self.assertIn('class="themes"', page)

    def test_reviews_stay_verbatim_when_grok_is_used(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, {}, clear=True):
            with redirect_stdout(io.StringIO()):
                cli.main(["build", str(EXAMPLES[0]), "--out", tmp, "--replay-grok", str(self.SAMPLES)])
            data = json.loads(EXAMPLES[0].read_text())
            page = (Path(tmp) / data["slug"] / "index.html").read_text()
            import html as _h
            for rv in data["reviews"]:
                self.assertIn(_h.escape(rv["quote"]), page)

    def test_live_run_records_usage_and_saves_samples(self):
        calls = []

        def fake(payload):
            calls.append(payload)
            if "opener" in payload["messages"][0]["content"]:
                body = '{"opener": "Customers like your steady weekly service", "themes": [{"label": "Weekly service", "review_index": 0}]}'
            else:
                body = '{"tagline": "Pool care in town", "hero_sub": "Serving the creek side"}'
            return {"model": "m", "choices": [{"message": {"content": body}}],
                    "usage": {"prompt_tokens": 100, "completion_tokens": 20, "cost_in_usd_ticks": 5_000_000}}

        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, {"XAI_API_KEY": "test-key"}), \
                mock.patch("reviewsmith.grok.request", fake):
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = cli.main(["build", str(EXAMPLES[0]), "--out", tmp, "--grok-pitch", "--save-grok", str(Path(tmp) / "s")])
            self.assertEqual(rc, 0)
            self.assertIn("2 API call(s), 200 prompt + 40 completion tokens, $0.0010", buf.getvalue())
            saved = json.loads(next((Path(tmp) / "s").glob("*.json")).read_text())
            self.assertEqual(set(saved["calls"]), {"copy", "pitch_assist"})
            self.assertNotIn("test-key", json.dumps(saved))


if __name__ == "__main__":
    unittest.main()
