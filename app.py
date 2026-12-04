import argparse
import json
import platform
import re
import ssl
import sys
import tomllib
import urllib.error
import urllib.request
import webbrowser
from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import Event, Lock, Thread

from diarization import (
    SPEAKER_STYLES,
    SpeakerEmbedder,
    diarize_subtitles,
    parse_speaker_hint,
    parse_speaker_names,
)


MODELS = ("tiny", "base", "small")
LANGUAGES = ("auto", "es", "en", "pt", "fr")
FORMATS = {"srt": ("srt",), "json": ("json",), "both": ("srt", "json")}
RELEASE_API_URL = "https://api.github.com/repos/Athesto/whisper-desktop/releases/latest"
RELEASE_PAGE_URL = "https://github.com/Athesto/whisper-desktop/releases/latest"
_SEMVER = re.compile(r"^v?(\d+)\.(\d+)\.(\d+)(?:[-+].*)?$")

# Dimensiones fijas de la ventana (puedes ajustarlas manualmente aquí)
WINDOW_WIDTH = 680
WINDOW_WIDTH_SIDEBAR = 980
WINDOW_HEIGHT = 560

UI_MESSAGES = {
    "es": {
        "idle": "Selecciona archivos de video o audio.",
        "ready": "Listo para transcribir.",
        "file_filter_media": "Video y audio (*.mp4;*.mkv;*.mov;*.avi;*.webm;*.m4v;*.wmv;*.mpeg;*.mpg;*.ts;*.mp3;*.m4a;*.wav;*.flac;*.aac;*.ogg;*.opus;*.wma)",
        "file_filter_all": "Todos los archivos (*.*)",
        "file_filter_srt": "Subtítulos SRT (*.srt)",
        "file_filter_vocab": "Vocabulario (*.txt;*.tsv;*.csv)",
        "vocab_too_large": "El archivo de vocabulario supera el límite de 256 KB.",
        "vocab_read_error": "No se pudo leer el archivo de vocabulario. {error}",
        "invalid_model_lang": "Modelo o idioma inválido.",
        "metal_unavailable": "Metal no está disponible en este equipo.",
        "invalid_format": "Formato de salida inválido.",
        "loading_whisper": "Cargando modelo de Whisper…",
        "loading_embedder": "Cargando modelo de identificación de voces…",
        "analyzing": "Analizando el audio…",
        "transcribing": "Transcribiendo · {count} segmentos",
        "diarizing": "Identificando interlocutores · {done}/{total}",
        "done": "{count} segmentos{speaker_note} · Idioma: {language}",
        "speaker_note_one": " · 1 interlocutor",
        "speaker_note_many": " · {count} interlocutores",
        "empty": "Whisper no detectó voz en el archivo.",
        "transcribe_error": "No se pudo transcribir. {error}",
        "metal_retry": " Desmarca el uso de Metal para reintentar con CPU.",
        "batch_label": "{index} de {total} · {name}",
        "batch_transcribing": "{label} · {count} segmentos",
        "batch_diarizing": "{label} · interlocutores {done}/{total}",
        "batch_no_voice": "Sin voz detectada",
        "batch_saved_prefix": "Guardado: {saved}. ",
        "batch_done": "Lote terminado · {exported} exportados · {skipped} sin voz · {failed} con error",
        "batch_metal_retry": ". Puedes seleccionar los archivos fallidos y reintentar con CPU.",
        "save_no_name": "Elige un nombre de archivo para guardar los subtítulos.",
        "replace_title": "Reemplazar archivo",
        "replace_body": "¿Quieres reemplazar {name}?",
        "save_error": "No se pudo guardar el archivo. {error}",
        "canceling": "Cancelando…",
        "cancel_confirm_title": "Cancelar transcripción",
        "cancel_confirm_body": "¿Seguro que quieres cancelar la transcripción en curso?",
        "cancelled": "Transcripción cancelada.",
        "batch_cancelled": "Lote cancelado · {exported} de {total} exportados",
    },
    "en": {
        "idle": "Select video or audio files.",
        "ready": "Ready to transcribe.",
        "file_filter_media": "Video and audio (*.mp4;*.mkv;*.mov;*.avi;*.webm;*.m4v;*.wmv;*.mpeg;*.mpg;*.ts;*.mp3;*.m4a;*.wav;*.flac;*.aac;*.ogg;*.opus;*.wma)",
        "file_filter_all": "All files (*.*)",
        "file_filter_srt": "SRT Subtitles (*.srt)",
        "file_filter_vocab": "Vocabulary (*.txt;*.tsv;*.csv)",
        "vocab_too_large": "Vocabulary file exceeds the 256 KB limit.",
        "vocab_read_error": "Could not read vocabulary file. {error}",
        "invalid_model_lang": "Invalid model or language.",
        "metal_unavailable": "Metal is not available on this device.",
        "invalid_format": "Invalid output format.",
        "loading_whisper": "Loading Whisper model…",
        "loading_embedder": "Loading speaker identification model…",
        "analyzing": "Analyzing audio…",
        "transcribing": "Transcribing · {count} segments",
        "diarizing": "Identifying speakers · {done}/{total}",
        "done": "{count} segments{speaker_note} · Language: {language}",
        "speaker_note_one": " · 1 speaker",
        "speaker_note_many": " · {count} speakers",
        "empty": "Whisper did not detect speech in this file.",
        "transcribe_error": "Could not transcribe. {error}",
        "metal_retry": " Uncheck Metal GPU to retry on CPU.",
        "batch_label": "{index} of {total} · {name}",
        "batch_transcribing": "{label} · {count} segments",
        "batch_diarizing": "{label} · speakers {done}/{total}",
        "batch_no_voice": "No speech detected",
        "batch_saved_prefix": "Saved: {saved}. ",
        "batch_done": "Batch complete · {exported} exported · {skipped} no speech · {failed} failed",
        "batch_metal_retry": ". You can select the failed files and retry on CPU.",
        "save_no_name": "Choose a file name to save the subtitles.",
        "replace_title": "Replace file",
        "replace_body": "Do you want to replace {name}?",
        "save_error": "Could not save the file. {error}",
        "canceling": "Canceling…",
        "cancel_confirm_title": "Cancel transcription",
        "cancel_confirm_body": "Are you sure you want to cancel the current transcription?",
        "cancelled": "Transcription canceled.",
        "batch_cancelled": "Batch canceled · {exported} of {total} exported",
    },
}


