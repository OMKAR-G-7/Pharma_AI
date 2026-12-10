from pathlib import Path
from threading import Lock, Timer
import gc
from io import BytesIO
import av
import numpy as np


from faster_whisper import WhisperModel
from time import perf_counter


BASE_DIR = Path(__file__).resolve().parents[2]

MODEL_DIR = BASE_DIR / "data" / "whisper_models"

MAX_AUDIO_SIZE = 5 * 1024 * 1024

MAX_AUDIO_DURATION = 30

SUPPORTED_LANGUAGES = {
    "en",
    "hi",
    "mr"
}

_model = None

_model_lock = Lock()

_idle_timer = None

_idle_generation = 0

MODEL_IDLE_TIMEOUT = 180


def release_idle_model(generation):

    global _model
    global _idle_timer

    with _model_lock:

        if generation != _idle_generation:

            return

        if _model is not None:

            _model = None

            gc.collect()

            print(
                "[MEMORY] Idle Whisper model released."
            )

        _idle_timer = None


def schedule_model_release():

    global _idle_timer
    global _idle_generation

    _idle_generation += 1

    if _idle_timer is not None:

        _idle_timer.cancel()

    _idle_timer = Timer(
        MODEL_IDLE_TIMEOUT,
        release_idle_model,
        args=(_idle_generation,)
    )

    _idle_timer.daemon = True

    _idle_timer.start()


def get_speech_model():

    global _model

    if _model is None:

        _model = WhisperModel(
            "base",
            device="cpu",
            compute_type="int8",
            cpu_threads=2,
            num_workers=1,
            download_root=str(MODEL_DIR),
            local_files_only=True
        )

    return _model


def decode_audio_compatible(audio_bytes: bytes):

    frames = []
    total_samples = 0

    sampling_rate = 16000

    max_samples = (
        MAX_AUDIO_DURATION * sampling_rate
    )

    with av.open(
        BytesIO(audio_bytes),
        mode="r"
    ) as container:

        if not container.streams.audio:
            raise ValueError("No audio stream found.")

        resampler = av.AudioResampler(
            format="s16",
            layout="mono",
            rate=sampling_rate
        )

        def collect(frame):

            nonlocal total_samples

            samples = frame.to_ndarray().flatten()

            total_samples += samples.size

            if total_samples > max_samples:

                raise ValueError(
                    "Please keep voice commands "
                    "under 30 seconds."
                )

            frames.append(samples)

        for frame in container.decode(audio=0):

            for resampled in resampler.resample(frame):

                collect(resampled)

        for resampled in resampler.resample(None):

            collect(resampled)

    if not frames:

        raise ValueError("No valid audio was detected.")

    audio = np.concatenate(frames)

    return audio.astype(np.float32) / 32768.0

def transcribe_audio(
    audio_bytes: bytes,
    language: str = "en"
):

    if not audio_bytes:

        raise ValueError("No audio was received.")

    if len(audio_bytes) > MAX_AUDIO_SIZE:

        raise ValueError("Audio exceeds the 5 MB limit.")

    if language not in SUPPORTED_LANGUAGES:

        raise ValueError("Unsupported language.")

    requested_at = perf_counter()

    with _model_lock:

        started = perf_counter()

        queue_time = started - requested_at

        audio = decode_audio_compatible(audio_bytes)

        duration = len(audio) / 16000

        print("\n===== AUDIO DIAGNOSTICS =====")
        print("Duration:", round(duration, 2))
        print("Samples:", len(audio))
        print("Peak volume:", float(np.max(np.abs(audio))))
        print("RMS volume:", float(np.sqrt(np.mean(audio ** 2))))
        print("=============================\n")

        model = get_speech_model()

        segments, info = model.transcribe(
            audio,
            language=language,
            task="transcribe",
            beam_size=3,
            vad_filter=True,
            vad_parameters={
                "min_silence_duration_ms": 500,
                "speech_pad_ms": 400
            },
            condition_on_previous_text=False,
            temperature=0.0,
            initial_prompt=(
                "Pharmacy shopping conversation. "
                "Medicine names include Paracetamol, Dolo, "
                "Crocin, Cetirizine, Azithromycin, "
                "Amoxicillin, Ibuprofen, Pantoprazole, "
                "Metformin, Aqualibra and DEMO Paracetamol. "
                "Medicine strengths include 250 mg, 500 mg "
                "and 650 mg. Tablets, capsules, strips, "
                "prescription, quantity, cart and checkout. "
                "Common shopping commands include show my cart, "
                "view my cart, add medicines, remove medicines, "
                "continue shopping, checkout later, retry checkout, "
                "proceed to checkout and confirm payment."
            ) if language == "en" else None,
        )

        text = " ".join(
            segment.text.strip()
            for segment in segments
        ).strip()

        elapsed = perf_counter() - started

        real_time_factor = (
            elapsed / duration
            if duration > 0
            else 0
        )

        print(
            f"[PERFORMANCE] Whisper: "
            f"{elapsed:.2f} seconds | "
            f"Audio: {duration:.2f} seconds | "
            f"Queue: {queue_time:.2f} seconds | "
            f"RTF: {real_time_factor:.2f}"
        )

        schedule_model_release()

        return {
            "text": text,
            "language": info.language,
            "duration": round(duration, 2)
        }