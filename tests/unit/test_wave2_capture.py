"""tests/unit/test_wave2_capture.py — P13 microphone capture tests."""
from __future__ import annotations

import threading
import time
from pathlib import Path
from unittest.mock import MagicMock

import numpy as np
import pytest

from tests.fixtures.audio import silence, tone, write_wav
from dory.audio.capture import (
    RING_FRAMES,
    SAMPLE_RATE,
    AudioSource,
    MicrophoneSource,
    WavFileSource,
)


# ── fixtures ──────────────────────────────────────────────────────────────────

@pytest.fixture()
def silence_wav(tmp_path: Path) -> Path:
    p = tmp_path / "silence.wav"
    write_wav(p, silence(1.0))
    return p


@pytest.fixture()
def tone_wav(tmp_path: Path) -> Path:
    p = tmp_path / "tone.wav"
    write_wav(p, tone(440.0, 2.0))
    return p


# ── WavFileSource ─────────────────────────────────────────────────────────────

def test_wav_source_is_audio_source(silence_wav: Path) -> None:
    src = WavFileSource(silence_wav)
    assert isinstance(src, AudioSource)
    src.close()


def test_wav_source_sample_rate(silence_wav: Path) -> None:
    with WavFileSource(silence_wav) as src:
        assert src.sample_rate == SAMPLE_RATE


def test_wav_source_read_chunk_dtype(silence_wav: Path) -> None:
    with WavFileSource(silence_wav) as src:
        chunk = src.read_chunk()
    assert chunk.dtype == np.int16


def test_wav_source_read_chunk_shape(silence_wav: Path) -> None:
    with WavFileSource(silence_wav, chunk_frames=512) as src:
        chunk = src.read_chunk()
    assert chunk.ndim == 1
    assert len(chunk) == 512


def test_wav_source_silence_is_zero(silence_wav: Path) -> None:
    with WavFileSource(silence_wav) as src:
        chunk = src.read_chunk()
    assert np.all(chunk == 0)


def test_wav_source_tone_nonzero(tone_wav: Path) -> None:
    with WavFileSource(tone_wav) as src:
        chunk = src.read_chunk()
    assert np.any(chunk != 0)


def test_wav_source_chunks_iterator(tone_wav: Path) -> None:
    with WavFileSource(tone_wav, chunk_frames=512) as src:
        chunks = list(src.chunks())
    total = sum(len(c) for c in chunks)
    assert total == 2 * SAMPLE_RATE  # 2 seconds


def test_wav_source_eof_returns_zeros(silence_wav: Path) -> None:
    """After EOF, read_chunk returns zeros rather than raising."""
    with WavFileSource(silence_wav, chunk_frames=512) as src:
        # drain the file
        for _ in range(100):
            src.read_chunk()
        chunk = src.read_chunk()
    assert chunk.dtype == np.int16
    assert len(chunk) == 512