class TranscriptionCancelled(Exception):
    pass


def ui_text(lang, key, **kwargs):
    table = UI_MESSAGES.get(lang, UI_MESSAGES["es"])
    return table[key].format(**kwargs)


def parse_version(text):
    match = _SEMVER.match(str(text or "").strip())
    if not match:
        return None
    return tuple(int(part) for part in match.groups())


def select_release_asset(release, *, system=None, machine=None):
    target_system = system or sys.platform
    target_machine = (machine or platform.machine() or "").lower()
    assets = release.get("assets") or ()

    if target_system == "win32":
        for asset in assets:
            name = str(asset.get("name", "")).lower()
            if name.endswith(".exe") and asset.get("browser_download_url"):
                return asset["browser_download_url"]
    elif target_system == "darwin":
        dmgs = [
            asset for asset in assets
            if str(asset.get("name", "")).lower().endswith(".dmg") and asset.get("browser_download_url")
        ]
        for asset in dmgs:
            if target_machine and target_machine in str(asset.get("name", "")).lower():
                return asset["browser_download_url"]
        if dmgs:
            return dmgs[0]["browser_download_url"]

    return release.get("html_url") or RELEASE_PAGE_URL


def _ssl_context():
    try:
        import truststore

        return truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    except Exception:
        return ssl.create_default_context()


def check_latest_release(current_version, *, fetcher=None, timeout=5.0, system=None, machine=None):
    current = parse_version(current_version)
    if current is None:
        return None
    try:
        if fetcher is not None:
            release = fetcher(RELEASE_API_URL)
        else:
            request = urllib.request.Request(
                RELEASE_API_URL,
                headers={
                    "Accept": "application/vnd.github+json",
                    "User-Agent": f"whisper-desktop/{current_version}",
                },
            )
            with urllib.request.urlopen(request, timeout=timeout, context=_ssl_context()) as response:
                release = json.loads(response.read().decode("utf-8"))
    except (OSError, ValueError, urllib.error.URLError):
        return None

    if not isinstance(release, dict) or release.get("draft") or release.get("prerelease"):
        return None
    tag = str(release.get("tag_name", "")).strip()
    latest = parse_version(tag)
    if latest is None or latest <= current:
        return None
    return {
        "version": tag.lstrip("v"),
        "url": release.get("html_url") or RELEASE_PAGE_URL,
        "download_url": select_release_asset(release, system=system, machine=machine),
    }



def timestamp(seconds):
    milliseconds = max(0, round(seconds * 1000))
    seconds, milliseconds = divmod(milliseconds, 1000)
    minutes, seconds = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours:02}:{minutes:02}:{seconds:02},{milliseconds:03}"


def _strip_quotes(value):
    cleaned = " ".join(str(value).split())
    if len(cleaned) >= 2 and cleaned[0] == cleaned[-1] and cleaned[0] in ('"', "'"):
        return cleaned[1:-1].strip()
    return cleaned


def parse_vocabulary_text(text):
    """Parse plain term lists, replacement rules (=, ->, Tab), and AWS Transcribe TSV tables."""
    if not text:
        return (), ()

    terms = []
    seen_terms = set()
    replacements = []
    seen_wrong = set()

    def add_term(value):
        cleaned = _strip_quotes(value)
        if cleaned and cleaned.lower() not in seen_terms:
            terms.append(cleaned)
            seen_terms.add(cleaned.lower())

    def add_replacement(wrong_raw, right_raw):
        wrong = _strip_quotes(wrong_raw)
        right = _strip_quotes(right_raw)
        if not wrong or not right:
            return
        key = wrong.lower()
        if key not in seen_wrong:
            replacements.append((wrong, right))
            seen_wrong.add(key)

    aws_columns = None
    for raw_line in str(text).splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue

        # Detect AWS Transcribe table header (Phrase\tSoundsLike\tIPA\tDisplayAs or Phrase\tDisplayAs)
        if aws_columns is not None or "\t" in raw_line:
            cols = [col.strip() for col in raw_line.rstrip("\r\n").split("\t")]
            lower_cols = [col.lower() for col in cols]
            if aws_columns is None and lower_cols and lower_cols[0] == "phrase" and (
                "displayas" in lower_cols or "soundslike" in lower_cols or "ipa" in lower_cols
            ):
                aws_columns = {name: idx for idx, name in enumerate(lower_cols)}
                continue

            if aws_columns is not None:
                phrase_raw = cols[aws_columns.get("phrase", 0)] if cols else ""
                display_idx = aws_columns.get("displayas")
                display_raw = cols[display_idx] if (display_idx is not None and display_idx < len(cols)) else ""
                phrase = _strip_quotes(phrase_raw).replace("-", " ")
                display = _strip_quotes(display_raw)
                if phrase and display and phrase.lower() != display.lower():
                    add_replacement(phrase, display)
                elif display:
                    add_term(display)
                elif phrase:
                    add_term(phrase)
                continue

            non_empty = [col for col in cols if col]
            if len(non_empty) >= 2:
                add_replacement(non_empty[0], non_empty[-1])
            elif len(non_empty) == 1:
                add_term(non_empty[0])
            continue

        matched_sep = None
        for sep in ("->", "=>", "="):
            if sep in line:
                matched_sep = sep
                break
        if matched_sep is not None:
            left, right = line.split(matched_sep, 1)
            left_clean = _strip_quotes(left)
            right_clean = _strip_quotes(right)
            if left_clean and right_clean:
                add_replacement(left_clean, right_clean)
            elif left_clean or right_clean:
                add_term(left_clean or right_clean)
            continue

        for item in re.split(r"[,;]+", line):
            add_term(item)

    return tuple(terms), tuple(replacements)


