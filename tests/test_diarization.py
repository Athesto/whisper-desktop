import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

import app
from diarization import (
    SAMPLE_RATE,
    cluster_embeddings,
    compute_fbank,
    detect_self_introduction,
    diarize_subtitles,
    estimate_pitch_hz,
    estimate_speaker_gender,
    parse_speaker_hint,
    parse_speaker_names,
    parse_timestamp,
)


class FakeEmbedder:
    """Deterministic embedder mapping distinct sine frequencies to orthogonal vectors."""

    def __init__(self, freq_to_vector):
        self._freq_to_vector = freq_to_vector

    def embed_slice(self, waveform, sample_rate=SAMPLE_RATE):
        signal = np.asarray(waveform, dtype=np.float32)
        spectrum = np.abs(np.fft.rfft(signal))
        freqs = np.fft.rfftfreq(signal.size, d=1.0 / sample_rate)
        peak_freq = float(freqs[int(np.argmax(spectrum))]) if spectrum.size else 0.0
        closest = min(self._freq_to_vector, key=lambda freq: abs(freq - peak_freq))
        vec = np.asarray(self._freq_to_vector[closest], dtype=np.float32)
        return vec / np.linalg.norm(vec)


def make_tone_audio(segments_with_freq, total_seconds, sample_rate=SAMPLE_RATE):
    audio = np.zeros(int(total_seconds * sample_rate), dtype=np.float32)
    for start, end, freq in segments_with_freq:
        s0, s1 = int(start * sample_rate), int(end * sample_rate)
        t = np.arange(s1 - s0, dtype=np.float32) / sample_rate
        audio[s0:s1] = 0.5 * np.sin(2.0 * np.pi * freq * t)
    return audio


