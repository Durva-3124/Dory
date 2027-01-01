"""Update UNDERSTAND.md with all Wave 2 progress and commit to git."""
import subprocess, os, sys

path = "d:/Dory/UNDERSTAND.md"
c = open(path, "rb").read()

replacements = [
    # Fix Decision 17 placeholder
    (
        b"Decision 17 inserted here",
        b"### Decision 17 - Train wake-word model on Google Colab, not locally\n\n"
        b"**What:** The \"hello dory\" ONNX wake-word model is trained on Google Colab (T4 GPU) "
        b"using the openWakeWord training pipeline.\n\n"
        b"**Why:** The openWakeWord automatic_model_training.ipynb notebook requires Linux "
        b"(piper-sample-generator uses espeak-ng, Linux-only), a GPU for TTS generation at "
        b"reasonable speed, and the datasets library for background audio. The local machine "
        b"has no GPU and runs Windows. Kaggle was attempted first but failed - Python 3.13 + "
        b"pyarrow 27 + datasets 2.14.6 is an incompatible combination with no viable fix. "
        b"Colab provides Python 3.13, T4 GPU, and datasets 5.0.1 + pyarrow 23 which works. "
        b"See docs/MODEL_TRAINING.md for the full setup log.",
    ),
    # Fix Part 5 header still saying 16 entries
    (
        b"These are the 16 entries in DECISIONS.md",
        b"These are the 17 entries in DECISIONS.md",
    ),
    # Update stub table rows for P13/P14/P16
    (
        b"| `dory/audio/capture.py` | Stub | Wave 2 (P13) |\n"
        b"| `dory/audio/vad.py` | Stub | Wave 2 (P14) |\n"
        b"| `dory/audio/wake.py` | Stub | Wave 2 (P16) |",
        b"| `dory/audio/capture.py` | **DONE** | Wave 2 (P13) |\n"
        b"| `dory/audio/vad.py` | **DONE** | Wave 2 (P14) |\n"
        b"| `dory/audio/wake.py` | Model training in progress | Wave 2 (P16) |",
    ),
    # Insert Wave 2 section before What is NOT built yet
    (
        b"### What is NOT built yet\n\n"
        b"Everything from Wave 2 onwards is stubbed (directory and `__init__.py` exist, no\n"
        b"implementation):\n\n"
        b"| Module | Status | Wave |",
        b"### Wave 2 - Voice pipeline (Prompts 13-18) IN PROGRESS\n\n"
        b"**P13 - Microphone capture** (dory/audio/capture.py) DONE\n\n"
        b"Implemented AudioSource ABC with WavFileSource (WAV replay for tests) and "
        b"MicrophoneSource (16 kHz mono, 3s ring buffer, auto-reopen on device errors). "
        b"Key fix: Realtek 2-channel MME mic produces silent stream when channels=1 is "
        b"requested. Fix: query max_input_channels, open with hw channel count, downmix "
        b"via indata.mean(axis=1). Float32 scaled to int16 via * 32767. "
        b"19 tests pass. Committed 4501d8f + fix 1a25f50.\n\n"
        b"**P14 - Voice activity detection** (dory/audio/vad.py) DONE\n\n"
        b"VoiceActivityDetector wrapping Silero VAD ONNX model. Inputs: input [1,N] float32, "
        b"state [2,1,128] float32, sr [] int64. VADConfig dataclass: threshold, "
        b"pre_roll_ms=300, end_silence_ms=800, max_duration_s=15. process() generator yields "
        b"(speech_start, audio) and (speech_end, audio). SHA-256 pinned. "
        b"Key insight: Silero gives ~0.04 prob on pure tones - tests mock _infer with "
        b"controlled probabilities. 14 tests pass. Committed 0f9fff9.\n\n"
        b"**P15 - Wake word data collection** DONE\n\n"
        b"Recorded 40 positive clips (hello dory) across 4 conditions x 10 clips "
        b"(near_quiet, near_fan, far_quiet, far_fan) + 10 negative x 60s ambient noise. "
        b"Saved to %LOCALAPPDATA%\\Dory\\eval\\. Added DECISIONS.md entry 17. "
        b"Committed 3d06e07.\n\n"
        b"**P16 - Wake word model training** IN PROGRESS (Google Colab)\n\n"
        b"Training hello_dory.onnx on Colab T4 GPU using openWakeWord pipeline. "
        b"All data ready: ACAV100M 16GB features, validation 176MB, MIT RIRs, "
        b"40 positive + 10 negative clips uploaded. YAML config written. "
        b"Stage 1 (synthetic clip generation) COMPLETE - 10,000 positive + 14,000 negative "
        b"clips generated via piper-sample-generator + espeak-ng. "
        b"Stage 2 (augmentation) IN PROGRESS - hit torchaudio.info removed in torchaudio 2.11. "
        b"See docs/MODEL_TRAINING.md for full setup log and all issues/fixes.\n\n"
        b"---\n\n"
        b"### What is NOT built yet\n\n"
        b"Modules remaining after P16 completes:\n\n"
        b"| Module | Status | Wave |",
    ),
    # Update Part 10 - What comes next
    (
        b"The next prompt is **P13: Microphone capture** (Wave 2). This begins the voice pipeline\nimplementation:\n\n"
        b"- **P13** \xe2\x80\x94 `dory/audio/capture.py`: sounddevice 16 kHz mono ring buffer\n"
        b"- **P14** \xe2\x80\x94 `dory/audio/vad.py`: Silero VAD via onnxruntime\n"
        b"- **P15** \xe2\x80\x94 Train the \"hello dory\" wake-word model in Colab\n"
        b"- **P16** \xe2\x80\x94 `dory/audio/wake.py`: integrate the ONNX wake-word model\n"
        b"- **P17** \xe2\x80\x94 `dory/stt/whisper.py`: faster-whisper CPU int8 transcription\n"
        b"- **P18** \xe2\x80\x94 VERIFY Wave 2",
        b"P13, P14, and P15 are done. P16 (wake word model training) is in progress on "
        b"Google Colab. Once training completes:\n\n"
        b"- **P16** - dory/audio/wake.py: integrate the trained ONNX model\n"
        b"- **P17** - dory/stt/whisper.py: faster-whisper CPU int8 transcription\n"
        b"- **P18** - VERIFY Wave 2",
    ),
    # Update key files table - add new files
    (
        b"| `docs/verification/wave-1.md` | Wave 1 audit report (PASS after fixes) |",
        b"| `docs/verification/wave-1.md` | Wave 1 audit report (PASS after fixes) |\n"
        b"| `docs/MODEL_TRAINING.md` | Full Colab training log - all issues and fixes |\n"
        b"| `tests/unit/test_wave2_capture.py` | 19 tests for microphone capture |\n"
        b"| `tests/unit/test_wave2_vad.py` | 14 tests for VAD module |\n"
        b"| `scripts/record_samples.py` | Records positive/negative training clips |\n"
        b"| `scripts/download_vad_model.py` | Downloads Silero VAD ONNX with SHA-256 check |",
    ),
]

for old, new in replacements:
    if old in c:
        c = c.replace(old, new, 1)
        print(f"OK: replaced {old[:40]}")
    else:
        print(f"MISS: {old[:40]}")

with open(path, "wb") as f:
    f.write(c)
print("Written:", len(c), "bytes")