def parse_vocabulary_config(raw):
    if not raw:
        return None
    if isinstance(raw, str):
        terms, replacements = parse_vocabulary_text(raw)
        return {"terms": terms, "replacements": replacements} if (terms or replacements) else None

    if raw.get("enabled") is False:
        return None

    terms = []
    seen_terms = set()
    replacements = []
    seen_wrong = set()

    def merge(extra_terms, extra_replacements):
        for term in extra_terms:
            if term.lower() not in seen_terms:
                terms.append(term)
                seen_terms.add(term.lower())
        for wrong, right in extra_replacements:
            if wrong.lower() not in seen_wrong:
                replacements.append((wrong, right))
                seen_wrong.add(wrong.lower())

    if raw.get("text"):
        merge(*parse_vocabulary_text(raw["text"]))

    raw_terms = raw.get("terms", "")
    if isinstance(raw_terms, str) and raw_terms.strip():
        merge(*parse_vocabulary_text(raw_terms))
    elif raw_terms and not isinstance(raw_terms, str):
        for item in raw_terms:
            cleaned = _strip_quotes(item)
            if cleaned and cleaned.lower() not in seen_terms:
                terms.append(cleaned)
                seen_terms.add(cleaned.lower())

    for item in raw.get("replacements") or ():
        if isinstance(item, dict):
            wrong = _strip_quotes(item.get("wrong", ""))
            right = _strip_quotes(item.get("right", ""))
            if not wrong and not right:
                continue
            if not wrong or not right:
                raise ValueError("Cada regla de corrección debe incluir el texto original y su reemplazo.")
        else:
            text = str(item).strip()
            if not text:
                continue
            sep = next((s for s in ("->", "=>", "=") if s in text), None)
            if sep is None:
                raise ValueError(f"Regla de reemplazo inválida: {item!r}. Usa el formato 'rilis=release process'.")
            left, right_part = text.split(sep, 1)
            wrong = _strip_quotes(left)
            right = _strip_quotes(right_part)
            if not wrong or not right:
                raise ValueError(f"Regla de reemplazo incompleta: {item!r}.")
        merge((), ((wrong, right),))

    if not terms and not replacements:
        return None
    return {"terms": tuple(terms), "replacements": tuple(replacements)}


def build_whisper_hints(vocab_config):
    if not vocab_config:
        return None, None
    combined = []
    seen = set()
    for term in vocab_config.get("terms") or ():
        if term.lower() not in seen:
            combined.append(term)
            seen.add(term.lower())
    for _, right in vocab_config.get("replacements") or ():
        if right.lower() not in seen:
            combined.append(right)
            seen.add(right.lower())
    if not combined:
        return None, None

    prompt_terms = []
    total_chars = 0
    for term in combined:
        extra = len(term) + (2 if prompt_terms else 0)
        if prompt_terms and total_chars + extra > 400:
            break
        prompt_terms.append(term)
        total_chars += extra
    joined = ", ".join(prompt_terms)
    return joined, joined


def apply_replacements(subtitles, replacements):
    if not subtitles or not replacements:
        return list(subtitles)
    ordered = sorted(replacements, key=lambda pair: len(pair[0]), reverse=True)
    compiled = [
        (re.compile(r"(?i)(?<!\w)" + re.escape(wrong) + r"(?!\w)"), right)
        for wrong, right in ordered
    ]
    updated = []
    for entry in subtitles:
        text = entry[2]
        for pattern, right in compiled:
            text = pattern.sub(lambda _, value=right: value, text)
        if len(entry) > 3:
            updated.append((entry[0], entry[1], text, *entry[3:]))
        else:
            updated.append((entry[0], entry[1], text))
    return updated


def format_srt(subtitles, speaker_names=None):
    blocks = []
    for index, entry in enumerate(subtitles, 1):
        start, end, line = entry[0], entry[1], entry[2]
        speaker_id = entry[3] if len(entry) > 3 else None
        if speaker_id is not None:
            label = speaker_names.get(speaker_id, speaker_id) if speaker_names is not None else speaker_id
            label = " ".join(str(label).split())
            if label:
                line = f"{label}: {line}"
        blocks.append(f"{index}\n{timestamp(start)} --> {timestamp(end)}\n{line}\n\n")
    return "".join(blocks)


