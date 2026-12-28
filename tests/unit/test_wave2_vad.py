"""tests/unit/test_wave2_vad.py — P14 voice activity detection tests."""
from __future__ import annotations

import hashlib
import pathlib

import numpy as np
import pytest

from tests.fixtures.audio import silence, tone
from dory.audio.vad import (
    CHUNK_SAMPLES,
    MODEL_SHA256,
    SAMPLE_RATE,
    VADConfig,
    VoiceActivityDetector,
    _default_model_path,
    _to_float32,
)

MODEL_PATH = _default_model_path()
MODEL_AVAILABLE = MODEL_PATH.exists()

skip_no_model = pytest.mark.skipif(
    not MODEL_AVAILABLE,
    reason="Silero VAD model not present — run scripts/download_vad_model.py",
)


# ── helpers ───────────────────────────────────────────────────────────────────

def _feed(vad: VoiceActivityDetector, samples: np.ndarray) -> list[tuple[str, np.ndarray]]:
    """Feed samples in CHUNK_SAMPLES chunks, collect all events."""
    events = []
    for i in range(0, len(samples), CHUNK_SAMPLES):
        chunk = samples[i : i + CHUNK_SAMPLES]
        if len(chunk) < CHUNK_SAMPLES:
            chunk = np.pad(chunk, (0, CHUNK_SAMPLES - len(chunk)))
        for ev in vad.process(chunk):
            events.append((ev[0], ev[1]))
    return events


def _make_vad_mocked(**kwargs: object) -> VoiceActivityDetector:
    """Create a VAD using the real model file, then override _infer for logic tests."""
    cfg = VADConfig(**kwargs)  # type: ignore[arg-type]
    return VoiceActivityDetector(model_path=MODEL_PATH, config=cfg)


def _set_prob(vad: VoiceActivityDetector, prob: float) -> None:
    """Patch _infer to always return a fixed probability."""
    vad._infer = lambda chunk: prob  # type: ignore[method-assign]


def _set_probs(vad: VoiceActivityDetector, probs: list[float]) -> None:
    """Patch _infer to return successive probabilities from a list."""
    it = iter(probs)
    vad._infer = lambda chunk: next(it, 0.0)  # type: ignore[method-assign]


# ── model integrity ───────────────────────────────────────────────────────────

@skip_no_model
def test_model_checksum_correct() -> None:
    digest = hashlib.sha256(MODEL_PATH.read_bytes()).hexdigest()
    assert digest == MODEL_SHA256


@skip_no_model
def test_corrupt_model_raises(tmp_path: pathlib.Path) -> None:
    bad = tmp_path / "bad.onnx"
    bad.write_bytes(b"not a real model")
    with pytest.raises(RuntimeError, match="checksum mismatch"):
        VoiceActivityDetector(model_path=bad)


# ── float32 conversion ────────────────────────────────────────────────────────

def test_to_float32_from_int16() -> None:
    arr = np.array([0, 16384, -16384, 32767], dtype=np.int16)
    out = _to_float32(arr)
    assert out.dtype == np.float32
    assert abs(out[1] - 0.5) < 0.01


def test_to_float32_passthrough() -> None:
    arr = np.ones(4, dtype=np.float32)
    out = _to_float32(arr)
    assert out is arr


# ── silence produces no events ────────────────────────────────────────────────

def test_silence_no_events() -> None:
    vad = _make_vad_mocked(threshold=0.5)
    _set_prob(vad, 0.1)  # always below threshold
    events = _feed(vad, silence(3.0))
    assert events == []


# ── speech produces start then end ───────────────────────────────────────────

def test_speech_emits_start_and_end() -> None:
    vad = _make_vad_mocked(threshold=0.5, end_silence_ms=800)
    # 1 s silence (low prob) + 2 s speech (high prob) + 1 s silence (low prob)
    n_silence = SAMPLE_RATE // CHUNK_SAMPLES          # 1 s worth of chunks
    n_speech  = 2 * SAMPLE_RATE // CHUNK_SAMPLES      # 2 s
    n_end     = SAMPLE_RATE // CHUNK_SAMPLES           # 1 s
    probs = [0.1] * n_silence + [0.9] * n_speech + [0.1] * n_end
    _set_probs(vad, probs)
    audio = np.concatenate([silence(1.0), tone(440.0, 2.0), silence(1.0)])
    events = _feed(vad, audio)
    types = [e[0] for e in events]
    assert "speech_start" in types
    assert "speech_end" in types
    assert types.index("speech_start") < types.index("speech_end")


def test_speech_end_audio_is_ndarray() -> None:
    vad = _make_vad_mocked(threshold=0.5, end_silence_ms=800)
    n_speech = 2 * SAMPLE_RATE // CHUNK_SAMPLES
    n_end    = SAMPLE_RATE // CHUNK_SAMPLES
    _set_probs(vad, [0.9] * n_speech + [0.1] * n_end)
    audio = np.concatenate([tone(440.0, 2.0), silence(1.0)])
    events = _feed(vad, audio)
    end_events = [e for e in events if e[0] == "speech_end"]
    assert len(end_events) >= 1
    seg = end_events[0][1]
    assert isinstance(seg, np.ndarray)


# ── pre-roll is included in speech_start audio ───────────────────────────────

