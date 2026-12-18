"""Tests for analyze_teslacam.py graceful handling of missing/empty directories."""
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from analyze_teslacam import analyze_teslacam, main


class AnalyzeTeslaCamTests(unittest.TestCase):
    """Verify analyze_teslacam handles missing, empty, and partial directories."""

    def test_missing_root_directory(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / "DoesNotExist"
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = analyze_teslacam(missing)
            self.assertEqual(rc, 0)
            self.assertIn("TeslaCam root not found", buf.getvalue())

    def test_missing_and_empty_subdirectories(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "SentryClips").mkdir()
            # SavedClips intentionally omitted
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = main([str(root)])
            out = buf.getvalue()
            self.assertEqual(rc, 0)
            self.assertIn("=== SentryClips (0 event.json files) ===", out)
            self.assertIn("No event.json files found.", out)
            self.assertIn("SavedClips: not found", out)

    def test_partial_subdirectories_with_valid_and_invalid_events(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            event_dir = root / "SavedClips" / "2026-01-01_12-00-00"
            event_dir.mkdir(parents=True)
            (event_dir / "event.json").write_text(
                json.dumps({"reason": "user_interaction_dashcam_icon_tapped", "camera": "0", "city": "Austin"}),
                encoding="utf-8",
            )
            bad_dir = root / "SavedClips" / "2026-01-01_12-05-00"
            bad_dir.mkdir(parents=True)
            (bad_dir / "event.json").write_text("[]", encoding="utf-8")

            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = analyze_teslacam(root)
            out = buf.getvalue()
            self.assertEqual(rc, 0)
            self.assertIn("SentryClips: not found", out)
            self.assertIn("=== SavedClips (2 event.json files) ===", out)
            self.assertIn("user_interaction_dashcam_icon_tapped", out)
            self.assertIn("parse_error:expected JSON object", out)

    def test_decrypted_clips_included_when_present(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            dec_dir = root / "DecryptedClips" / "2026-01-02_10-00-00"
            dec_dir.mkdir(parents=True)
            (dec_dir / "event.json").write_text(
                json.dumps({"reason": "sentry_aware_object_detection", "camera": "0", "city": "Dallas"}),
                encoding="utf-8",
            )

            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = analyze_teslacam(root)
            out = buf.getvalue()
            self.assertEqual(rc, 0)
            self.assertIn("=== DecryptedClips (1 event.json files) ===", out)
            self.assertIn("sentry_aware_object_detection", out)


if __name__ == "__main__":
    unittest.main()
