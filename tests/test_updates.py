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


if __name__ == "__main__":
    unittest.main()
