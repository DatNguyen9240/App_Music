import random
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import settings
from app.director.director_agent import direct_timeline, load_manifest
from app.exporter.ass_exporter import export_split_ass
from app.main import _create_vietnamese_demo_analysis, list_presets, list_projects
from app.video.auto_cutter import _get_ffmpeg_exe, _plan_segment_durations, build_random_montage, probe_duration
from app.video.depth_compositor import DepthMaskConfig, composite_4layer_depth_video
from app.video.presets import get_preset


class TestVideoDepthAndMontage(unittest.TestCase):
    def test_export_split_ass(self) -> None:
        manifest = load_manifest(settings.registry_path)
        analysis = _create_vietnamese_demo_analysis("test_split")
        script = direct_timeline(analysis, manifest)
        with tempfile.TemporaryDirectory() as tmp:
            b_path, f_path = export_split_ass(
                script,
                Path(tmp) / "behind.ass",
                Path(tmp) / "front.ass",
            )
            b_text = b_path.read_text(encoding="utf-8")
            f_text = f_path.read_text(encoding="utf-8")
            self.assertIn("Style: BehindHero", b_text)
            self.assertIn("Style: FrontCaption", f_text)
            self.assertIn("Dialogue:", b_text)
            self.assertIn("Dialogue:", f_text)

    def test_plan_segment_durations_beat_synced(self) -> None:
        beats = [i * 0.5 for i in range(40)]
        rng = random.Random(42)
        durs = _plan_segment_durations(10.0, beats, min_clip_sec=1.0, max_clip_sec=2.5, rng=rng)
        self.assertGreaterEqual(len(durs), 4)
        self.assertAlmostEqual(sum(durs), 10.0, places=2)

    def test_build_random_montage_synthetic(self) -> None:
        ffmpeg = _get_ffmpeg_exe()
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            src_clip = tmp_dir / "src.mp4"
            subprocess.run(
                [
                    ffmpeg, "-y",
                    "-f", "lavfi", "-i", "testsrc=duration=4:size=640x360:rate=30",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p",
                    str(src_clip),
                ],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            out_montage = tmp_dir / "montage.mp4"
            build_random_montage(
                source_videos=[src_clip],
                output_path=out_montage,
                target_duration=3.0,
                min_clip_sec=0.8,
                max_clip_sec=1.5,
                width=540,
                height=960,
                fps=30,
                seed=123,
            )
            self.assertTrue(out_montage.exists())
            self.assertAlmostEqual(probe_duration(out_montage), 3.0, delta=0.3)

    def test_composite_4layer_depth_video_synthetic(self) -> None:
        ffmpeg = _get_ffmpeg_exe()
        manifest = load_manifest(settings.registry_path)
        analysis = _create_vietnamese_demo_analysis("test_depth")
        script = direct_timeline(analysis, manifest)
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            bg_vid = tmp_dir / "bg.mp4"
            subprocess.run(
                [
                    ffmpeg, "-y",
                    "-f", "lavfi", "-i", "testsrc=duration=2:size=540x960:rate=30",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p",
                    str(bg_vid),
                ],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            b_ass, f_ass = export_split_ass(script, tmp_dir / "behind.ass", tmp_dir / "front.ass")
            out_vid = tmp_dir / "out_depth.mp4"
            composite_4layer_depth_video(
                bg_video_path=bg_vid,
                output_path=out_vid,
                behind_ass_path=b_ass,
                front_ass_path=f_ass,
                fonts_dir=settings.base_dir / "frontend" / "public" / "fonts",
                config=DepthMaskConfig(feather_px=4),
                duration_sec=2.0,
            )
            self.assertTrue(out_vid.exists())
            self.assertGreater(out_vid.stat().st_size, 10000)
            self.assertAlmostEqual(probe_duration(out_vid), 2.0, delta=0.3)

    def test_presets_and_split_ass_variants(self) -> None:
        manifest = load_manifest(settings.registry_path)
        analysis = _create_vietnamese_demo_analysis("test_presets")
        script = direct_timeline(analysis, manifest)
        for preset_id in ("hiphop", "ballad", "vlog", "scenery"):
            cfg = get_preset(preset_id)
            self.assertEqual(cfg.id, preset_id)
            with tempfile.TemporaryDirectory() as tmp:
                b_path, f_path = export_split_ass(
                    script,
                    Path(tmp) / f"{preset_id}_behind.ass",
                    Path(tmp) / f"{preset_id}_front.ass",
                    preset=preset_id,
                )
                self.assertIn(cfg.behind_font, b_path.read_text(encoding="utf-8"))
                self.assertTrue(f_path.exists())
        with self.assertRaises(ValueError):
            get_preset("unknown_genre")

        presets_resp = list_presets()
        self.assertEqual(len(presets_resp["presets"]), 4)
        projects_resp = list_projects()
        self.assertIn("projects", projects_resp)

    def test_vlog_continuous_and_scenery_montage(self) -> None:
        ffmpeg = _get_ffmpeg_exe()
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            src_clip = tmp_dir / "src.mp4"
            subprocess.run(
                [
                    ffmpeg, "-y",
                    "-f", "lavfi", "-i", "testsrc=duration=4:size=640x360:rate=30",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p",
                    str(src_clip),
                ],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            vlog_out = tmp_dir / "vlog.mp4"
            build_random_montage(
                source_videos=[src_clip],
                output_path=vlog_out,
                target_duration=2.0,
                width=540,
                height=960,
                fps=30,
                keep_continuous=True,
            )
            self.assertTrue(vlog_out.exists())
            self.assertAlmostEqual(probe_duration(vlog_out), 2.0, delta=0.3)

            scenery_out = tmp_dir / "scenery.mp4"
            build_random_montage(
                source_videos=[src_clip],
                output_path=scenery_out,
                target_duration=2.0,
                min_clip_sec=0.8,
                max_clip_sec=1.2,
                width=540,
                height=960,
                fps=30,
                prefer_person=False,
            )
            self.assertTrue(scenery_out.exists())
            self.assertAlmostEqual(probe_duration(scenery_out), 2.0, delta=0.3)

    def test_visual_fx_and_vlog_pill(self) -> None:
        manifest = load_manifest(settings.registry_path)
        analysis = _create_vietnamese_demo_analysis("test_fx")
        script = direct_timeline(analysis, manifest)
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            b_path, f_path = export_split_ass(
                script,
                tmp_dir / "behind_vlog.ass",
                tmp_dir / "front_vlog.ass",
                preset="vlog",
            )
            self.assertIn("Style: FrontPill", f_path.read_text(encoding="utf-8"))
            self.assertIn("Dialogue:", b_path.read_text(encoding="utf-8"))

            ffmpeg = _get_ffmpeg_exe()
            src_clip = tmp_dir / "src_fx.mp4"
            subprocess.run(
                [
                    ffmpeg,
                    "-y",
                    "-f",
                    "lavfi",
                    "-i",
                    "testsrc=duration=4:size=360x640:rate=30",
                    "-c:v",
                    "libx264",
                    "-pix_fmt",
                    "yuv420p",
                    str(src_clip),
                ],
                check=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )

            fx_out = tmp_dir / "fx_montage.mp4"
            build_random_montage(
                source_videos=[src_clip],
                output_path=fx_out,
                target_duration=2.0,
                min_clip_sec=0.8,
                max_clip_sec=1.2,
                width=540,
                height=960,
                fps=30,
                prefer_person=False,
                color_grade="dark_moody",
                beat_flash=True,
                bass_zoom=True,
                speed_ramp=True,
            )
            self.assertTrue(fx_out.exists())
            self.assertAlmostEqual(probe_duration(fx_out), 2.0, delta=0.3)


if __name__ == "__main__":
    unittest.main()
