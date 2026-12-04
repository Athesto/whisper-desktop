from dataclasses import dataclass
from functools import lru_cache
import re

import numpy as np


SAMPLE_RATE = 16000
SPEAKER_STYLES = ("names", "custom")
MALE_NAMES = (
    "Pedro",
    "Pablo",
    "Daniel",
    "Carlos",
    "Mateo",
    "Diego",
    "Javier",
    "Andrés",
)
FEMALE_NAMES = (
    "Andrea",
    "Laura",
    "Sofía",
    "Elena",
    "Lucía",
    "Valeria",
    "Camila",
    "Paula",
)
GENERIC_NAMES = (
    "Pedro",
    "Pablo",
    "Andrea",
    "Laura",
    "Daniel",
    "Sofía",
    "Carlos",
    "Elena",
    "Mateo",
    "Lucía",
    "Diego",
    "Valeria",
)

PITCH_MIN_HZ = 75.0
PITCH_MAX_HZ = 320.0
PITCH_FEMALE_THRESHOLD_HZ = 165.0
YIN_THRESHOLD = 0.15

EMBEDDING_MODELS = (
    ("Wespeaker/wespeaker-ecapa-tdnn512-LM", "voxceleb_ECAPA512_LM.onnx"),
    ("onnx-community/wespeaker-voxceleb-resnet34-LM", "onnx/model.onnx"),
)

DEFAULT_SIMILARITY_THRESHOLD = 0.42
MIN_EMBEDDING_DURATION = 0.35
MAX_WINDOW_SECONDS = 4.0
WINDOW_HOP_SECONDS = 2.0
HINT_PAD_BEFORE = 1.5
HINT_PAD_AFTER = 2.5

_INTRO_PATTERNS = (
    re.compile(r"(?i:\bmi nombre es\s+)([A-ZÁÉÍÓÚÑ][a-záéíóúñ]{2,20})\b"),
    re.compile(r"(?i:\bme llamo\s+)([A-ZÁÉÍÓÚÑ][a-záéíóúñ]{2,20})\b"),
    re.compile(r"(?:^|[.!?]\s+|(?i:\bhola[,!\s]+))(?i:(?:yo\s+)?soy\s+)([A-ZÁÉÍÓÚÑ][a-záéíóúñ]{2,20})\b"),
    re.compile(r"(?i:\bmy name is\s+)([A-Z][a-z]{2,20})\b"),
    re.compile(r"(?:^|[.!?]\s+|(?i:\b(?:hi|hello|hey)[,!\s]+))(?i:(?:i'm|i am)\s+)([A-Z][a-z]{2,20})\b"),
)

_INTRO_STOPLIST = frozenset({
    "el", "la", "los", "las", "un", "una", "unos", "unas", "de", "del", "en",
    "muy", "más", "tan", "bien", "mal", "aquí", "acá", "allí", "ahora", "hoy",
    "siempre", "nunca", "solo", "sola", "nuevo", "nueva", "parte", "fan",
    "feliz", "triste", "listo", "lista", "seguro", "segura", "capaz", "libre",
    "cierto", "verdad", "bueno", "buena", "malo", "mala", "grande", "pequeño",
    "responsable", "director", "directora", "ingeniero", "ingeniera", "doctor",
    "doctora", "profesor", "profesora", "estudiante", "amigo", "amiga",
    "the", "here", "there", "ready", "sorry", "sure", "happy", "glad", "back",
    "just", "from", "not", "very", "good", "fine", "okay", "going", "trying",
    "working", "looking", "calling", "speaking", "talking", "really", "actually",
})

_TIME_SUFFIX = re.compile(r"^\s*(\d+(?:[.,]\d+)?)\s*(h|hr|hrs|m|min|mins|s|sec|seg)?\s*$", re.IGNORECASE)


@dataclass(frozen=True)
class SpeakerHint:
    start: float
    end: float | None
    name: str


