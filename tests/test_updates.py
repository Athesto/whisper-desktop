import unittest

import app


class UpdateCheckTests(unittest.TestCase):
    def test_parse_version(self):
        self.assertEqual(app.parse_version("v0.2.0"), (0, 2, 0))
        self.assertEqual(app.parse_version("1.10.3"), (1, 10, 3))
        self.assertEqual(app.parse_version("v0.2.0-rc.1"), (0, 2, 0))
        self.assertIsNone(app.parse_version("not-a-version"))

    def test_select_release_asset_per_platform(self):
        release = {
            "html_url": "https://github.com/Athesto/whisper-desktop/releases/tag/v0.2.0",
            "assets": [
                {"name": "Whisper-Desktop.exe", "browser_download_url": "https://dl/Whisper-Desktop.exe"},
                {"name": "Whisper-Desktop-macOS-arm64.dmg", "browser_download_url": "https://dl/mac-arm64.dmg"},
                {"name": "Whisper-Desktop-macOS-x86_64.dmg", "browser_download_url": "https://dl/mac-x86.dmg"},
            ],
        }
        self.assertEqual(
            app.select_release_asset(release, system="win32", machine="amd64"),
            "https://dl/Whisper-Desktop.exe",
        )
        self.assertEqual(
            app.select_release_asset(release, system="darwin", machine="arm64"),
            "https://dl/mac-arm64.dmg",
        )
        self.assertEqual(
            app.select_release_asset(release, system="linux", machine="x86_64"),
            release["html_url"],
        )

    def test_check_latest_release_detects_newer_and_ignores_older_or_errors(self):
        newer_payload = {
            "tag_name": "v0.2.0",
            "html_url": "https://github.com/Athesto/whisper-desktop/releases/tag/v0.2.0",
            "assets": [{"name": "Whisper-Desktop-macOS-arm64.dmg", "browser_download_url": "https://dl/mac.dmg"}],
        }
        result = app.check_latest_release(
            "0.1.4", fetcher=lambda _: newer_payload, system="darwin", machine="arm64",
        )
        self.assertEqual(result["version"], "0.2.0")
        self.assertEqual(result["download_url"], "https://dl/mac.dmg")

        # Same version -> None
        self.assertIsNone(app.check_latest_release("0.2.0", fetcher=lambda _: newer_payload))
        # Prerelease -> None
        self.assertIsNone(app.check_latest_release(
            "0.1.4", fetcher=lambda _: {**newer_payload, "prerelease": True},
        ))
        # Offline / network failure -> None without raising
        def failing(_):
            raise OSError("offline")
        self.assertIsNone(app.check_latest_release("0.1.4", fetcher=failing))

    def test_ui_language_switching(self):
        desktop = app.Desktop(None)
        self.assertEqual(desktop.status()["message"], app.ui_text("es", "idle"))
        en_status = desktop.set_ui_language("en")
        self.assertEqual(en_status["message"], "Select video or audio files.")
        es_status = desktop.set_ui_language("es")
        self.assertEqual(es_status["message"], "Selecciona archivos de video o audio.")

    def test_vocabulary_parsing_hints_and_replacements(self):
        cfg = app.parse_vocabulary_config({
            "enabled": True,
            "terms": "GitHub Actions, PyAV\nGitHub actions",
            "replacements": [
                {"wrong": "rilis", "right": "release"},
                {"wrong": "rilis proses", "right": "release process"},
                {"wrong": "", "right": ""},
            ],
        })
        self.assertEqual(cfg["terms"], ("GitHub Actions", "PyAV"))
        self.assertEqual(cfg["replacements"], (("rilis", "release"), ("rilis proses", "release process")))

        hotwords, prompt = app.build_whisper_hints(cfg)
        self.assertEqual(hotwords, "GitHub Actions, PyAV, release, release process")
        self.assertEqual(prompt, hotwords)

        # Longest match wins ("rilis proses" before "rilis") and word boundaries prevent partial word corruption.
        subtitles = [
            (0.0, 3.0, "Hoy revisamos el Rilis Proses y el próximo rilis.", "spk_0"),
            (3.5, 5.0, "Esto no debería tocar abrilisimo.", "spk_1"),
        ]
        corrected = app.apply_replacements(subtitles, cfg["replacements"])
        self.assertEqual(corrected[0][2], "Hoy revisamos el release process y el próximo release.")
        self.assertEqual(corrected[0][3], "spk_0")
        self.assertEqual(corrected[1][2], "Esto no debería tocar abrilisimo.")

        # CLI format validation
        cli_cfg = app.parse_vocabulary_config({
            "enabled": True,
            "replacements": ["rilis=release process"],
        })
        self.assertEqual(cli_cfg["replacements"], (("rilis", "release process"),))
        with self.assertRaises(ValueError):
            app.parse_vocabulary_config({"enabled": True, "replacements": [{"wrong": "rilis", "right": ""}]})

    def test_vocabulary_text_and_aws_transcribe_table(self):
        sample = """
# Comentario ignorado
"GitHub Actions", PyAV
Whisper Desktop
rilis = release process
yitjab -> GitHub
kuvernetes\tKubernetes
"""
        terms, replacements = app.parse_vocabulary_text(sample)
        self.assertEqual(terms, ("GitHub Actions", "PyAV", "Whisper Desktop"))
        self.assertEqual(
            replacements,
            (("rilis", "release process"), ("yitjab", "GitHub"), ("kuvernetes", "Kubernetes")),
        )

        aws_tsv = (
            "Phrase\tSoundsLike\tIPA\tDisplayAs\n"
            "Los-Angeles\t\t\t\n"
            "Dynamo-D.B.\t\t\tDynamoDB\n"
            "rilis\t\t\trelease process\n"
        )
        aws_terms, aws_repls = app.parse_vocabulary_text(aws_tsv)
        self.assertEqual(aws_terms, ("Los Angeles",))
        self.assertEqual(aws_repls, (("Dynamo D.B.", "DynamoDB"), ("rilis", "release process")))
        aws_hotwords, _ = app.build_whisper_hints({"terms": aws_terms, "replacements": aws_repls})
        self.assertEqual(aws_hotwords, "Los Angeles, DynamoDB, release process")

    def test_desktop_live_replacement_updates(self):
        desktop = app.Desktop(None)
        desktop._raw_subtitles = [(0.0, 2.0, "El rilis sale hoy.", "spk_0")]
        desktop._subtitles = list(desktop._raw_subtitles)
        desktop._speakers = [{"id": "spk_0", "name": "Laura", "sample": "El rilis sale hoy."}]
        desktop._state = {"phase": "done", "message": "ok", "progress": 100}

        self.assertTrue(desktop.update_vocabulary("rilis = release process"))
        self.assertEqual(desktop._subtitles[0][2], "El release process sale hoy.")
        self.assertEqual(desktop._speakers[0]["sample"], "El release process sale hoy.")

    def test_cancel_transcription(self):
        class FakeWindow:
            def __init__(self, answer):
                self.answer = answer
                self.calls = []

            def create_confirmation_dialog(self, title, body):
                self.calls.append((title, body))
                return self.answer

        desktop = app.Desktop(None)
        self.assertFalse(desktop.cancel())
        desktop._state = {"phase": "running", "message": "Transcribiendo…", "progress": 20}

        # Declining confirmation keeps transcription running.
        desktop._window = FakeWindow(False)
        self.assertFalse(desktop.cancel(confirm=True))
        self.assertFalse(desktop._cancel_event.is_set())
        self.assertEqual(len(desktop._window.calls), 1)

        # Accepting confirmation triggers cancel event.
        desktop._window = FakeWindow(True)
        self.assertTrue(desktop.cancel(confirm=True))
        self.assertTrue(desktop._cancel_event.is_set())
        self.assertEqual(desktop.status()["message"], app.ui_text("es", "canceling"))

        class DummySeg:
            start, end, text = 0.0, 1.0, "Hola"

        class DummyInfo:
            duration = 10.0
            language = "es"

        class DummyModel:
            def transcribe(self, *_args, **_kwargs):
                return iter([DummySeg(), DummySeg()]), DummyInfo()

        with self.assertRaises(app.TranscriptionCancelled):
            app.read_segments(
                DummyModel(), "fake.mp4", "es", lambda *_: None,
                is_cancelled=lambda: True,
            )


if __name__ == "__main__":
    unittest.main()