def parse_diarization_config(raw):
    if not raw or not raw.get("enabled"):
        return None

    style = raw.get("style", "names")
    if style not in SPEAKER_STYLES:
        raise ValueError("Estilo de interlocutores inválido.")

    raw_count = raw.get("num_speakers")
    if raw_count in (None, "", "auto"):
        num_speakers = None
    else:
        try:
            num_speakers = int(raw_count)
        except (TypeError, ValueError) as error:
            raise ValueError("El número de interlocutores debe ser un número entero.") from error
        if num_speakers < 1 or num_speakers > 20:
            raise ValueError("El número de interlocutores debe estar entre 1 y 20.")

    custom_names_list = list(parse_speaker_names(raw.get("custom_names", "")))
    seen_names = {name.lower() for name in custom_names_list}
    hints = []

    for item in raw.get("speakers") or ():
        if not isinstance(item, dict):
            raise ValueError("Formato de interlocutor inválido.")
        name_text = " ".join(str(item.get("name", "")).split())
        time_text = str(item.get("time", "")).strip()
        if not name_text and not time_text:
            continue
        if not name_text:
            raise ValueError(f"Escribe el nombre del interlocutor para el tiempo {time_text!r}.")
        if name_text.lower() not in seen_names:
            custom_names_list.append(name_text)
            seen_names.add(name_text.lower())
        if time_text:
            hints.append(parse_speaker_hint({"time": time_text, "name": name_text}))

    for item in raw.get("hints") or ():
        if isinstance(item, dict):
            time_text = str(item.get("time", "")).strip()
            name_text = str(item.get("name", "")).strip()
            if not time_text and not name_text:
                continue
        hint = parse_speaker_hint(item)
        hints.append(hint)
        if style == "custom" and hint.name.lower() not in seen_names:
            custom_names_list.append(hint.name)
            seen_names.add(hint.name.lower())

    custom_names = tuple(custom_names_list)
    allow_more = bool(raw.get("allow_more", False))
    if style == "custom" and num_speakers is None and len(custom_names) >= 2 and not allow_more:
        num_speakers = len(custom_names)

    return {
        "style": style,
        "num_speakers": num_speakers,
        "custom_names": custom_names,
        "hints": tuple(hints),
        "auto_detect_names": bool(raw.get("auto_detect_names", False)) if style != "custom" else False,
    }


def write_text(path, content, *, replace):
    temporary = None
    try:
        with NamedTemporaryFile(
            mode="w", encoding="utf-8", newline="\n",
            dir=path.parent, delete=False,
        ) as output:
            temporary = Path(output.name)
            output.write(content)
        if not replace:
            path.touch(exist_ok=False)
        try:
            temporary.replace(path)
        except OSError:
            if not replace:
                path.unlink(missing_ok=True)
            raise
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def dialog_paths(selection):
    if not selection:
        return ()
    names = (selection,) if isinstance(selection, str) else selection
    return tuple(dict.fromkeys(Path(name) for name in names))


def batch_destinations(directory, source, formats):
    number = 1
    while True:
        stem = source.stem if number == 1 else f"{source.stem} ({number})"
        paths = [directory / f"{stem}.{extension}" for extension in formats]
        if not any(path.exists() for path in paths):
            return paths
        number += 1


def metal_available():
    if sys.platform != "darwin" or platform.machine() != "arm64":
        return False

    try:
        from ctranslate2 import get_supported_compute_types

        return "float16" in get_supported_compute_types("mps")
    except (ImportError, OSError, RuntimeError, ValueError):
        return False



def load_model(name, device):
    from faster_whisper import WhisperModel

    compute_type = "float16" if device == "mps" else "int8"
    return WhisperModel(name, device=device, compute_type=compute_type)


def write_subtitles(path, source, model, language, subtitles, speakers=None):
    speaker_names = {item["id"]: item["name"] for item in speakers} if speakers else None
    if path.suffix == ".srt":
        content = format_srt(subtitles, speaker_names)
    else:
        payload = {"source": source.name, "model": model, "language": language}
        if speaker_names:
            payload["speakers"] = speaker_names
        segments = []
        for entry in subtitles:
            start, end, line = entry[0], entry[1], entry[2]
            item = {"start": start, "end": end, "text": line}
            if len(entry) > 3 and entry[3] is not None:
                label = speaker_names.get(entry[3], entry[3]) if speaker_names is not None else entry[3]
                label = " ".join(str(label).split())
                if label:
                    item["speaker"] = label
            segments.append(item)
        payload["segments"] = segments
        content = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    write_text(path, content, replace=False)



def read_segments(
    model,
    audio_or_source,
    language,
    on_progress,
    *,
    hotwords=None,
    initial_prompt=None,
    is_cancelled=None,
):
    audio_input = str(audio_or_source) if isinstance(audio_or_source, Path) else audio_or_source
    options = {
        "language": None if language == "auto" else language,
        "vad_filter": True,
    }
    if hotwords:
        options["hotwords"] = hotwords
    if initial_prompt:
        options["initial_prompt"] = initial_prompt
    segments, info = model.transcribe(audio_input, **options)
    subtitles = []
    for segment in segments:
        if is_cancelled is not None and is_cancelled():
            raise TranscriptionCancelled()
        line = " ".join(segment.text.split())
        if line:
            subtitles.append((segment.start, segment.end, line))
        ratio = min(1, segment.end / info.duration) if info.duration > 0 else 0
        on_progress(len(subtitles), ratio)
    return subtitles, info.language


def decode_source_audio(source):
    from faster_whisper.audio import decode_audio

    return decode_audio(str(source), sampling_rate=16000)

