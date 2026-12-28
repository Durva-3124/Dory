"""scripts/download_vad_model.py — download and verify the Silero VAD ONNX model.

Run with:  uv run python scripts/download_vad_model.py
Model is saved to %LOCALAPPDATA%\\Dory\\models\\silero_vad.onnx
"""
import hashlib
import os
import pathlib
import urllib.request

MODEL_URL = "https://github.com/snakers4/silero-vad/raw/master/src/silero_vad/data/silero_vad.onnx"
MODEL_SHA256 = "f6f4407b41e05e277e7f5cfd9b9ae957b1dfe763c6076a934734c0b448e09b31"
MODEL_SIZE = 2_204_103  # bytes


def main() -> None:
    dest = pathlib.Path(os.environ["LOCALAPPDATA"]) / "Dory" / "models" / "silero_vad.onnx"
    dest.parent.mkdir(parents=True, exist_ok=True)

    if dest.exists():
        digest = hashlib.sha256(dest.read_bytes()).hexdigest()
        if digest == MODEL_SHA256:
            print(f"Already present and verified: {dest}")
            return
        print("Existing file has wrong checksum — re-downloading.")
        dest.unlink()

    print(f"Downloading {MODEL_URL} ...")
    urllib.request.urlretrieve(MODEL_URL, dest)

    digest = hashlib.sha256(dest.read_bytes()).hexdigest()
    if digest != MODEL_SHA256:
        dest.unlink()
        raise RuntimeError(f"Checksum mismatch!\n  got:      {digest}\n  expected: {MODEL_SHA256}")

    print(f"Saved and verified ({dest.stat().st_size:,} bytes): {dest}")


if __name__ == "__main__":
    main()