def test_pre_roll_included_in_start() -> None:
    vad = _make_vad_mocked(threshold=0.5, pre_roll_ms=300, end_silence_ms=800)
    n_pre    = SAMPLE_RATE // CHUNK_SAMPLES  # 1 s of silence before speech
    n_speech = 2 * SAMPLE_RATE // CHUNK_SAMPLES
    n_end    = SAMPLE_RATE // CHUNK_SAMPLES
    _set_probs(vad, [0.1] * n_pre + [0.9] * n_speech + [0.1] * n_end)
    audio = np.concatenate([silence(1.0), tone(440.0, 2.0), silence(1.0)])
    events = _feed(vad, audio)
    start_events = [e for e in events if e[0] == "speech_start"]
    assert len(start_events) >= 1
    assert len(start_events[0][1]) > 0


def test_pre_roll_length() -> None:
    """speech_start audio should include at least pre_roll_ms worth of chunks."""
    pre_roll_ms = 300
    vad = _make_vad_mocked(threshold=0.5, pre_roll_ms=pre_roll_ms, end_silence_ms=800)
    n_pre    = SAMPLE_RATE // CHUNK_SAMPLES
    n_speech = 2 * SAMPLE_RATE // CHUNK_SAMPLES
    n_end    = SAMPLE_RATE // CHUNK_SAMPLES
    _set_probs(vad, [0.1] * n_pre + [0.9] * n_speech + [0.1] * n_end)
    audio = np.concatenate([silence(1.0), tone(440.0, 2.0), silence(1.0)])
    events = _feed(vad, audio)
    start_events = [e for e in events if e[0] == "speech_start"]
    assert len(start_events) >= 1
    # pre-roll is chunk-granular: at least floor(pre_roll_ms / chunk_ms) chunks
    chunk_ms = (CHUNK_SAMPLES * 1000) // SAMPLE_RATE
    min_chunks = max(1, pre_roll_ms // chunk_ms)
    assert len(start_events[0][1]) >= min_chunks * CHUNK_SAMPLES


# ── max duration forces speech_end ───────────────────────────────────────────

def test_max_duration_forces_end() -> None:
    max_s = 2
    vad = _make_vad_mocked(threshold=0.5, max_duration_s=max_s, end_silence_ms=800)
    # Continuous speech for 4 s — should be cut at 2 s
    n_chunks = 4 * SAMPLE_RATE // CHUNK_SAMPLES
    _set_probs(vad, [0.9] * n_chunks)
    audio = tone(440.0, 4.0)
    events = _feed(vad, audio)
    end_events = [e for e in events if e[0] == "speech_end"]
    assert len(end_events) >= 1
    seg = end_events[0][1]
    max_expected = (max_s + 1) * SAMPLE_RATE
    assert len(seg) <= max_expected


# ── end-silence window ────────────────────────────────────────────────────────

def test_end_silence_triggers_end() -> None:
    end_silence_ms = 800
    vad = _make_vad_mocked(threshold=0.5, end_silence_ms=end_silence_ms)
    n_speech = SAMPLE_RATE // CHUNK_SAMPLES
    # silence chunks needed to trigger end
    n_end = max(1, (end_silence_ms * SAMPLE_RATE) // (1000 * CHUNK_SAMPLES)) + 1
    _set_probs(vad, [0.9] * n_speech + [0.1] * n_end)
    audio = np.concatenate([tone(440.0, 1.0), silence(1.0)])
    events = _feed(vad, audio)
    assert any(e[0] == "speech_end" for e in events)


# ── reset clears state ────────────────────────────────────────────────────────

def test_reset_clears_speech_state() -> None:
    vad = _make_vad_mocked(threshold=0.5)
    n_speech = SAMPLE_RATE // CHUNK_SAMPLES
    _set_probs(vad, [0.9] * n_speech)
    _feed(vad, tone(440.0, 1.0))
    vad.reset()
    assert not vad._in_speech
    assert len(vad._speech_buf) == 0
    assert len(vad._pre_roll) == 0


# ── SPEC VOICE-04 acceptance criterion ───────────────────────────────────────

def test_voice04_acceptance_criterion() -> None:
    """VOICE-04: 3 s silence + 4 s speech + silence → exactly one start and one end."""
    n_silence = 3 * SAMPLE_RATE // CHUNK_SAMPLES
    n_speech  = 4 * SAMPLE_RATE // CHUNK_SAMPLES
    n_end     = 2 * SAMPLE_RATE // CHUNK_SAMPLES
    probs = [0.1] * n_silence + [0.9] * n_speech + [0.1] * n_end
    vad = _make_vad_mocked(
        threshold=0.5, pre_roll_ms=300, end_silence_ms=800, max_duration_s=15
    )
    _set_probs(vad, probs)
    audio = np.concatenate([silence(3.0), tone(440.0, 4.0), silence(2.0)])
    events = _feed(vad, audio)
    starts = [e for e in events if e[0] == "speech_start"]
    ends   = [e for e in events if e[0] == "speech_end"]
    assert len(starts) == 1, f"Expected 1 speech_start, got {len(starts)}"
    assert len(ends)   == 1, f"Expected 1 speech_end, got {len(ends)}"
    seg = ends[0][1]
    assert len(seg) >= SAMPLE_RATE  # at least 1 second captured


# ── live model smoke test (requires model file) ───────────────────────────────

@skip_no_model
def test_live_model_silence_gives_low_prob() -> None:
    """Verify the real model gives low probability on silence."""
    vad = VoiceActivityDetector(model_path=MODEL_PATH)
    chunk = np.zeros(CHUNK_SAMPLES, dtype=np.int16)
    prob = vad._infer(chunk.astype(np.float32) / 32768.0)
    assert prob < 0.5, f"Expected low prob on silence, got {prob}"