class Desktop:
    def __init__(self, webview):
        self._webview = webview
        with Path(__file__).with_name("pyproject.toml").open("rb") as manifest:
            self._version = tomllib.load(manifest)["project"]["version"]
        self._window = None
        self._sidebar_open = False
        self._ui_lang = "es"
        self._update = None
        self._update_checked = False
        self._metal_available = metal_available()
        self._device = None
        self._lock = Lock()
        self._cancel_event = Event()
        self._sources = ()
        self._raw_subtitles = []
        self._subtitles = []
        self._replacements = ()
        self._speakers = []
        self._results = []
        self._model = None
        self._model_key = None
        self._embedder = None
        self._state = {"phase": "idle", "message": ui_text("es", "idle"), "progress": 0}

    def _t(self, key, **kwargs):
        return ui_text(self._ui_lang, key, **kwargs)

    def set_ui_language(self, lang):
        normalized = "en" if str(lang).lower().startswith("en") else "es"
        with self._lock:
            self._ui_lang = normalized
            if self._state["phase"] == "idle":
                self._state["message"] = self._t("ready" if self._sources else "idle")
        return self.status()

    def choose_files(self):
        with self._lock:
            if self._state["phase"] == "running":
                return None
            media_filter = self._t("file_filter_media")
            all_filter = self._t("file_filter_all")
        selection = self._window.create_file_dialog(
            self._webview.FileDialog.OPEN,
            allow_multiple=True,
            file_types=(media_filter, all_filter),
        )
        return self._select_files(dialog_paths(selection))

    def _select_files(self, paths):
        if not paths:
            return None
        with self._lock:
            if self._state["phase"] == "running":
                return None
            self._sources = paths
            self._device = None
            self._results = []
            self._raw_subtitles = []
            self._subtitles = []
            self._replacements = ()
            self._speakers = []
            self._state = {"phase": "idle", "message": self._t("ready"), "progress": 0}
            return [path.name for path in paths]

    def _on_file_drop(self, event):
        entries = (event.get("dataTransfer") or {}).get("files", [])
        dropped = dialog_paths(
            [item["pywebviewFullPath"] for item in entries if item.get("pywebviewFullPath")]
        )
        paths = []
        for path in dropped:
            try:
                if path.is_file():
                    paths.append(path)
            except OSError:
                continue
        if self._select_files(tuple(paths)):
            self._window.run_js("window.dispatchEvent(new Event('whisper-files-selected'))")
        elif not paths:
            self._window.run_js("window.dispatchEvent(new Event('whisper-files-unavailable'))")

    def set_sidebar(self, is_open):
        is_open = bool(is_open)
        if self._window is None or self._sidebar_open == is_open:
            return False
        self._sidebar_open = is_open
        target_width = WINDOW_WIDTH_SIDEBAR if is_open else WINDOW_WIDTH
        try:
            self._window.resize(target_width, WINDOW_HEIGHT)
            return True
        except Exception:
            return False

    def check_updates(self):
        with self._lock:
            if self._update_checked:
                return dict(self._update) if self._update else None
            self._update_checked = True

        def worker():
            update = check_latest_release(self._version)
            if not update:
                return
            with self._lock:
                self._update = update
                window = self._window
            if window is not None:
                try:
                    window.run_js("window.dispatchEvent(new Event('whisper-update-available'))")
                except Exception:
                    pass

        Thread(target=worker, daemon=True).start()
        return None

    def open_update(self):
        with self._lock:
            update = dict(self._update) if self._update else None
        if not update:
            return False
        target = update.get("download_url") or update.get("url")
        if not target:
            return False
        return bool(webbrowser.open(target))

    def status(self):
        with self._lock:
            return {
                **self._state, "version": self._version, "results": self._results.copy(),
                "metal_available": self._metal_available, "device": self._device,
                "files": [path.name for path in self._sources],
                "speakers": [dict(item) for item in self._speakers],
                "update": dict(self._update) if self._update else None,
            }

    def update_speakers(self, mapping):
        if not isinstance(mapping, dict):
            raise ValueError("Mapa de interlocutores inválido.")
        with self._lock:
            if self._state["phase"] == "running":
                return [dict(item) for item in self._speakers]
            for speaker in self._speakers:
                speaker_id = speaker["id"]
                if speaker_id in mapping:
                    speaker["name"] = " ".join(str(mapping[speaker_id]).split())
                    speaker["source"] = "edited"
            return [dict(item) for item in self._speakers]

    def load_vocabulary_file(self):
        with self._lock:
            if self._state["phase"] == "running":
                return None
            vocab_filter = self._t("file_filter_vocab")
            all_filter = self._t("file_filter_all")
        selection = self._window.create_file_dialog(
            self._webview.FileDialog.OPEN,
            allow_multiple=False,
            file_types=(vocab_filter, all_filter),
        )
        paths = dialog_paths(selection)
        if not paths:
            return None
        path = paths[0]
        try:
            if path.stat().st_size > 256 * 1024:
                return {"error": self._t("vocab_too_large")}
            raw_bytes = path.read_bytes()
            try:
                content = raw_bytes.decode("utf-8-sig")
            except UnicodeDecodeError:
                content = raw_bytes.decode("latin-1")
        except OSError as error:
            return {"error": self._t("vocab_read_error", error=error)}
        return {"name": path.name, "text": content}

    def update_vocabulary(self, text):
        parsed = parse_vocabulary_config(str(text or ""))
        rules = parsed["replacements"] if parsed else ()
        with self._lock:
            if self._state["phase"] == "running":
                return False
            self._replacements = rules
            if self._raw_subtitles:
                self._subtitles = apply_replacements(self._raw_subtitles, rules)
                first_samples = {}
                for entry in self._subtitles:
                    if len(entry) > 3 and entry[3] not in first_samples:
                        first_samples[entry[3]] = entry[2]
                for speaker in self._speakers:
                    if speaker["id"] in first_samples:
                        speaker["sample"] = first_samples[speaker["id"]]
            return True

    def update_replacements(self, replacements):
        parsed = parse_vocabulary_config({"enabled": True, "replacements": replacements or ()})
        rules = parsed["replacements"] if parsed else ()
        with self._lock:
            if self._state["phase"] == "running":
                return False
            self._replacements = rules
            if self._raw_subtitles:
                self._subtitles = apply_replacements(self._raw_subtitles, rules)
                first_samples = {}
                for entry in self._subtitles:
                    if len(entry) > 3 and entry[3] not in first_samples:
                        first_samples[entry[3]] = entry[2]
                for speaker in self._speakers:
                    if speaker["id"] in first_samples:
                        speaker["sample"] = first_samples[speaker["id"]]
            return True

    def start(self, model, language, output_format="srt", use_metal=False, diarization=None, vocabulary=None):
        if model not in MODELS or language not in LANGUAGES:
            raise ValueError(self._t("invalid_model_lang"))
        if use_metal and not self._metal_available:
            raise ValueError(self._t("metal_unavailable"))
        device = "mps" if use_metal else "cpu"
        if output_format not in FORMATS:
            raise ValueError(self._t("invalid_format"))
        diarization_config = parse_diarization_config(diarization)
        vocabulary_config = parse_vocabulary_config(vocabulary)
        with self._lock:
            sources = self._sources
            if not sources or self._state["phase"] == "running":
                return False

        directory = None
        if len(sources) > 1:
            selection = self._window.create_file_dialog(
                self._webview.FileDialog.FOLDER, directory=str(sources[0].parent),
            )
            directories = dialog_paths(selection)
            if not directories:
                return False
            directory = directories[0]

        with self._lock:
            if self._sources is not sources or self._state["phase"] == "running":
                return False
            self._raw_subtitles = []
            self._subtitles = []
            self._replacements = vocabulary_config["replacements"] if vocabulary_config else ()
            self._speakers = []
            self._results = []
            self._device = device
            self._cancel_event.clear()
            self._state = {"phase": "running", "message": self._t("loading_whisper"), "progress": None}
            Thread(
                target=self._transcribe,
                args=(
                    sources, model, language, directory, FORMATS[output_format],
                    device, diarization_config, vocabulary_config,
                ),
                daemon=True,
            ).start()
            return True

    def cancel(self, confirm=True):
        with self._lock:
            if self._state["phase"] != "running":
                return False
            title = self._t("cancel_confirm_title")
            body = self._t("cancel_confirm_body")
            window = self._window

        if confirm and window is not None:
            if not window.create_confirmation_dialog(title, body):
                return False

        with self._lock:
            if self._state["phase"] != "running":
                return False
            self._cancel_event.set()
            self._state["message"] = self._t("canceling")
            return True

    def _check_cancelled(self):
        if self._cancel_event.is_set():
            raise TranscriptionCancelled()

    def _ensure_embedder(self):
        if self._embedder is None:
            with self._lock:
                self._state["message"] = self._t("loading_embedder")
            self._embedder = SpeakerEmbedder()
        return self._embedder

    def _transcribe(self, sources, model, language, directory, formats, device, diarization_config, vocabulary_config):
        try:
            self._check_cancelled()
            model_key = (model, device)
            if self._model_key != model_key:
                self._model = None
                self._model_key = None
                self._model = load_model(model, device)
                self._model_key = model_key

            self._check_cancelled()
            if diarization_config is not None:
                self._ensure_embedder()

            self._check_cancelled()
            if directory is None:
                self._transcribe_single(sources[0], language, diarization_config, vocabulary_config)
            else:
                self._transcribe_batch(sources, model, language, directory, formats, diarization_config, vocabulary_config)
        except TranscriptionCancelled:
            with self._lock:
                if directory is not None:
                    exported = sum(1 for item in self._results if not item.get("error") and item.get("exported"))
                    self._state = {
                        "phase": "batch_done",
                        "message": self._t("batch_cancelled", exported=exported, total=len(sources)),
                        "progress": 0,
                    }
                else:
                    self._raw_subtitles = []
                    self._subtitles = []
                    self._speakers = []
                    self._state = {"phase": "idle", "message": self._t("cancelled"), "progress": 0}
        except Exception as error:
            with self._lock:
                message = self._t("transcribe_error", error=error)
                if device == "mps":
                    message += self._t("metal_retry")
                self._state = {"phase": "error", "message": message, "progress": 0}

    def _transcribe_single(self, source, language, diarization_config, vocabulary_config):
        self._check_cancelled()
        with self._lock:
            self._state["message"] = self._t("analyzing")

        transcribe_weight = 80 if diarization_config else 99
        hotwords, initial_prompt = build_whisper_hints(vocabulary_config)
        replacements = vocabulary_config["replacements"] if vocabulary_config else ()

        def progress(count, ratio):
            with self._lock:
                if not self._cancel_event.is_set():
                    self._state["message"] = self._t("transcribing", count=count)
                    self._state["progress"] = min(transcribe_weight, round(transcribe_weight * ratio))

        audio = decode_source_audio(source) if diarization_config else None
        self._check_cancelled()
        raw_subtitles, detected_language = read_segments(
            self._model, audio if audio is not None else source, language, progress,
            hotwords=hotwords, initial_prompt=initial_prompt, is_cancelled=self._cancel_event.is_set,
        )
        self._check_cancelled()

        speakers = []
        if raw_subtitles and diarization_config is not None:
            def diar_progress(done, total):
                with self._lock:
                    if not self._cancel_event.is_set():
                        self._state["message"] = self._t("diarizing", done=done, total=total)
                        self._state["progress"] = min(99, 80 + round(19 * done / max(1, total)))

            raw_subtitles, speakers = diarize_subtitles(
                audio,
                raw_subtitles,
                self._embedder,
                style=diarization_config["style"],
                num_speakers=diarization_config["num_speakers"],
                custom_names=diarization_config["custom_names"],
                hints=diarization_config["hints"],
                auto_detect_names=diarization_config["auto_detect_names"],
                on_progress=diar_progress,
                is_cancelled=self._cancel_event.is_set,
            )
            self._check_cancelled()

        subtitles = apply_replacements(raw_subtitles, replacements)
        if speakers and replacements:
            first_samples = {}
            for entry in subtitles:
                if len(entry) > 3 and entry[3] not in first_samples:
                    first_samples[entry[3]] = entry[2]
            for speaker in speakers:
                if speaker["id"] in first_samples:
                    speaker["sample"] = first_samples[speaker["id"]]

        with self._lock:
            self._raw_subtitles = raw_subtitles
            self._subtitles = subtitles
            self._speakers = speakers
            if subtitles:
                if len(speakers) == 1:
                    speaker_note = self._t("speaker_note_one")
                elif speakers:
                    speaker_note = self._t("speaker_note_many", count=len(speakers))
                else:
                    speaker_note = ""
                message = self._t(
                    "done", count=len(subtitles), speaker_note=speaker_note, language=detected_language,
                )
            else:
                message = self._t("empty")
            self._state = {
                "phase": "done" if subtitles else "empty",
                "message": message,
                "progress": 100,
            }

    def _transcribe_batch(self, sources, model, language, directory, formats, diarization_config, vocabulary_config):
        total = len(sources)
        exported = 0
        failed = 0
        hotwords, initial_prompt = build_whisper_hints(vocabulary_config)
        replacements = vocabulary_config["replacements"] if vocabulary_config else ()
        for index, source in enumerate(sources):
            self._check_cancelled()
            label = self._t("batch_label", index=index + 1, total=total, name=source.name)
            transcribe_share = 0.8 if diarization_config else 1.0

            def progress(count, ratio):
                with self._lock:
                    if not self._cancel_event.is_set():
                        self._state["message"] = self._t("batch_transcribing", label=label, count=count)
                        self._state["progress"] = min(99, round(100 * (index + ratio * transcribe_share) / total))

            with self._lock:
                self._state["message"] = label
                self._state["progress"] = round(100 * index / total)

            saved = []
            try:
                audio = decode_source_audio(source) if diarization_config else None
                self._check_cancelled()
                subtitles, detected_language = read_segments(
                    self._model, audio if audio is not None else source, language, progress,
                    hotwords=hotwords, initial_prompt=initial_prompt, is_cancelled=self._cancel_event.is_set,
                )
                self._check_cancelled()
                speakers = []
                if subtitles and diarization_config is not None:
                    def diar_progress(done, seg_total):
                        with self._lock:
                            if not self._cancel_event.is_set():
                                self._state["message"] = self._t(
                                    "batch_diarizing", label=label, done=done, total=seg_total,
                                )
                                ratio = 0.8 + 0.2 * (done / max(1, seg_total))
                                self._state["progress"] = min(99, round(100 * (index + ratio) / total))

                    subtitles, speakers = diarize_subtitles(
                        audio,
                        subtitles,
                        self._embedder,
                        style=diarization_config["style"],
                        num_speakers=diarization_config["num_speakers"],
                        custom_names=diarization_config["custom_names"],
                        hints=diarization_config["hints"],
                        auto_detect_names=diarization_config["auto_detect_names"],
                        on_progress=diar_progress,
                        is_cancelled=self._cancel_event.is_set,
                    )
                    self._check_cancelled()
                subtitles = apply_replacements(subtitles, replacements)
                if subtitles:
                    for path in batch_destinations(directory, source, formats):
                        write_subtitles(path, source, model, detected_language, subtitles, speakers=speakers)
                        saved.append(path.name)
                    exported += 1
                result = {
                    "name": source.name,
                    "message": ", ".join(saved) or self._t("batch_no_voice"),
                    "error": False,
                    "exported": bool(saved),
                }
            except TranscriptionCancelled:
                raise
            except Exception as error:
                failed += 1
                existing = self._t("batch_saved_prefix", saved=", ".join(saved)) if saved else ""
                result = {"name": source.name, "message": f"{existing}{error}", "error": True, "exported": False}
            with self._lock:
                self._results.append(result)

        skipped = total - exported - failed
        message = self._t("batch_done", exported=exported, skipped=skipped, failed=failed)
        if failed and self._device == "mps":
            message += self._t("batch_metal_retry")
        with self._lock:
            self._state = {
                "phase": "batch_done",
                "message": message,
                "progress": 100,
            }


    def save(self):
        with self._lock:
            if self._state["phase"] != "done":
                return None
            subtitles = self._subtitles
            speakers = [dict(item) for item in self._speakers]
            source = self._sources[0]
            srt_filter = self._t("file_filter_srt")
        selection = self._window.create_file_dialog(
            self._webview.FileDialog.SAVE,
            directory=str(source.parent),
            save_filename=source.with_suffix(".srt").name,
            file_types=(srt_filter,),
        )
        paths = dialog_paths(selection)
        if not paths:
            return None
        path = paths[0]
        if not path.name:
            return {"error": self._t("save_no_name")}
        if path.suffix.lower() != ".srt":
            new_path = path.with_name(path.name + ".srt")
            if new_path.exists() and not self._window.create_confirmation_dialog(
                self._t("replace_title"), self._t("replace_body", name=new_path.name),
            ):
                return None
            path = new_path
        speaker_names = {item["id"]: item["name"] for item in speakers} if speakers else None
        try:
            write_text(path, format_srt(subtitles, speaker_names), replace=True)
        except OSError as error:
            return {"error": self._t("save_error", error=error)}
        return {"name": path.name}