class DiarizationUnitTests(unittest.TestCase):
    def test_timestamp_and_hint_parsing(self):
        self.assertAlmostEqual(parse_timestamp("01:20"), 80.0)
        self.assertAlmostEqual(parse_timestamp("00:01:20.5"), 80.5)
        self.assertAlmostEqual(parse_timestamp("2m"), 120.0)
        self.assertAlmostEqual(parse_timestamp("45s"), 45.0)
        self.assertAlmostEqual(parse_timestamp("90"), 90.0)

        hint = parse_speaker_hint("1:20=Laura")
        self.assertAlmostEqual(hint.start, 80.0)
        self.assertIsNone(hint.end)
        self.assertEqual(hint.name, "Laura")

        ranged = parse_speaker_hint("1:20-1:35=Daniel")
        self.assertAlmostEqual(ranged.start, 80.0)
        self.assertAlmostEqual(ranged.end, 95.0)
        self.assertEqual(ranged.name, "Daniel")

        with self.assertRaises(ValueError):
            parse_speaker_hint("sin-igual")
        with self.assertRaises(ValueError):
            parse_speaker_hint("2:00-1:00=Laura")

    def test_name_parsing_and_pitch_gender_estimation(self):
        self.assertEqual(parse_speaker_names("Laura, Daniel; laura\nCarlos"), ("Laura", "Daniel", "Carlos"))

        male_audio = make_tone_audio([(0.0, 1.5, 115.0)], total_seconds=1.5)
        female_audio = make_tone_audio([(0.0, 1.5, 215.0)], total_seconds=1.5)
        self.assertAlmostEqual(estimate_pitch_hz(male_audio), 115.0, delta=3.0)
        self.assertAlmostEqual(estimate_pitch_hz(female_audio), 215.0, delta=3.0)
        self.assertEqual(estimate_speaker_gender(male_audio, [(0.0, 1.5)]), "male")
        self.assertEqual(estimate_speaker_gender(female_audio, [(0.0, 1.5)]), "female")

    def test_compute_fbank_shape_and_cmn(self):
        t = np.arange(SAMPLE_RATE, dtype=np.float32) / SAMPLE_RATE
        audio = 0.4 * np.sin(2.0 * np.pi * 440.0 * t)
        feats = compute_fbank(audio)
        self.assertEqual(feats.dtype, np.float32)
        self.assertEqual(feats.shape[1], 80)
        self.assertGreater(feats.shape[0], 90)
        self.assertTrue(np.all(np.isfinite(feats)))
        self.assertLess(float(np.max(np.abs(feats.mean(axis=0)))), 1e-4)

        tiny = np.zeros(50, dtype=np.float32)
        self.assertEqual(compute_fbank(tiny).shape, (1, 80))

    def test_constrained_clustering_respects_cannot_link_and_must_link(self):
        # Two very similar embeddings that would normally merge without cannot-link.
        v1 = np.array([1.0, 0.1, 0.0], dtype=np.float32)
        v2 = np.array([0.99, 0.14, 0.0], dtype=np.float32)
        v3 = np.array([0.0, 0.0, 1.0], dtype=np.float32)
        labels = cluster_embeddings([v1, v2, v3], threshold=0.42, cannot_link_pairs=[(0, 1)])
        self.assertNotEqual(labels[0], labels[1])
        self.assertEqual(len(set(labels)), 3)

        # Must-link forces dissimilar items into the same cluster.
        merged = cluster_embeddings([v1, v3], threshold=0.9, must_link_groups=[[0, 1]])
        self.assertEqual(merged[0], merged[1])

    def test_self_introduction_detection(self):
        self.assertEqual(detect_self_introduction(["Hola, soy Laura y hoy hablamos de cine."]), "Laura")
        self.assertEqual(detect_self_introduction(["Mi nombre es Daniel."]), "Daniel")
        self.assertEqual(detect_self_introduction(["Me llamo Sofía, mucho gusto."]), "Sofía")
        self.assertEqual(detect_self_introduction(["Hello, I'm Marco from Madrid."]), "Marco")
        self.assertIsNone(detect_self_introduction(["Hola, soy muy feliz de estar aquí."]))
        self.assertIsNone(detect_self_introduction(["Soy el director del proyecto."]))

    def test_diarize_subtitles_with_gender_hints_and_custom_names(self):
        embedder = FakeEmbedder({
            215.0: [1.0, 0.0, 0.0],  # female pitch
            115.0: [0.0, 1.0, 0.0],  # male pitch
            240.0: [0.0, 0.0, 1.0],  # female pitch
        })
        audio = make_tone_audio([
            (0.0, 2.0, 215.0),
            (2.5, 4.5, 115.0),
            (4.6, 4.8, 115.0),   # ultra-short segment (<0.35s)
            (5.0, 7.0, 240.0),
            (7.5, 9.5, 215.0),
        ], total_seconds=10.0)
        subtitles = [
            (0.0, 2.0, "Primera frase."),
            (2.5, 4.5, "Segunda frase."),
            (4.6, 4.8, "Sí."),
            (5.0, 7.0, "Tercera persona."),
            (7.5, 9.5, "Vuelve la primera."),
        ]

        # Generic names style selects female/male names by pitch: Andrea (F), Pedro (M), Laura (F)
        segs_names, spk_names = diarize_subtitles(
            audio, subtitles, embedder, style="names", auto_detect_names=False,
        )
        self.assertEqual([s["name"] for s in spk_names], ["Andrea", "Pedro", "Laura"])
        self.assertEqual([s["gender"] for s in spk_names], ["female", "male", "female"])
        self.assertEqual(segs_names[0][3], segs_names[4][3])
        self.assertEqual(segs_names[1][3], segs_names[2][3])

        # Generic names style with hints: Daniel at 0:03, Laura at 0:06 -> 1st female unnamed gets Andrea
        segs_hints, spk_hints = diarize_subtitles(
            audio,
            subtitles,
            embedder,
            style="names",
            hints=[{"time": "0:03", "name": "Daniel"}, {"time": "0:06", "name": "Laura"}],
            auto_detect_names=False,
        )
        self.assertEqual([s["name"] for s in spk_hints], ["Andrea", "Daniel", "Laura"])
        self.assertEqual([s["source"] for s in spk_hints], ["preset", "hint", "hint"])
        self.assertEqual(len(segs_hints), 5)

        # 0:00 hint still binds to the first spoken segment even after leading silence.
        delayed_audio = make_tone_audio([
            (6.0, 8.0, 215.0),
            (8.5, 10.5, 115.0),
        ], total_seconds=11.0)
        delayed_subs = [
            (6.0, 8.0, "Empieza después de silencio."),
            (8.5, 10.5, "Responde el segundo."),
        ]
        _, spk_delayed = diarize_subtitles(
            delayed_audio,
            delayed_subs,
            embedder,
            style="custom",
            custom_names=("Laura", "Daniel"),
            hints=[{"time": "0:00", "name": "Laura"}],
            auto_detect_names=False,
        )
        self.assertEqual([s["name"] for s in spk_delayed], ["Laura", "Daniel"])
        self.assertEqual(spk_delayed[0]["source"], "hint")

        # Custom names style with fewer names than speakers uses gender-matched generic names for extras.
        _, spk_custom = diarize_subtitles(
            audio,
            subtitles,
            embedder,
            style="custom",
            custom_names="Ana, Luis",
            auto_detect_names=False,
        )
        self.assertEqual([s["name"] for s in spk_custom], ["Ana", "Luis", "Andrea"])

        # Only 1 known speaker (Laura at 0:00) still auto-detects remaining speakers and names them by pitch.
        _, spk_single_known = diarize_subtitles(
            audio,
            subtitles,
            embedder,
            style="custom",
            num_speakers=None,
            custom_names=("Laura",),
            hints=[{"time": "0:00", "name": "Laura"}],
            auto_detect_names=False,
        )
        self.assertEqual([s["name"] for s in spk_single_known], ["Laura", "Pedro", "Andrea"])

    def test_app_srt_json_and_config_integration(self):
        subtitles = [
            (1.0, 3.0, "Hola a todos.", "spk_0"),
            (3.5, 5.5, "Gracias por venir.", "spk_1"),
        ]
        speakers = [
            {"id": "spk_0", "name": "Laura"},
            {"id": "spk_1", "name": "Daniel"},
        ]
        srt = app.format_srt(subtitles, {"spk_0": "Laura", "spk_1": "Daniel"})
        self.assertIn("Laura: Hola a todos.\n", srt)
        self.assertIn("Daniel: Gracias por venir.\n", srt)

        # Empty name omits prefix cleanly.
        srt_blank = app.format_srt(subtitles, {"spk_0": "", "spk_1": "B"})
        self.assertIn("\nHola a todos.\n", srt_blank)
        self.assertIn("\nB: Gracias por venir.\n", srt_blank)

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "clip.mp4"
            json_path = root / "clip.json"
            srt_path = root / "clip.srt"
            app.write_subtitles(json_path, source, "base", "es", subtitles, speakers=speakers)
            app.write_subtitles(srt_path, source, "base", "es", subtitles, speakers=speakers)

            data = json.loads(json_path.read_text(encoding="utf-8"))
            self.assertEqual(data["speakers"], {"spk_0": "Laura", "spk_1": "Daniel"})
            self.assertEqual(data["segments"][0]["speaker"], "Laura")
            self.assertIn("Laura: Hola a todos.", srt_path.read_text(encoding="utf-8"))

        # Unified custom speakers list derives num_speakers and optional time hints.
        cfg_custom = app.parse_diarization_config({
            "enabled": True,
            "style": "custom",
            "speakers": [
                {"name": "Laura", "time": "01:20"},
                {"name": "Laura", "time": "04:10"},
                {"name": "Daniel", "time": ""},
                {"name": "", "time": ""},
            ],
        })
        self.assertEqual(cfg_custom["custom_names"], ("Laura", "Daniel"))
        self.assertEqual(cfg_custom["num_speakers"], 2)
        self.assertEqual(len(cfg_custom["hints"]), 2)
        self.assertFalse(cfg_custom["auto_detect_names"])

        # Only 1 known custom speaker keeps num_speakers=None so additional voices are detected automatically.
        cfg_one = app.parse_diarization_config({
            "enabled": True,
            "style": "custom",
            "speakers": [{"name": "Laura", "time": "0:00"}],
        })
        self.assertEqual(cfg_one["custom_names"], ("Laura",))
        self.assertIsNone(cfg_one["num_speakers"])

        # 2+ known speakers with allow_more=True also keeps num_speakers=None.
        cfg_more = app.parse_diarization_config({
            "enabled": True,
            "style": "custom",
            "allow_more": True,
            "speakers": [{"name": "Laura", "time": "0:00"}, {"name": "Daniel", "time": "01:20"}],
        })
        self.assertIsNone(cfg_more["num_speakers"])

        # Generic style preserves explicit or auto speaker count.
        cfg_generic = app.parse_diarization_config({
            "enabled": True,
            "style": "names",
            "num_speakers": 3,
            "auto_detect_names": True,
        })
        self.assertEqual(cfg_generic["num_speakers"], 3)
        self.assertTrue(cfg_generic["auto_detect_names"])

        # Time without name in custom speakers is rejected.
        with self.assertRaises(ValueError):
            app.parse_diarization_config({
                "enabled": True,
                "style": "custom",
                "speakers": [{"name": "", "time": "01:20"}],
            })

        # Legacy CLI hints list still validates properly, and 'letters' is rejected.
        with self.assertRaises(ValueError):
            app.parse_diarization_config({
                "enabled": True,
                "style": "names",
                "hints": [{"time": "01:20", "name": ""}],
            })
        with self.assertRaises(ValueError):
            app.parse_diarization_config({"enabled": True, "style": "letters"})


if __name__ == "__main__":
    unittest.main()
