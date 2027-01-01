"""scripts/eval_wake.py — Evaluate hello_dory wake word detection.

Usage:
    uv run python scripts/eval_wake.py

Reads from:
    %LOCALAPPDATA%\\Dory\\eval\\positive\\  — WAV files containing "hello dory"
    %LOCALAPPDATA%\\Dory\\eval\\negative\\  — WAV files of background audio (no phrase)

Evaluation method — continuous stream:
    Positive clips are separated by 3 s of silence and fed as one continuous
    stream to a single detector. A detection within ±2 s of a clip's centre
    counts as a hit. This matches real-world usage where the detector runs
    continuously and the mel/embedding buffers are always warm.

Reports per threshold (0.3 to 0.9):
    - Detection rate on positive clips
    - False activations per hour on negative audio

Recommends the lowest threshold that meets SPEC.md VOICE-01 targets:
    >= 90% recall, <= 1 false activation per 2 hours (0.5/hr).
"""
from __future__ import annotations

import os
import pathlib
import sys
import wave

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))

from dory.audio.wake import CHUNK_SAMPLES, WakeConfig, WakeWordDetector

EVAL_DIR = pathlib.Path(os.environ["LOCALAPPDATA"]) / "Dory" / "eval"
POS_DIR = EVAL_DIR / "positive"
NEG_DIR = EVAL_DIR / "negative"

THRESHOLDS = [round(t, 1) for t in np.arange(0.3, 1.0, 0.1)]

# SPEC.md VOICE-01 targets
TARGET_RECALL = 0.90
TARGET_MAX_FP_PER_HOUR = 0.5  # <= 1 per 2 hours

# Detection window: a trigger within this many seconds of a clip centre counts as a hit
HIT_WINDOW_S = 2.0
# Silence gap inserted between positive clips (seconds)
GAP_S = 3.0


def _load_samples(path: pathlib.Path) -> np.ndarray | None:
    """Load a mono 16-bit WAV file as int16 samples. Returns None on error."""
    with wave.open(str(path), "rb") as wf:
        if wf.getsampwidth() != 2:
            print(f"  skip {path.name}: not 16-bit")
            return None
        if wf.getnchannels() != 1:
            print(f"  skip {path.name}: not mono")
            return None
        raw = wf.readframes(wf.getnframes())
    return np.frombuffer(raw, dtype=np.int16).copy()


def _to_chunks(samples: np.ndarray) -> list[np.ndarray]:
    chunks = []
    for i in range(0, len(samples) - CHUNK_SAMPLES + 1, CHUNK_SAMPLES):
        chunks.append(samples[i : i + CHUNK_SAMPLES].copy())
    return chunks


def _eval_positive(threshold: float, clips: list[np.ndarray]) -> tuple[int, int]:
    """Continuous-stream positive eval. Returns (detected, total)."""
    sr = 16_000
    gap = np.zeros(int(GAP_S * sr), dtype=np.int16)

    # Build stream: gap | clip0 | gap | clip1 | gap | ...
    # Record the sample index of each clip's centre.
    stream_parts: list[np.ndarray] = []
    clip_centres: list[int] = []  # sample index of clip centre in stream
    cursor = 0

    # Leading gap to warm up the detector
    stream_parts.append(gap)
    cursor += len(gap)

    for clip in clips:
        centre = cursor + len(clip) // 2
        clip_centres.append(centre)
        stream_parts.append(clip)
        cursor += len(clip)
        stream_parts.append(gap)
        cursor += len(gap)

    stream = np.concatenate(stream_parts)
    chunks = _to_chunks(stream)

    det = WakeWordDetector(config=WakeConfig(threshold=threshold, cooldown_s=0.0))

    # Track which sample index each chunk starts at
    hit_window_samples = int(HIT_WINDOW_S * sr)
    hits = [False] * len(clips)

    for chunk_idx, chunk in enumerate(chunks):
        if det.process(chunk):
            trigger_sample = chunk_idx * CHUNK_SAMPLES
            # Credit the nearest clip whose centre is within the hit window
            for i, centre in enumerate(clip_centres):
                if abs(trigger_sample - centre) <= hit_window_samples:
                    hits[i] = True

    return sum(hits), len(clips)


def _eval_negative(threshold: float, clips: list[np.ndarray], total_hours: float) -> float:
    """Return false activations per hour on concatenated negative audio."""
    stream = np.concatenate(clips) if clips else np.zeros(0, dtype=np.int16)
    chunks = _to_chunks(stream)
    det = WakeWordDetector(config=WakeConfig(threshold=threshold, cooldown_s=2.0))
    fp = sum(1 for chunk in chunks if det.process(chunk))
    return fp / total_hours if total_hours > 0 else float("inf")


def main() -> None:
    if not POS_DIR.exists():
        print(f"ERROR: positive clips directory not found: {POS_DIR}")
        print("Record positive clips with scripts/record_samples.py first.")
        sys.exit(1)
    if not NEG_DIR.exists():
        print(f"ERROR: negative clips directory not found: {NEG_DIR}")
        sys.exit(1)

    pos_wavs = sorted(POS_DIR.glob("*.wav"))
    neg_wavs = sorted(NEG_DIR.glob("*.wav"))

    if not pos_wavs:
        print(f"ERROR: no WAV files in {POS_DIR}")
        sys.exit(1)
    if not neg_wavs:
        print(f"ERROR: no WAV files in {NEG_DIR}")
        sys.exit(1)

    pos_clips = [s for p in pos_wavs if (s := _load_samples(p)) is not None]
    neg_clips = [s for p in neg_wavs if (s := _load_samples(p)) is not None]

    neg_samples = sum(len(c) for c in neg_clips)
    neg_hours = neg_samples / (16_000 * 3600)

    print(f"Positive clips : {len(pos_clips)}")
    print(f"Negative audio : {neg_hours:.2f} hours ({neg_samples / 16_000:.0f} s)")
    print(f"Eval method    : continuous stream, hit window ±{HIT_WINDOW_S:.0f} s\n")

    print(f"{'Threshold':>10}  {'Detected':>10}  {'Recall':>8}  {'FP/hr':>8}  {'Meets targets':>14}")
    print("-" * 60)

    best_threshold: float | None = None

    for t in THRESHOLDS:
        detected, total = _eval_positive(t, pos_clips)
        recall = detected / total if total > 0 else 0.0
        fp_per_hr = _eval_negative(t, neg_clips, neg_hours)
        meets = recall >= TARGET_RECALL and fp_per_hr <= TARGET_MAX_FP_PER_HOUR
        flag = "YES" if meets else "no"
        print(f"{t:>10.1f}  {detected:>4}/{total:<5}  {recall:>7.1%}  {fp_per_hr:>8.2f}  {flag:>14}")
        if meets and best_threshold is None:
            best_threshold = t

    print()
    if best_threshold is not None:
        print(f"Recommended threshold: {best_threshold}")
        print(f"  Recall >= {TARGET_RECALL:.0%} and FP/hr <= {TARGET_MAX_FP_PER_HOUR} both met.")
    else:
        print("WARNING: No threshold meets both SPEC.md VOICE-01 targets.")
        print(f"  Targets: recall >= {TARGET_RECALL:.0%}, FP/hr <= {TARGET_MAX_FP_PER_HOUR}")
        print("  Consider retraining with more positive clips or harder negatives.")
        print("  Do NOT edit the targets in SPEC.md.")


if __name__ == "__main__":
    main()
