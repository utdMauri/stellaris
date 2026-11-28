import io
import wave
import numpy as np


def warning_wav() -> bytes:
    """Genera un aviso sonoro WAV de dos tonos para alertas de bloqueo."""
    fs = 16000
    t = np.arange(int(fs * 0.25)) / fs
    tone = 0.25 * np.sin(2.0 * np.pi * 660.0 * t) * np.hanning(len(t))
    silence = np.zeros(int(fs * 0.12))
    audio = np.concatenate([tone, silence, tone])

    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(fs)
        w.writeframes((audio * 32767).astype("<i2").tobytes())
    return buf.getvalue()