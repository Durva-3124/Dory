"""Audio capture: microphone source and WAV-file source for tests.

All audio is 16 kHz mono int16. Buffers are never written to disk.
"""
from __future__ import annotations

import collections
import threading
import time
import wave
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Iterator

import numpy as np

SAMPLE_RATE = 16_000
CHANNELS = 1
DTYPE = "int16"
RING_SECONDS = 3
RING_FRAMES = SAMPLE_RATE * RING_SECONDS  # 48 000 samples


class AudioSource(ABC):
    """Interface consumed by VAD and tests."""

    sample_rate: int = SAMPLE_RATE

    @abstractmethod
    def read_chunk(self) -> np.ndarray:
        """Return the next chunk as a 1-D int16 array. Blocks until data is ready."""

    @abstractmethod
    def close(self) -> None:
        """Release resources."""

    def __enter__(self) -> "AudioSource":
        return self

    def __exit__(self, *_: object) -> None:
        self.close()


class WavFileSource(AudioSource):
    """Replay a WAV file in fixed-size chunks. Used in tests and benchmarks."""

    def __init__(self, path: Path, chunk_frames: int = 512) -> None:
        self._wf = wave.open(str(path), "rb")
        if self._wf.getsampwidth() != 2:
            raise ValueError("WAV must be 16-bit (int16)")
        if self._wf.getnchannels() != 1:
            raise ValueError("WAV must be mono")
        self.sample_rate = self._wf.getframerate()
        self._chunk = chunk_frames

    def read_chunk(self) -> np.ndarray:
        raw = self._wf.readframes(self._chunk)
        if not raw:
            return np.zeros(self._chunk, dtype=np.int16)
        return np.frombuffer(raw, dtype=np.int16).copy()

    def close(self) -> None:
        self._wf.close()

    def chunks(self) -> Iterator[np.ndarray]:
        """Yield all chunks until EOF."""
        self._wf.rewind()
        while True:
            raw = self._wf.readframes(self._chunk)
            if not raw:
                break
            yield np.frombuffer(raw, dtype=np.int16).copy()


class MicrophoneSource(AudioSource):
    """Continuous 16 kHz mono capture with a 3-second in-memory ring buffer.

    Handles device unplug, default-device change, sleep/wake and permission
    denial by closing and reopening the stream automatically.
    """

    def __init__(self, chunk_frames: int = 512, device: int | str | None = None) -> None:
        import sounddevice as sd  # imported lazily so tests without hardware don't fail

        self._sd = sd
        self._chunk = chunk_frames
        self._device = device
        self._ring: collections.deque[np.ndarray] = collections.deque(maxlen=RING_FRAMES // chunk_frames + 1)
        self._queue: collections.deque[np.ndarray] = collections.deque()
        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._stream: sd.InputStream | None = None
        self._hw_channels: int = 1
        self._open_stream()

    # ── internal ──────────────────────────────────────────────────────────────

    def _callback(
        self,
        indata: np.ndarray,
        frames: int,
        time_info: object,
        status: object,
    ) -> None:
        # indata shape: (frames, channels) — downmix to mono
        mono = indata.mean(axis=1) if indata.ndim > 1 else indata[:, 0]
        chunk = (mono * 32767).clip(-32768, 32767).astype(np.int16)
        with self._lock:
            self._ring.append(chunk)
            self._queue.append(chunk)

    def _open_stream(self) -> None:
        try:
            # Query actual channel count for the device and use it — some
            # Windows MME devices (e.g. Realtek Array) silently produce no
            # data when channels=1 is requested against a 2-ch device.
            device_info = self._sd.query_devices(self._device, "input")
            hw_channels = int(device_info["max_input_channels"])
            self._hw_channels = max(hw_channels, 1)
            self._stream = self._sd.InputStream(
                samplerate=SAMPLE_RATE,
                channels=self._hw_channels,
                dtype="float32",
                blocksize=self._chunk,
                device=self._device,
                callback=self._callback,
            )
            self._stream.start()
        except (self._sd.PortAudioError, OSError):
            self._stream = None

    def _reopen(self) -> None:
        if self._stream is not None:
            try:
                self._stream.stop()
                self._stream.close()
            except Exception:
                pass
            self._stream = None
        time.sleep(1.0)
        self._open_stream()

    # ── public ────────────────────────────────────────────────────────────────

    def read_chunk(self) -> np.ndarray:
        """Block until the next chunk is available, reopening on errors."""
        deadline = time.monotonic() + 5.0
        while not self._stop_event.is_set():
            # Check stream health
            if self._stream is None or not self._stream.active:
                self._reopen()
                continue
            with self._lock:
                if self._queue:
                    return self._queue.popleft()
            if time.monotonic() > deadline:
                # Stalled — reopen
                self._reopen()
                deadline = time.monotonic() + 5.0
            time.sleep(0.005)
        return np.zeros(self._chunk, dtype=np.int16)

    def get_ring_buffer(self) -> np.ndarray:
        """Return a copy of the current 3-second ring buffer (newest last)."""
        with self._lock:
            return np.concatenate(list(self._ring)) if self._ring else np.zeros(0, dtype=np.int16)

    def close(self) -> None:
        self._stop_event.set()
        if self._stream is not None:
            try:
                self._stream.stop()
                self._stream.close()
            except Exception:
                pass
            self._stream = None