def transcribe_cli(arguments):
    parser = argparse.ArgumentParser(description="Transcribe un video o audio sin abrir la ventana.")
    parser.add_argument("source", type=Path, help="Archivo de video o audio.")
    parser.add_argument("--model", choices=MODELS, default="base")
    parser.add_argument("--language", choices=LANGUAGES, default="auto")
    parser.add_argument("--format", choices=FORMATS, default="srt")
    parser.add_argument("--output-dir", type=Path, help="Carpeta de destino; por defecto, la del archivo.")
    parser.add_argument("--device", choices=("cpu", "mps"), default="cpu")
    parser.add_argument("--diarize", action="store_true", help="Identifica quién habla en cada segmento.")
    parser.add_argument(
        "--speaker-style", choices=SPEAKER_STYLES, default="names",
        help="Formato de nombres: names (Pedro, Pablo, Andrea, Laura…) o custom.",
    )
    parser.add_argument("--num-speakers", type=int, help="Número esperado de interlocutores (opcional).")
    parser.add_argument(
        "--speakers", default="",
        help="Nombres de interlocutores separados por coma (ej. 'Laura,Daniel').",
    )
    parser.add_argument(
        "--speaker-at", action="append", default=[], metavar="TIEMPO=NOMBRE",
        help="Pista de quién habla en un minuto/segundo concreto (ej. '1:20=Laura'). Repetible.",
    )
    parser.add_argument(
        "--no-auto-names", action="store_true",
        help="Desactiva la detección automática de nombres en presentaciones ('Soy Laura').",
    )
    parser.add_argument(
        "--vocab", "--hotwords", dest="vocab", default="",
        help="Términos o nombres clave separados por coma (ej. 'release process,GitHub Actions').",
    )
    parser.add_argument(
        "--vocab-file", type=Path,
        help="Archivo .txt o .tsv con términos y reglas de corrección (compatible con AWS Transcribe).",
    )
    parser.add_argument(
        "--replace", action="append", default=[], metavar="DICE=CAMBIAR",
        help="Regla de corrección en el texto final (ej. 'rilis=release process'). Repetible.",
    )
    args = parser.parse_args(arguments)

    source = args.source.resolve()
    if not source.is_file():
        parser.error(f"No se encontró el archivo: {source}")
    if args.device == "mps" and not metal_available():
        parser.error("Metal no está disponible en este equipo.")

    vocab_file_text = ""
    if args.vocab_file is not None:
        vocab_path = args.vocab_file.resolve()
        if not vocab_path.is_file():
            parser.error(f"No se encontró el archivo de vocabulario: {vocab_path}")
        vocab_file_text = vocab_path.read_text(encoding="utf-8-sig")

    diarize_enabled = bool(
        args.diarize or args.speakers or args.speaker_at or args.num_speakers is not None
    )
    vocab_enabled = bool(args.vocab or args.replace or vocab_file_text)
    try:
        diarization_config = parse_diarization_config({
            "enabled": diarize_enabled,
            "style": "custom" if (args.speakers and args.speaker_style == "names") else args.speaker_style,
            "num_speakers": args.num_speakers,
            "custom_names": args.speakers,
            "hints": args.speaker_at,
            "auto_detect_names": not args.no_auto_names,
        })
        vocabulary_config = parse_vocabulary_config({
            "enabled": vocab_enabled,
            "text": vocab_file_text,
            "terms": args.vocab,
            "replacements": args.replace,
        })
    except ValueError as error:
        parser.error(str(error))

    terminal = sys.stderr.isatty()
    last_percent = -1

    def progress(_, ratio):
        nonlocal last_percent
        scale = 80 if diarization_config else 99
        percent = max(0, min(scale, int(ratio * scale)))
        if not terminal:
            percent = percent // 10 * 10
        if percent <= last_percent:
            return
        last_percent = percent
        print(f"Progreso: {percent:3d}%", file=sys.stderr, end="\r" if terminal else "\n", flush=True)

    try:
        directory = args.output_dir.resolve() if args.output_dir else source.parent
        directory.mkdir(parents=True, exist_ok=True)
        print(f"Transcribiendo {source.name} con {args.model} ({args.device})…", file=sys.stderr)
        model = load_model(args.model, args.device)
        embedder = None
        if diarization_config is not None:
            print("Cargando modelo de identificación de voces…", file=sys.stderr)
            embedder = SpeakerEmbedder()
        progress(0, 0)
        hotwords, initial_prompt = build_whisper_hints(vocabulary_config)
        replacements = vocabulary_config["replacements"] if vocabulary_config else ()
        audio = decode_source_audio(source) if diarization_config else None
        subtitles, detected_language = read_segments(
            model, audio if audio is not None else source, args.language, progress,
            hotwords=hotwords, initial_prompt=initial_prompt,
        )
        speakers = []
        if subtitles and diarization_config is not None:
            print("\nIdentificando interlocutores…", file=sys.stderr)
            subtitles, speakers = diarize_subtitles(
                audio,
                subtitles,
                embedder,
                style=diarization_config["style"],
                num_speakers=diarization_config["num_speakers"],
                custom_names=diarization_config["custom_names"],
                hints=diarization_config["hints"],
                auto_detect_names=diarization_config["auto_detect_names"],
            )
        subtitles = apply_replacements(subtitles, replacements)
        outputs = []
        if subtitles:
            for path in batch_destinations(directory, source, FORMATS[args.format]):
                write_subtitles(path, source, args.model, detected_language, subtitles, speakers=speakers)
                outputs.append(str(path))
    except (OSError, RuntimeError, ValueError) as error:
        print(f"No se pudo generar los subtítulos: {error}", file=sys.stderr)
        return 1

    print("Progreso: 100%", file=sys.stderr, flush=True)
    summary = {
        "source": str(source), "language": detected_language, "segments": len(subtitles), "outputs": outputs,
    }
    if speakers:
        summary["speakers"] = [item["name"] for item in speakers]
    print(json.dumps(summary, ensure_ascii=False))
    return 0



def main():
    import webview
    from webview.dom import DOMEventHandler

    desktop = Desktop(webview)
    desktop._window = webview.create_window(
        "Whisper · Subtítulos", url=str(Path(__file__).with_name("index.html").resolve()),
        js_api=desktop, width=WINDOW_WIDTH, height=WINDOW_HEIGHT,
        resizable=False, zoomable=False,
        background_color="#0f1117", confirm_close=True,
    )

    def bind_drop():
        zone = desktop._window.dom.get_element("#drop-zone")
        zone.events.drop += DOMEventHandler(desktop._on_file_drop, prevent_default=True)

    desktop._window.events.loaded += bind_drop
    start_options = {}
    if sys.platform != "darwin":
        start_options["icon"] = str(Path(__file__).with_name("assets") / "whisper.ico")
    webview.start(**start_options)


if __name__ == "__main__":
    if sys.argv[1:] == ["--smoke-test"]:
        from build_smoke import check_bundle

        check_bundle()
        sys.exit(0)
    if sys.argv[1:2] == ["transcribe"]:
        sys.exit(transcribe_cli(sys.argv[2:]))
    main()