def test_wav_source_rejects_stereo(tmp_path: Path) -> None:
    import wave
    p = tmp_path / "stereo.wav"
    with wave.open(str(p), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(b"\x00" * 64)
    with pytest.raises(ValueError, match="mono"):
        WavFileSource(p)


def test_wav_source_rejects_8bit(tmp_path: Path) -> None:
    import wave
    p = tmp_path / "8bit.wav"
    with wave.open(str(p), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(1)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(b"\x80" * 64)
    with pytest.raises(ValueError, match="16-bit"):
        WavFileSource(p)


# ── ring buffer constant ───────────────────────────────────────────────────────

def test_ring_frames_is_3_seconds() -> None:
    assert RING_FRAMES == SAMPLE_RATE * 3


# ── MicrophoneSource (mocked sounddevice) ─────────────────────────────────────

def _make_mock_sd(active: bool = True) -> MagicMock:
    """Return a mock sounddevice module."""
    sd = MagicMock()
    sd.PortAudioError = OSError

    stream = MagicMock()
    stream.active = active
    sd.InputStream.return_value = stream
    return sd


def test_microphone_source_opens_stream() -> None:
    import collections, threading

    sd = _make_mock_sd()
    src = MicrophoneSource.__new__(MicrophoneSource)
    src._sd = sd
    src._chunk = 512
    src._device = None
    src._ring = collections.deque(maxlen=100)
    src._queue = collections.deque()
    src._lock = threading.Lock()
    src._stop_event = threading.Event()
    src._stream = None
    src._open_stream()

    sd.InputStream.assert_called_once()
    call_kwargs = sd.InputStream.call_args.kwargs
    assert call_kwargs["samplerate"] == SAMPLE_RATE
    assert call_kwargs["channels"] == 1


def test_microphone_source_close_stops_stream() -> None:
    import collections, threading

    sd = _make_mock_sd()
    stream = sd.InputStream.return_value
    stream.active = True

    src = MicrophoneSource.__new__(MicrophoneSource)
    src._sd = sd
    src._chunk = 512
    src._device = None
    src._ring = collections.deque(maxlen=100)
    src._queue = collections.deque()
    src._lock = threading.Lock()
    src._stop_event = threading.Event()
    src._stream = stream

    src.close()

    stream.stop.assert_called_once()
    stream.close.assert_called_once()
    assert src._stop_event.is_set()


def test_microphone_source_get_ring_buffer_empty() -> None:
    import collections, threading

    src = MicrophoneSource.__new__(MicrophoneSource)
    src._ring = collections.deque(maxlen=100)
    src._lock = threading.Lock()

    buf = src.get_ring_buffer()
    assert isinstance(buf, np.ndarray)
    assert len(buf) == 0


def test_microphone_source_get_ring_buffer_content() -> None:
    import collections, threading

    src = MicrophoneSource.__new__(MicrophoneSource)
    src._ring = collections.deque(maxlen=100)
    src._lock = threading.Lock()

    chunk = np.ones(512, dtype=np.int16)
    src._ring.append(chunk)
    src._ring.append(chunk)

    buf = src.get_ring_buffer()
    assert len(buf) == 1024
    assert np.all(buf == 1)


def test_microphone_source_callback_fills_queue() -> None:
    import collections, threading

    src = MicrophoneSource.__new__(MicrophoneSource)
    src._ring = collections.deque(maxlen=100)
    src._queue = collections.deque()
    src._lock = threading.Lock()

    # Simulate callback: float32 indata shaped (512, 1)
    indata = np.ones((512, 1), dtype=np.float32) * 0.5
    src._callback(indata, 512, None, None)

    assert len(src._queue) == 1
    chunk = src._queue[0]
    assert chunk.dtype == np.int16
    assert len(chunk) == 512


def test_microphone_source_read_chunk_returns_queued_data() -> None:
    import collections, threading

    src = MicrophoneSource.__new__(MicrophoneSource)
    src._sd = _make_mock_sd()
    src._chunk = 512
    src._ring = collections.deque(maxlen=100)
    src._queue = collections.deque()
    src._lock = threading.Lock()
    src._stop_event = threading.Event()
    src._stream = src._sd.InputStream.return_value
    src._stream.active = True

    expected = np.arange(512, dtype=np.int16)
    src._queue.append(expected)

    result = src.read_chunk()
    np.testing.assert_array_equal(result, expected)


def test_microphone_source_read_chunk_stops_on_event() -> None:
    """read_chunk returns zeros when stop_event is set."""
    import collections, threading

    src = MicrophoneSource.__new__(MicrophoneSource)
    src._sd = _make_mock_sd()
    src._chunk = 512
    src._ring = collections.deque(maxlen=100)
    src._queue = collections.deque()
    src._lock = threading.Lock()
    src._stop_event = threading.Event()
    src._stream = src._sd.InputStream.return_value
    src._stream.active = True

    src._stop_event.set()
    result = src.read_chunk()
    assert result.dtype == np.int16
    assert len(result) == 512
    assert np.all(result == 0)


def test_microphone_source_reopen_on_inactive_stream() -> None:
    """When stream goes inactive, _reopen is called and a new stream is opened."""
    import collections, threading

    sd = _make_mock_sd(active=False)
    inactive_stream = sd.InputStream.return_value
    inactive_stream.active = False

    active_stream = MagicMock()
    active_stream.active = True
    # First _open_stream call (during reopen) returns active_stream
    sd.InputStream.side_effect = [active_stream]

    src = MicrophoneSource.__new__(MicrophoneSource)
    src._sd = sd
    src._chunk = 512
    src._device = None
    src._ring = collections.deque(maxlen=100)
    src._queue = collections.deque()
    src._lock = threading.Lock()
    src._stop_event = threading.Event()
    src._stream = inactive_stream

    expected = np.ones(512, dtype=np.int16)

    def _inject_after_reopen() -> None:
        time.sleep(0.2)
        with src._lock:
            src._queue.append(expected)

    t = threading.Thread(target=_inject_after_reopen, daemon=True)
    t.start()

    result = src.read_chunk()

    assert result.dtype == np.int16
    assert np.all(result == 1)
    t.join(timeout=1)
