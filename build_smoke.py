import io
import wave
from pathlib import Path

import numpy as np
import webview
from faster_whisper.audio import decode_audio
from faster_whisper.vad import get_vad_model

from diarization import cluster_embeddings, compute_fbank


def check_bundle():
    root = Path(__file__).parent
    for resource in (
        "index.html",
        "ui.js",
        "pyproject.toml",
        "assets/whisper.svg",
        "assets/whisper.ico",
        "assets/whisper.icns",
    ):
        if not (root / resource).is_file():
            raise FileNotFoundError(resource)
    if not (Path(webview.__file__).parent / "js" / "api.js").is_file():
        raise FileNotFoundError("pywebview js/api.js")

    audio = io.BytesIO()
    with wave.open(audio, "wb") as wav:
        wav.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
        wav.writeframes(bytes(32000))
    audio.seek(0)
    samples = decode_audio(audio)
    if samples.size != 16000:
        raise RuntimeError("No se pudo decodificar el audio de prueba.")
    if compute_fbank(samples).shape[1] != 80:
        raise RuntimeError("No se pudieron calcular las características de voz.")
    if len(cluster_embeddings(np.eye(2, dtype=np.float32))) != 2:
        raise RuntimeError("No se pudo agrupar los interlocutores de prueba.")
    get_vad_model()
