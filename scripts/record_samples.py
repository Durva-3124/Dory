"""scripts/record_samples.py — record wake-word training samples.

Records 40 positive "hello dory" takes and 10 minutes of normal speech
(without the phrase) into %LOCALAPPDATA%\\Dory\\eval.

Usage:
    uv run python scripts/record_samples.py --mode positive   # record 40 positive clips
    uv run python scripts/record_samples.py --mode negative   # record 10 min of normal speech
    uv run python scripts/record_samples.py --mode positive --count 5  # record 5 clips

Each positive clip: press Enter to start, speak "hello dory", press Enter to stop.
Each negative clip: press Enter to start a 60-second continuous recording.

Files are saved as 16 kHz mono 16-bit WAV:
  positive/  NNNN_<condition>.wav   (e.g. 0001_near_quiet.wav)
  negative/  NNNN.wav
"""
from __future__ import annotations

import argparse
import os
import pathlib
import sys
import wave

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))

SAMPLE_RATE = 16_000
CHANNELS = 1
DTYPE = "int16"

EVAL_DIR = pathlib.Path(os.environ["LOCALAPPDATA"]) / "Dory" / "eval"
POS_DIR = EVAL_DIR / "positive"
NEG_DIR = EVAL_DIR / "negative"

CONDITIONS = ["near_quiet", "near_fan", "far_quiet", "far_fan"]  # 10 clips each = 40 total


def _save_wav(path: pathlib.Path, samples: np.ndarray) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(CHANNELS)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(samples.astype(np.int16).tobytes())
    print(f"  Saved {path.name}  ({len(samples)/SAMPLE_RATE:.2f}s, {path.stat().st_size//1024} KB)")


def _record_until_enter(label: str) -> np.ndarray:
    """Record from the default mic until the user presses Enter."""
    import sounddevice as sd

    buf: list[np.ndarray] = []
    device_info = sd.query_devices(None, "input")
    hw_ch = int(device_info["max_input_channels"])

    def _cb(indata: np.ndarray, frames: int, t: object, status: object) -> None:
        mono = indata.mean(axis=1) if indata.ndim > 1 else indata[:, 0]
        buf.append((mono * 32767).clip(-32768, 32767).astype(np.int16).copy())

    print(f"\n  {label}")
    print("  Press Enter to START recording...", end="", flush=True)
    input()
    with sd.InputStream(samplerate=SAMPLE_RATE, channels=hw_ch, dtype="float32",
                        blocksize=512, callback=_cb):
        print("  Recording... press Enter to STOP.", end="", flush=True)
        input()
    return np.concatenate(buf) if buf else np.zeros(0, dtype=np.int16)


def _record_fixed(label: str, seconds: int) -> np.ndarray:
    """Record for a fixed number of seconds."""
    import sounddevice as sd

    device_info = sd.query_devices(None, "input")
    hw_ch = int(device_info["max_input_channels"])
    frames = seconds * SAMPLE_RATE

    print(f"\n  {label}")
    print(f"  Press Enter to start {seconds}s recording...", end="", flush=True)
    input()
    print(f"  Recording {seconds}s ...", flush=True)
    data = sd.rec(frames, samplerate=SAMPLE_RATE, channels=hw_ch, dtype="float32")
    sd.wait()
    mono = data.mean(axis=1) if data.ndim > 1 else data[:, 0]
    return (mono * 32767).clip(-32768, 32767).astype(np.int16)


def record_positive(count: int) -> None:
    """Record `count` positive clips (default 40, 10 per condition)."""
    per_condition = max(1, count // len(CONDITIONS))
    print(f"\n=== POSITIVE CLIPS — say 'hello dory' clearly for each ===")
    print(f"Target: {per_condition} clips × {len(CONDITIONS)} conditions = {per_condition * len(CONDITIONS)} total")
    print("Conditions:", ", ".join(CONDITIONS))

    existing = sorted(POS_DIR.glob("*.wav")) if POS_DIR.exists() else []
    idx = len(existing) + 1

    for condition in CONDITIONS:
        print(f"\n--- Condition: {condition.replace('_', ' ')} ---")
        if "far" in condition:
            print("  Move 2–3 metres from the mic.")
        if "fan" in condition:
            print("  Turn on a fan or background noise source.")
        for _ in range(per_condition):
            samples = _record_until_enter(f"Clip {idx:04d} — say 'hello dory'")
            if len(samples) < SAMPLE_RATE // 2:
                print("  Too short — skipping.")
                continue
            path = POS_DIR / f"{idx:04d}_{condition}.wav"
            _save_wav(path, samples)
            idx += 1

    total = len(list(POS_DIR.glob("*.wav")))
    print(f"\nDone. {total} positive clips saved to {POS_DIR}")


def record_negative(minutes: int = 10) -> None:
    """Record `minutes` minutes of normal speech without 'hello dory'."""
    print(f"\n=== NEGATIVE CLIPS — {minutes} minutes of normal speech ===")
    print("Talk normally. Do NOT say 'hello dory'. Each clip is 60 seconds.")

    existing = sorted(NEG_DIR.glob("*.wav")) if NEG_DIR.exists() else []
    idx = len(existing) + 1

    for i in range(minutes):
        samples = _record_fixed(f"Negative clip {idx:04d} ({i+1}/{minutes})", seconds=60)
        path = NEG_DIR / f"{idx:04d}.wav"
        _save_wav(path, samples)
        idx += 1

    total = len(list(NEG_DIR.glob("*.wav")))
    print(f"\nDone. {total} negative clips saved to {NEG_DIR}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Record wake-word training samples")
    parser.add_argument("--mode", choices=["positive", "negative"], required=True)
    parser.add_argument("--count", type=int, default=40,
                        help="Number of positive clips (default 40)")
    parser.add_argument("--minutes", type=int, default=10,
                        help="Minutes of negative speech (default 10)")
    args = parser.parse_args()

    if args.mode == "positive":
        record_positive(args.count)
    else:
        record_negative(args.minutes)


if __name__ == "__main__":
    main()