def preset_name(style, index, used_lower, gender=None):
    if style in ("names", "custom"):
        if gender == "female":
            pools = (FEMALE_NAMES, GENERIC_NAMES)
        elif gender == "male":
            pools = (MALE_NAMES, GENERIC_NAMES)
        else:
            pools = (GENERIC_NAMES,)
        for pool in pools:
            for name in pool:
                if name.lower() not in used_lower:
                    return name

    number = index + 1
    while True:
        candidate = f"Hablante {number}"
        if candidate.lower() not in used_lower:
            return candidate
        number += 1


def estimate_pitch_hz(waveform, sample_rate=SAMPLE_RATE, max_frames=60):
    """Estimate median voiced fundamental frequency (F0) using YIN in pure NumPy."""
    signal = np.asarray(waveform, dtype=np.float32).reshape(-1)
    frame_size = int(round(sample_rate * 0.05))
    window_size = int(round(sample_rate * 0.032))
    hop_size = int(round(sample_rate * 0.02))
    tau_min = max(2, int(sample_rate / PITCH_MAX_HZ))
    tau_max = min(frame_size - window_size - 1, int(sample_rate / PITCH_MIN_HZ))
    if signal.size < frame_size or tau_max <= tau_min:
        return None

    total_frames = 1 + (signal.size - frame_size) // hop_size
    if total_frames <= 0:
        return None
    step = max(1, total_frames // max_frames)
    n_fft = 1 << (frame_size * 2 - 1).bit_length()
    taus = np.arange(0, tau_max + 1)
    scale = np.arange(1, tau_max + 1, dtype=np.float32)

    pitches = []
    for frame_index in range(0, total_frames, step):
        start = frame_index * hop_size
        frame = signal[start:start + frame_size]
        frame = frame - float(frame.mean())
        rms = float(np.sqrt(np.mean(frame * frame)))
        if rms < 0.01:
            continue

        sq = frame * frame
        cs = np.concatenate(([0.0], np.cumsum(sq, dtype=np.float64)))
        term1 = cs[window_size]
        term2 = cs[window_size + taus] - cs[taus]

        spec_a = np.fft.rfft(frame[:window_size], n=n_fft)
        spec_b = np.fft.rfft(frame, n=n_fft)
        corr = np.fft.irfft(np.conj(spec_a) * spec_b, n=n_fft)[:tau_max + 1]
        diff = np.maximum(0.0, term1 + term2 - 2.0 * corr)

        running = np.cumsum(diff[1:])
        cmndf = np.ones(tau_max + 1, dtype=np.float64)
        cmndf[1:] = diff[1:] * scale / np.maximum(running, 1e-12)

        sub = cmndf[tau_min:tau_max + 1]
        below = np.where(sub < YIN_THRESHOLD)[0]
        if below.size == 0:
            continue
        tau = int(tau_min + below[0])
        while tau + 1 < tau_max and cmndf[tau + 1] < cmndf[tau]:
            tau += 1

        if tau_min < tau < tau_max:
            left, center, right = cmndf[tau - 1], cmndf[tau], cmndf[tau + 1]
            denom = left - 2.0 * center + right
            refined_tau = tau + (left - right) / (2.0 * denom) if abs(denom) > 1e-12 else float(tau)
        else:
            refined_tau = float(tau)

        freq = sample_rate / refined_tau
        if PITCH_MIN_HZ <= freq <= PITCH_MAX_HZ:
            pitches.append(freq)

    if len(pitches) < 3:
        return None
    return float(np.median(pitches))


def estimate_speaker_gender(audio, intervals, sample_rate=SAMPLE_RATE):
    """Estimate coarse voice pitch class ('female' or 'male') from a speaker's audio intervals."""
    slices = []
    collected_samples = 0
    max_samples = sample_rate * 20
    for start, end in intervals:
        s0 = max(0, int(start * sample_rate))
        s1 = min(len(audio), int(end * sample_rate))
        if s1 - s0 >= int(MIN_EMBEDDING_DURATION * sample_rate):
            slices.append(audio[s0:s1])
            collected_samples += s1 - s0
            if collected_samples >= max_samples:
                break
    if not slices:
        return None
    median_f0 = estimate_pitch_hz(np.concatenate(slices), sample_rate=sample_rate)
    if median_f0 is None:
        return None
    return "female" if median_f0 >= PITCH_FEMALE_THRESHOLD_HZ else "male"


def parse_timestamp(text):
    cleaned = str(text).strip()
    if not cleaned:
        raise ValueError("El tiempo de la pista está vacío.")

    if ":" in cleaned:
        parts = cleaned.replace(",", ".").split(":")
        if len(parts) not in (2, 3):
            raise ValueError(f"Tiempo inválido: {text!r}. Usa mm:ss o hh:mm:ss.")
        try:
            values = [float(part) for part in parts]
        except ValueError as error:
            raise ValueError(f"Tiempo inválido: {text!r}. Usa mm:ss o hh:mm:ss.") from error
        if any(value < 0 for value in values):
            raise ValueError(f"El tiempo no puede ser negativo: {text!r}.")
        if len(values) == 2:
            minutes, seconds = values
            return minutes * 60.0 + seconds
        hours, minutes, seconds = values
        return hours * 3600.0 + minutes * 60.0 + seconds

    match = _TIME_SUFFIX.match(cleaned)
    if not match:
        raise ValueError(f"Tiempo inválido: {text!r}. Usa mm:ss, 2m o 80s.")
    value = float(match.group(1).replace(",", "."))
    unit = (match.group(2) or "s").lower()
    if unit.startswith("h"):
        return value * 3600.0
    if unit.startswith("m"):
        return value * 60.0
    return value


def parse_time_range(text):
    cleaned = str(text).strip()
    if "-" in cleaned:
        left, right = cleaned.split("-", 1)
        start = parse_timestamp(left)
        end = parse_timestamp(right)
        if end <= start:
            raise ValueError(f"El rango de tiempo debe terminar después de iniciar: {text!r}.")
        return start, end
    return parse_timestamp(cleaned), None


def parse_speaker_hint(spec):
    if isinstance(spec, SpeakerHint):
        return spec
    if isinstance(spec, dict):
        time_value = spec.get("time", "")
        name = " ".join(str(spec.get("name", "")).split())
        if not name:
            raise ValueError("Cada pista debe incluir un nombre de interlocutor.")
        start, end = parse_time_range(time_value)
        return SpeakerHint(start=start, end=end, name=name)

    text = str(spec).strip()
    if "=" not in text:
        raise ValueError(f"Pista inválida: {spec!r}. Usa el formato '01:20=Laura'.")
    time_part, name_part = text.split("=", 1)
    name = " ".join(name_part.split())
    if not name:
        raise ValueError(f"Falta el nombre en la pista: {spec!r}.")
    start, end = parse_time_range(time_part)
    return SpeakerHint(start=start, end=end, name=name)


def parse_speaker_names(raw):
    if not raw:
        return ()
    if isinstance(raw, str):
        items = re.split(r"[,;\n]+", raw)
    else:
        items = raw
    names = []
    seen = set()
    for item in items:
        cleaned = " ".join(str(item).split())
        if cleaned and cleaned.lower() not in seen:
            names.append(cleaned)
            seen.add(cleaned.lower())
    return tuple(names)


@lru_cache(maxsize=4)
def _mel_filterbank(sample_rate=SAMPLE_RATE, n_fft=512, num_mel_bins=80, low_freq=20.0, high_freq=8000.0):
    def hz_to_mel(freq):
        return 1127.0 * np.log(1.0 + freq / 700.0)

    low_mel = hz_to_mel(low_freq)
    high_mel = hz_to_mel(high_freq)
    mel_points = np.linspace(low_mel, high_mel, num_mel_bins + 2, dtype=np.float64)

    fft_freqs = np.fft.rfftfreq(n_fft, d=1.0 / sample_rate)
    fft_mels = hz_to_mel(fft_freqs)

    bank = np.zeros((fft_freqs.size, num_mel_bins), dtype=np.float32)
    for index in range(num_mel_bins):
        left, center, right = mel_points[index], mel_points[index + 1], mel_points[index + 2]
        up = (fft_mels - left) / max(center - left, 1e-12)
        down = (right - fft_mels) / max(right - center, 1e-12)
        bank[:, index] = np.maximum(0.0, np.minimum(up, down)).astype(np.float32)
    return bank


def compute_fbank(
    waveform,
    sample_rate=SAMPLE_RATE,
    num_mel_bins=80,
    frame_length_ms=25.0,
    frame_shift_ms=10.0,
    preemphasis=0.97,
):
    """Extract Kaldi-compatible 80-bin log-mel filterbank features in pure NumPy."""
    signal = np.asarray(waveform, dtype=np.float32).reshape(-1)
    frame_length = int(round(sample_rate * frame_length_ms / 1000.0))
    frame_shift = int(round(sample_rate * frame_shift_ms / 1000.0))
    if signal.size < frame_length:
        signal = np.pad(signal, (0, frame_length - signal.size), mode="constant")

    scaled = signal * 32768.0
    num_frames = 1 + (scaled.size - frame_length) // frame_shift
    indices = np.arange(frame_length)[None, :] + np.arange(num_frames)[:, None] * frame_shift
    frames = scaled[indices].astype(np.float32, copy=True)

    frames -= frames.mean(axis=1, keepdims=True)
    if preemphasis > 0.0:
        frames = np.concatenate(
            (frames[:, :1] * (1.0 - preemphasis), frames[:, 1:] - preemphasis * frames[:, :-1]),
            axis=1,
        )

    window = (0.54 - 0.46 * np.cos(2.0 * np.pi * np.arange(frame_length) / (frame_length - 1))).astype(np.float32)
    frames *= window[None, :]

    n_fft = 1 << (frame_length - 1).bit_length()
    spectrum = np.fft.rfft(frames, n=n_fft, axis=1)
    power = (spectrum.real ** 2 + spectrum.imag ** 2).astype(np.float32)

    bank = _mel_filterbank(sample_rate=sample_rate, n_fft=n_fft, num_mel_bins=num_mel_bins, high_freq=sample_rate / 2.0)
    mel_energy = np.maximum(power @ bank, np.finfo(np.float32).eps)
    feats = np.log(mel_energy).astype(np.float32)
    feats -= feats.mean(axis=0, keepdims=True)
    return feats


def _l2_normalize(vector):
    arr = np.asarray(vector, dtype=np.float32).reshape(-1)
    norm = float(np.linalg.norm(arr))
    if norm <= 1e-12:
        return arr
    return arr / norm


class SpeakerEmbedder:
    """Pure ONNX Runtime speaker embedding extractor (WeSpeaker, no PyTorch)."""

    def __init__(self, model_path=None):
        import onnxruntime as ort

        resolved_path = model_path or self._download_model()
        options = ort.SessionOptions()
        options.log_severity_level = 3
        self._session = ort.InferenceSession(
            str(resolved_path),
            sess_options=options,
            providers=["CPUExecutionProvider"],
        )
        self._input_name = self._session.get_inputs()[0].name

    @staticmethod
    def _download_model():
        from huggingface_hub import hf_hub_download

        last_error = None
        for repo_id, filename in EMBEDDING_MODELS:
            try:
                return hf_hub_download(repo_id=repo_id, filename=filename)
            except Exception as error:
                last_error = error
        raise RuntimeError(f"No se pudo descargar el modelo de identificación de voces: {last_error}")

    def embed_slice(self, waveform, sample_rate=SAMPLE_RATE):
        signal = np.asarray(waveform, dtype=np.float32).reshape(-1)
        max_samples = int(MAX_WINDOW_SECONDS * sample_rate)
        hop_samples = int(WINDOW_HOP_SECONDS * sample_rate)
        if signal.size <= max_samples:
            return self._embed_single(signal, sample_rate)

        vectors = []
        position = 0
        while position < signal.size:
            chunk = signal[position:position + max_samples]
            if chunk.size >= int(MIN_EMBEDDING_DURATION * sample_rate):
                vectors.append(self._embed_single(chunk, sample_rate))
            if position + max_samples >= signal.size:
                break
            position += hop_samples
        if not vectors:
            return self._embed_single(signal, sample_rate)
        return _l2_normalize(np.mean(vectors, axis=0))

    def _embed_single(self, signal, sample_rate):
        feats = compute_fbank(signal, sample_rate=sample_rate)
        output = self._session.run(None, {self._input_name: feats[None, :, :]})[0]
        return _l2_normalize(output[0])


def cluster_embeddings(
    embeddings,
    num_speakers=None,
    threshold=DEFAULT_SIMILARITY_THRESHOLD,
    must_link_groups=(),
    cannot_link_pairs=(),
):
    """Agglomerative cosine clustering with optional must-link and cannot-link constraints."""
    matrix = np.asarray(embeddings, dtype=np.float32)
    count = len(matrix)
    if count == 0:
        return []
    if count == 1:
        return [0]

    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    norms = np.where(norms > 1e-12, norms, 1.0)
    matrix = matrix / norms

    parent = list(range(count))

    def find(item):
        while parent[item] != item:
            parent[item] = parent[parent[item]]
            item = parent[item]
        return item

    def union(left, right):
        root_left, root_right = find(left), find(right)
        if root_left != root_right:
            parent[root_right] = root_left

    for group in must_link_groups:
        valid = [index for index in group if 0 <= index < count]
        for index in valid[1:]:
            union(valid[0], index)

    grouped = {}
    for index in range(count):
        grouped.setdefault(find(index), []).append(index)

    clusters = list(grouped.values())
    member_to_cluster = {}
    for cluster_index, members in enumerate(clusters):
        for member in members:
            member_to_cluster[member] = cluster_index

    forbidden = [set() for _ in clusters]
    for left, right in cannot_link_pairs:
        if 0 <= left < count and 0 <= right < count:
            cluster_left = member_to_cluster[left]
            cluster_right = member_to_cluster[right]
            if cluster_left != cluster_right:
                forbidden[cluster_left].add(cluster_right)
                forbidden[cluster_right].add(cluster_left)

    def centroid(members):
        return _l2_normalize(np.mean(matrix[members], axis=0))

    centroids = [centroid(members) for members in clusters]
    active = set(range(len(clusters)))

    while len(active) > 1:
        if num_speakers is not None and len(active) <= num_speakers:
            break
        active_list = sorted(active)
        active_matrix = np.stack([centroids[index] for index in active_list], axis=0)
        similarities = active_matrix @ active_matrix.T
        np.fill_diagonal(similarities, -np.inf)

        index_pos = {cluster_id: pos for pos, cluster_id in enumerate(active_list)}
        for cluster_id in active_list:
            pos_a = index_pos[cluster_id]
            for blocked in forbidden[cluster_id]:
                pos_b = index_pos.get(blocked)
                if pos_b is not None:
                    similarities[pos_a, pos_b] = -np.inf

        flat_best = int(np.argmax(similarities))
        pos_a, pos_b = divmod(flat_best, len(active_list))
        best_similarity = float(similarities[pos_a, pos_b])
        if not np.isfinite(best_similarity):
            break
        if num_speakers is None and best_similarity < threshold:
            break

        keep = active_list[pos_a]
        drop = active_list[pos_b]
        clusters[keep].extend(clusters[drop])
        centroids[keep] = centroid(clusters[keep])

        for other in list(forbidden[drop]):
            forbidden[other].discard(drop)
            if other != keep:
                forbidden[other].add(keep)
                forbidden[keep].add(other)
        forbidden[drop].clear()
        active.remove(drop)

    final_ids = sorted(active)
    labels = [0] * count
    final_centroids = []
    for new_label, cluster_id in enumerate(final_ids):
        final_centroids.append(centroids[cluster_id])
        for member in clusters[cluster_id]:
            labels[member] = new_label

    # One refinement pass toward cluster centroids while keeping hint-constrained items fixed.
    locked = {item for group in must_link_groups for item in group}
    for left, right in cannot_link_pairs:
        locked.add(left)
        locked.add(right)

    if len(final_centroids) > 1:
        centroid_matrix = np.stack(final_centroids, axis=0)
        all_sims = matrix @ centroid_matrix.T
        for index in range(count):
            if index not in locked:
                labels[index] = int(np.argmax(all_sims[index]))

    # Re-index labels contiguously by order of first occurrence.
    remapped = {}
    normalized_labels = []
    for label in labels:
        if label not in remapped:
            remapped[label] = len(remapped)
        normalized_labels.append(remapped[label])
    return normalized_labels


def detect_self_introduction(texts):
    for text in texts:
        for pattern in _INTRO_PATTERNS:
            match = pattern.search(text)
            if not match:
                continue
            candidate = match.group(1)
            if candidate.lower() not in _INTRO_STOPLIST:
                return candidate
    return None


def _hint_segment_indices(subtitles, hint):
    if hint.end is not None:
        overlapping = [
            index
            for index, (start, end, _) in enumerate(subtitles)
            if min(end, hint.end) - max(start, hint.start) > 0.0
        ]
        if overlapping:
            return overlapping
        midpoint = (hint.start + hint.end) / 2.0
    else:
        containing = [
            index
            for index, (start, end, _) in enumerate(subtitles)
            if start - 0.5 <= hint.start <= end + 0.5
        ]
        if containing:
            return containing
        midpoint = hint.start

    best_index = min(
        range(len(subtitles)),
        key=lambda index: min(abs(subtitles[index][0] - midpoint), abs(subtitles[index][1] - midpoint)),
    )
    nearest_distance = min(
        abs(subtitles[best_index][0] - midpoint),
        abs(subtitles[best_index][1] - midpoint),
    )
    if nearest_distance <= 3.0:
        return [best_index]
    if hint.start == 0.0 and hint.end is None and subtitles:
        return [0]
    return []


def _extract_hint_embedding(audio, embedder, hint, sample_rate=SAMPLE_RATE):
    duration = len(audio) / sample_rate
    if hint.end is not None:
        start_s = max(0.0, hint.start)
        end_s = min(duration, hint.end)
    else:
        start_s = max(0.0, hint.start - HINT_PAD_BEFORE)
        end_s = min(duration, hint.start + HINT_PAD_AFTER)
    if end_s - start_s < MIN_EMBEDDING_DURATION:
        return None
    start_sample = int(start_s * sample_rate)
    end_sample = int(end_s * sample_rate)
    return embedder.embed_slice(audio[start_sample:end_sample], sample_rate=sample_rate)


def _assign_short_segments(subtitles, segment_clusters):
    if all(cluster is not None for cluster in segment_clusters):
        return list(segment_clusters)

    known = [index for index, cluster in enumerate(segment_clusters) if cluster is not None]
    if not known:
        return [0] * len(subtitles)

    resolved = list(segment_clusters)
    for index, cluster in enumerate(resolved):
        if cluster is not None:
            continue
        midpoint = (subtitles[index][0] + subtitles[index][1]) / 2.0
        prev_known = [k for k in known if k < index]
        next_known = [k for k in known if k > index]
        if prev_known and next_known and resolved[prev_known[-1]] == resolved[next_known[0]]:
            resolved[index] = resolved[prev_known[-1]]
            continue
        nearest = min(
            known,
            key=lambda k: abs(((subtitles[k][0] + subtitles[k][1]) / 2.0) - midpoint),
        )
        resolved[index] = resolved[nearest]
    return resolved


def diarize_subtitles(
    audio,
    subtitles,
    embedder,
    *,
    style="names",
    num_speakers=None,
    custom_names=(),
    hints=(),
    auto_detect_names=True,
    threshold=DEFAULT_SIMILARITY_THRESHOLD,
    on_progress=None,
    is_cancelled=None,
):
    """Assign speaker IDs and names to Whisper subtitle segments."""
    if style not in SPEAKER_STYLES:
        raise ValueError(f"Estilo de interlocutores inválido: {style!r}.")
    if num_speakers is not None and num_speakers < 1:
        raise ValueError("El número de interlocutores debe ser mayor o igual a 1.")
    if not subtitles:
        return [], []

    parsed_hints = [parse_speaker_hint(item) for item in hints]
    parsed_custom_names = parse_speaker_names(custom_names)

    valid_indices = []
    valid_embeddings = []
    total = len(subtitles)
    for index, (start, end, _) in enumerate(subtitles):
        if is_cancelled is not None and is_cancelled():
            return [], []
        start_sample = max(0, int(start * SAMPLE_RATE))
        end_sample = min(len(audio), int(end * SAMPLE_RATE))
        if (end_sample - start_sample) / SAMPLE_RATE >= MIN_EMBEDDING_DURATION:
            valid_indices.append(index)
            valid_embeddings.append(embedder.embed_slice(audio[start_sample:end_sample], sample_rate=SAMPLE_RATE))
        if on_progress is not None:
            on_progress(index + 1, total)

    if not valid_embeddings:
        # Fallback if every single subtitle was shorter than MIN_EMBEDDING_DURATION.
        valid_indices = list(range(len(subtitles)))
        for start, end, _ in subtitles:
            start_sample = max(0, int(start * SAMPLE_RATE))
            end_sample = min(len(audio), max(start_sample + 1, int(end * SAMPLE_RATE)))
            valid_embeddings.append(embedder.embed_slice(audio[start_sample:end_sample], sample_rate=SAMPLE_RATE))

    sub_to_valid = {sub_idx: val_idx for val_idx, sub_idx in enumerate(valid_indices)}

    # Group hints by speaker name (case-insensitive) to build constraints & voiceprints.
    hint_groups = {}
    hint_display_names = {}
    hint_vectors = {}
    for hint in parsed_hints:
        key = hint.name.lower()
        hint_display_names.setdefault(key, hint.name)
        matched_valid = [
            sub_to_valid[sub_idx]
            for sub_idx in _hint_segment_indices(subtitles, hint)
            if sub_idx in sub_to_valid
        ]
        hint_groups.setdefault(key, set()).update(matched_valid)

        skip_leading_silence = (
            hint.start == 0.0
            and hint.end is None
            and bool(matched_valid)
            and subtitles[0][0] > HINT_PAD_AFTER
        )
        if not skip_leading_silence:
            vector = _extract_hint_embedding(audio, embedder, hint)
            if vector is not None:
                hint_vectors.setdefault(key, []).append(vector)

    must_link_groups = [sorted(indices) for indices in hint_groups.values() if len(indices) >= 2]
    cannot_link_pairs = []
    group_keys = list(hint_groups.keys())
    for left_pos, left_key in enumerate(group_keys):
        for right_key in group_keys[left_pos + 1:]:
            for left_idx in hint_groups[left_key]:
                for right_idx in hint_groups[right_key]:
                    if left_idx != right_idx:
                        cannot_link_pairs.append((left_idx, right_idx))

    effective_num_speakers = num_speakers
    if effective_num_speakers is not None and len(hint_display_names) > effective_num_speakers:
        effective_num_speakers = len(hint_display_names)

    valid_labels = cluster_embeddings(
        valid_embeddings,
        num_speakers=effective_num_speakers,
        threshold=threshold,
        must_link_groups=must_link_groups,
        cannot_link_pairs=cannot_link_pairs,
    )

    segment_clusters = [None] * len(subtitles)
    for val_idx, label in enumerate(valid_labels):
        segment_clusters[valid_indices[val_idx]] = label
    resolved_clusters = _assign_short_segments(subtitles, segment_clusters)

    # Order clusters by their first appearance in the transcript.
    first_appearance = {}
    for seg_idx, cluster in enumerate(resolved_clusters):
        first_appearance.setdefault(cluster, seg_idx)
    ordered_clusters = sorted(first_appearance, key=lambda cluster: first_appearance[cluster])
    cluster_remap = {old: new for new, old in enumerate(ordered_clusters)}
    resolved_clusters = [cluster_remap[cluster] for cluster in resolved_clusters]

    # Compute cluster centroids from valid embeddings for hint matching.
    cluster_members = {}
    for val_idx, old_label in enumerate(valid_labels):
        new_label = cluster_remap[old_label]
        cluster_members.setdefault(new_label, []).append(valid_embeddings[val_idx])
    cluster_centroids = {
        cluster: _l2_normalize(np.mean(vectors, axis=0))
        for cluster, vectors in cluster_members.items()
    }

    # Match timestamp hints to clusters (preferring direct overlap + cosine similarity).
    assigned_names = {}
    assigned_sources = {}
    used_lower = set()
    if hint_display_names:
        candidates = []
        for key, display_name in hint_display_names.items():
            anchor_vectors = list(hint_vectors.get(key, ()))
            for val_idx in hint_groups.get(key, ()):
                anchor_vectors.append(valid_embeddings[val_idx])
            if not anchor_vectors:
                continue
            anchor_centroid = _l2_normalize(np.mean(anchor_vectors, axis=0))
            direct_clusters = {
                cluster_remap[valid_labels[val_idx]]
                for val_idx in hint_groups.get(key, ())
            }
            for cluster, centroid in cluster_centroids.items():
                similarity = float(np.dot(anchor_centroid, centroid))
                score = similarity + (1.0 if cluster in direct_clusters else 0.0)
                candidates.append((score, key, display_name, cluster))

        candidates.sort(key=lambda item: item[0], reverse=True)
        matched_keys = set()
        for _, key, display_name, cluster in candidates:
            if key in matched_keys or cluster in assigned_names:
                continue
            assigned_names[cluster] = display_name
            assigned_sources[cluster] = "hint"
            matched_keys.add(key)
            used_lower.add(display_name.lower())

    # Optional self-introduction detection for clusters not named by hints.
    num_clusters = len(ordered_clusters)
    if auto_detect_names:
        for cluster in range(num_clusters):
            if cluster in assigned_names:
                continue
            cluster_texts = [
                subtitles[index][2]
                for index, item_cluster in enumerate(resolved_clusters)
                if item_cluster == cluster
            ]
            detected = detect_self_introduction(cluster_texts)
            if detected and detected.lower() not in used_lower:
                assigned_names[cluster] = detected
                assigned_sources[cluster] = "intro"
                used_lower.add(detected.lower())

    # Estimate voice pitch class per cluster for gender-aware generic naming.
    cluster_intervals = {cluster: [] for cluster in range(num_clusters)}
    for (start, end, _), cluster in zip(subtitles, resolved_clusters):
        cluster_intervals[cluster].append((start, end))
    cluster_genders = {
        cluster: estimate_speaker_gender(audio, cluster_intervals[cluster])
        for cluster in range(num_clusters)
    }

    # Assign remaining clusters from custom names, then selected naming style.
    remaining_custom = [name for name in parsed_custom_names if name.lower() not in used_lower]
    custom_cursor = 0
    for cluster in range(num_clusters):
        if cluster in assigned_names:
            continue
        if custom_cursor < len(remaining_custom):
            name = remaining_custom[custom_cursor]
            custom_cursor += 1
            assigned_names[cluster] = name
            assigned_sources[cluster] = "custom"
            used_lower.add(name.lower())
        else:
            name = preset_name(style, cluster, used_lower, gender=cluster_genders[cluster])
            assigned_names[cluster] = name
            assigned_sources[cluster] = "preset"
            used_lower.add(name.lower())

    # Build output segments & speaker summaries.
    diarized_segments = []
    speaker_stats = {}
    for (start, end, text), cluster in zip(subtitles, resolved_clusters):
        speaker_id = f"spk_{cluster}"
        diarized_segments.append((start, end, text, speaker_id))
        stats = speaker_stats.get(speaker_id)
        if stats is None:
            speaker_stats[speaker_id] = {
                "id": speaker_id,
                "name": assigned_names[cluster],
                "source": assigned_sources[cluster],
                "gender": cluster_genders[cluster],
                "count": 1,
                "first_time": start,
                "sample": text,
            }
        else:
            stats["count"] += 1

    speakers = [speaker_stats[f"spk_{cluster}"] for cluster in range(num_clusters)]
    return diarized_segments, speakers
