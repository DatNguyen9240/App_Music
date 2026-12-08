import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import settings
from app.director.director_agent import direct_timeline, load_manifest
from app.director.style_lock_guard import StyleLockViolation, enforce_style_lock
from app.exporter.ass_exporter import export_to_ass
from app.main import _create_vietnamese_demo_analysis


class TestMvpPipeline(unittest.TestCase):
    def test_manifest_and_director_style_lock(self) -> None:
        manifest = load_manifest(settings.registry_path)
        analysis = _create_vietnamese_demo_analysis("test_proj")
        script = direct_timeline(analysis, manifest)

        all_words = [w for s in script.sections for ln in s.lines for w in ln.words]
        special = [w for w in all_words if w.emphasis == 3 or w.use_secondary_font or w.word_painting_preset != "none"]
        self.assertLessEqual(len(special), max(1, int(len(all_words) * 0.15)))

        # Verify invalid style pack raises StyleLockViolation
        bad_script = script.model_copy(deep=True)
        bad_script.global_style.style_pack_id = "non_existent_pack"
        with self.assertRaises(StyleLockViolation):
            enforce_style_lock(bad_script, manifest)

    def test_ass_export(self) -> None:
        manifest = load_manifest(settings.registry_path)
        analysis = _create_vietnamese_demo_analysis("test_ass")
        script = direct_timeline(analysis, manifest)
        with tempfile.TemporaryDirectory() as tmp:
            out = export_to_ass(script, Path(tmp) / "out.ass")
            content = out.read_text(encoding="utf-8")
            self.assertIn("[V4+ Styles]", content)
            self.assertIn("Dialogue:", content)
            self.assertIn("{\\k", content)


if __name__ == "__main__":
    unittest.main()
