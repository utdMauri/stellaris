import io
import wave

from audio import warning_wav


def test_warning_wav_format():
    data = warning_wav()
    assert isinstance(data, bytes)
    assert len(data) > 44
    assert data[:4] == b"RIFF"

    with wave.open(io.BytesIO(data), "rb") as wav:
        assert wav.getnchannels() == 1
        assert wav.getsampwidth() == 2
        assert wav.getframerate() == 16000
        assert wav.getnframes() > 0