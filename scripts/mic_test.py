"""scripts/mic_test.py — real-time microphone level meter.

Run with:  uv run python scripts/mic_test.py
Press Ctrl+C to stop.
"""
import sys
import time

import numpy as np

sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent.parent))

from dory.audio.capture import MicrophoneSource


def _bar(rms: float, width: int = 40) -> str:
    filled = int(min(rms / 32768.0, 1.0) * width)
    return "[" + "#" * filled + "-" * (width - filled) + "]"


def main() -> None:
    print("Microphone level meter — Ctrl+C to stop\n")
    try:
        with MicrophoneSource(chunk_frames=1024) as src:
            while True:
                chunk = src.read_chunk()
                rms = float(np.sqrt(np.mean(chunk.astype(np.float32) ** 2)))
                print(f"\r{_bar(rms)}  RMS={rms:6.0f}", end="", flush=True)
                time.sleep(0.05)
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main()
