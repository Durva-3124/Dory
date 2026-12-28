"""scripts/eval_wake.py — Evaluate hello_dory wake word detection.

Usage:
    uv run python scripts/eval_wake.py

Reads from:
    %LOCALAPPDATA%\\Dory\\eval\\positive\\  — WAV files containing "hello dory"
    %LOCALAPPDATA%\\Dory\\eval\\negative\\  — WAV files of background audio (no phrase)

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


def _load_wav_chunks(path: pathlib.Path) -> list[np.ndarray]:
    """Load a WAV file and return it as a list of CHUNK_SAMPLES int16 chunks."""
    with wave.open(str(path), "rb") as wf:
        if wf.getsampwidth() != 2:
            print(f"  skip {path.name}: not 16-bit")
            return []
        if wf.getnchannels() != 1:
            print(f"  skip {path.name}: not mono")
            return []
        raw = wf.readframes(wf.getnframes())
    samples = np.frombuffer(raw, dtype=np.int16)
    chunks = []
    for i in range(0, len(samples) - CHUNK_SAMPLES + 1, CHUNK_SAMPLES):
        chunks.append(samples[i : i + CHUNK_SAMPLES].copy())
    return chunks


def _eval_positive(threshold: float, clips: list[list[np.ndarray]]) -> tuple[int, int]:
    """Return (detected, total) for positive clips at this threshold."""
    detected = 0
    silence = np.zeros(CHUNK_SAMPLES, dtype=np.int16)
    for chunks in clips:
        det = WakeWordDetector(config=WakeConfig(threshold=threshold, cooldown_s=0.0))
        # Pre-warm with 3 s of silence so the context window is full before the clip starts.
        # This mirrors real-world usage where the detector runs continuously.
        for _ in range(int(3 * 16_000 / CHUNK_SAMPLES)):
            det.process(silence)
        fired = False
        for chunk in chunks:
            if det.process(chunk):
                fired = True
                break
        if fired:
            detected += 1
    return detected, len(clips)


def _eval_negative(threshold: float, chunks: list[np.ndarray], total_hours: float) -> float:
    """Return false activations per hour on negative audio."""
    det = WakeWordDetector(config=WakeConfig(threshold=threshold, cooldown_s=2.0))
    fp = sum(1 for chunk in chunks if det.process(chunk))
    return fp / total_hours if total_hours > 0 else float("inf")


def main() -> None:
    # Load clips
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

    print(f"Positive clips: {len(pos_wavs)}")
    print(f"Negative clips: {len(neg_wavs)}")

    pos_clips = [_load_wav_chunks(p) for p in pos_wavs]
    pos_clips = [c for c in pos_clips if c]  # drop empties

    neg_chunks: list[np.ndarray] = []
    neg_samples = 0
    for p in neg_wavs:
        chunks = _load_wav_chunks(p)
        neg_chunks.extend(chunks)
        neg_samples += len(chunks) * CHUNK_SAMPLES
    neg_hours = neg_samples / (16_000 * 3600)
    print(f"Negative audio: {neg_hours:.2f} hours ({neg_samples/16000:.0f} s)\n")

    print(f"{'Threshold':>10}  {'Detected':>10}  {'Recall':>8}  {'FP/hr':>8}  {'Meets targets':>14}")
    print("-" * 60)

    best_threshold: float | None = None

    for t in THRESHOLDS:
        detected, total = _eval_positive(t, pos_clips)
        recall = detected / total if total > 0 else 0.0
        fp_per_hr = _eval_negative(t, neg_chunks, neg_hours)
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
