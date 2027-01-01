# Wake Word Model Training — "hello dory"

## Goal

Train a custom openWakeWord ONNX model to detect the phrase "hello dory" using
synthetic TTS-generated clips augmented with our own recorded samples.

---

## Environment

- Platform: Kaggle (T4 GPU, 15GB VRAM)
- Python: 3.13
- CUDA: 13.0, Driver: 580.82.07

Kaggle was initially abandoned (Session 1) due to `datasets==2.14.6` using
`pa.PyExtensionType` removed in pyarrow 15+. Session 2 uses Kaggle again —
datasets library not needed for training, so pyarrow conflict is irrelevant.
Key difference: datasets mounted read-only at `/kaggle/input/`, must copy to `/content/`.

---

## Setup Steps

### 1. Clone openWakeWord repo
The pip package (`openwakeword==0.4.0`) does not include `train.py`.
Must clone from GitHub and use directly via `PYTHONPATH`.

```
git clone https://github.com/dscripka/openWakeWord.git
```

### 2. Patch pyproject.toml — remove speexdsp-ns
`speexdsp-ns` has no Python 3.13 wheel and no PyPI source distribution.
It is only used for mic noise suppression at inference time — not needed for training.
Patched out with regex before installing.

### 3. Install dependencies manually (bypassing pip install -e .)
Installed individually since `pip install -e .` kept failing on speexdsp-ns:

```
pip install torchinfo torchmetrics audiomentations mutagen pronouncing
pip install torch_audiomentations==0.11.0 speechbrain tensorflow_hub
pip install acoustics onnx onnx-tf scikit-learn onnxruntime
pip uninstall openwakeword  # remove pip version that shadowed repo
```

Then added repo to `sys.path`:
```python
import sys
sys.path.insert(0, "/content/openWakeWord")
os.environ["PYTHONPATH"] = "/content/openWakeWord"
```

### 4. Clone piper-sample-generator
Used for TTS synthetic clip generation. Linux-only (uses espeak-ng).

```
git clone https://github.com/dscripka/piper-sample-generator.git
pip install -r piper-sample-generator/requirements.txt
```

### 5. Download Piper TTS model
```
wget https://github.com/rhasspy/piper-sample-generator/releases/download/v1.0.0/en-us-libritts-high.pt \
    -O piper-sample-generator/models/en-us-libritts-high.pt
```
Size: 243MB. Saved alongside the existing `en-us-libritts-high.pt.json` config.

### 6. Patch generate_samples.py — torch.load weights_only
PyTorch 2.6 changed `torch.load` default to `weights_only=True`, which breaks
loading the Piper `.pt` model (contains custom `piper_train.vits.models.SynthesizerTrn`).
⚠️ File is in `piper-sample-generator/generate_samples.py`, NOT openWakeWord.
```python
path = "/content/piper-sample-generator/generate_samples.py"
with open(path) as f:
    code = f.read()
patched = code.replace("torch.load(model_path)", "torch.load(model_path, weights_only=False)")
with open(path, "w") as f:
    f.write(patched)
```

### 7. Install espeak-ng system library
Required by `espeak-phonemizer` for TTS phonemization:
```
apt-get install -qq espeak-ng
```

### 8. Data preparation

#### MIT RIRs (room impulse responses for augmentation)
Downloaded via `datasets` library:
```python
datasets.load_dataset("davidscripka/MIT_environmental_impulse_responses", split="train", streaming=True)
```
Note: datasets 5.x returns `torchcodec.AudioDecoder` objects instead of dicts.
Must call `decoder.get_all_samples()` → `.data` (tensor `[channels, samples]`), `.sample_rate`.

#### Background audio
`rudraml/fma` failed — uses old-style dataset script, not supported in datasets 5.x.
AudioSet tar download URL was broken (returned non-tar data).
Solution: own 10 × 60s negative clips recorded locally (`%LOCALAPPDATA%\Dory\eval\negative\`).
Session 2: uploaded to Kaggle dataset `durvapawar/dory-positive-background-clips`,
mounted at `/kaggle/input/datasets/durvapawar/dory-positive-background-clips/`,
copied to `/content/background_clips/` (10 files).

#### ACAV100M features (negative training data, pre-computed)
```
wget https://huggingface.co/datasets/davidscripka/openwakeword_features/resolve/main/openwakeword_features_ACAV100M_2000_hrs_16bit.npy
```
Size: 16.09GB. Download time: ~3 minutes at 28.9MB/s.

#### Validation features
```
wget https://huggingface.co/datasets/davidscripka/openwakeword_features/resolve/main/validation_set_features.npy
```
Size: 176MB.

#### Positive clips
40 WAV clips recorded locally (`%LOCALAPPDATA%\Dory\eval\positive\`).
4 conditions × 10 clips: near_quiet, near_fan, far_quiet, far_fan.
Session 2: uploaded to Kaggle dataset `durvapawar/dory-positive-background-clips`,
copied to `/content/positive_clips/` (40 files).

### 9. YAML training config
Saved as `hello_dory.yaml`:

```yaml
model_name: hello_dory
target_phrase: ["hello dory"]
n_samples: 10000
n_samples_val: 2000
tts_batch_size: 50
augmentation_batch_size: 16
piper_sample_generator_path: ./piper-sample-generator
output_dir: ./my_custom_model
rir_paths: [./mit_rirs]
background_paths: [./background_clips]
background_paths_duplication_rate: [1]
false_positive_validation_data_path: ./validation_set_features.npy
augmentation_rounds: 3
feature_data_files:
  ACAV100M: ./openwakeword_features_ACAV100M_2000_hrs_16bit.npy
batch_n_per_class:
  ACAV100M: 924
  adversarial_negative: 50
  positive: 50
model_type: dnn
layer_size: 32
steps: 10000
max_negative_weight: 1500
target_false_positives_per_hour: 0.5
custom_negative_phrases: []
```

---

## Training Commands

Training runs as three sequential CLI stages:

```bash
# Stage 1 — generate synthetic TTS clips (10,000 samples via Piper)
python /content/openWakeWord/openwakeword/train.py --training_config hello_dory.yaml --generate_clips

# Stage 2 — augment clips with RIRs + background noise
python /content/openWakeWord/openwakeword/train.py --training_config hello_dory.yaml --augment_clips

# Stage 3 — train the DNN model
python /content/openWakeWord/openwakeword/train.py --training_config hello_dory.yaml --train_model
```

Output: `my_custom_model/hello_dory.onnx`

---

## Known Issues & Fixes Summary

| Issue | Fix |
|---|---|
| `datasets==2.14.6` + pyarrow 27 on Python 3.13 | Switched from Kaggle to Colab |
| pyarrow 14 no wheel for Python 3.13 | Not fixable — moved on |
| `openwakeword.train` not in pip package | Clone repo, use PYTHONPATH |
| `speexdsp-ns` no Python 3.13 wheel | Patch out of pyproject.toml |
| pip openwakeword shadowing cloned repo | `pip uninstall openwakeword` |
| `train` function not found in train.py | train.py is CLI-only, no `train()` function |
| `torch.load` weights_only=True in PyTorch 2.6 | Patch `piper-sample-generator/generate_samples.py` — replace `torch.load(model_path)` with `torch.load(model_path, weights_only=False)`. NOT openWakeWord's train.py. |
| `libespeak-ng.so` missing | `apt-get install espeak-ng` |
| datasets 5.x audio API changed | Use `decoder.get_all_samples().data` |
| `rudraml/fma` dataset script unsupported | Use own negative clips as background |
| AudioSet tar URL broken | Use own negative clips as background |
| `torchaudio.set_audio_backend` removed in torchaudio 2.x | Patch `torch_audiomentations/utils/io.py` directly — comment out both `torchaudio.USE_SOUNDFILE_LEGACY_INTERFACE` and `torchaudio.set_audio_backend("soundfile")` lines |
| `torchaudio.info` AttributeError in torch_audiomentations | Two locations in `torch_audiomentations/utils/io.py`: (1) comment out `torchaudio.set_audio_backend` at top, (2) replace `torchaudio.info(file_path)` with soundfile: `import soundfile as sf; _sf_info = sf.info(str(file_path)); info = type('I', (), {'num_frames': _sf_info.frames, 'sample_rate': _sf_info.samplerate})()` |
| `positive_features_test.npy` missing before Stage 3 | Stage 2 skip condition checks only for `positive_features_train.npy`. Fix: re-run `--augment_clips --overwrite` to regenerate all 4 feature files |
| `ModuleNotFoundError: No module named 'onnxscript'` at ONNX export | `pip install onnxscript` — required by PyTorch 2.x torch.onnx.export |
| ONNX exported with external data (hello_dory.onnx.data) | Use `onnx.save(model, path, save_as_external_data=False)` to produce single self-contained file |
| `onnxruntime.capi...External data path does not exist` | Model was split — only .onnx downloaded, not .onnx.data. Re-export as single file (see above) |
| Real recall (42%) much lower than training recall (66%) | Model trained on TTS synthetic clips, not real voice. Fix: more real clips + larger model (layer_size: 64, n_samples: 20000) |
| 100 real clips had no effect on training result | `n_samples: 10000` caps feature output — extra clips add augmentation variety but not more rows. Must increase n_samples to benefit from more clips. |
| Clips upload via `google.colab.files.upload()` | Session 2 on Kaggle: use dataset `durvapawar/dory-positive-background-clips`, copy from `/kaggle/input/` to `/content/` |
| First trained model had 15% recall | Stage 2 (augmentation) was never completed — model trained on unaugmented clips only. Must retrain with all 3 stages. |
| Colab runtime reset — `/content/openWakeWord` missing | `git clone` runs from notebook cwd, not `/content/`. Fix: `os.chdir("/content")` before clone. |
| `pyproject.toml` not found after clone | Same root cause as above — fixed by `os.chdir("/content")` first. |

---

## Retraining Session 2 (after runtime reset)

### Why retraining
First model (already in `%LOCALAPPDATA%\Dory\models\hello_dory.onnx`) achieved only 15% recall
at threshold 0.3. Root cause: Stage 2 (augmentation) was blocked by `torchaudio.info` error
and never completed. Model was trained on unaugmented synthetic clips only.
Full 3-stage pipeline must be re-run to get a usable model.

### Session 2 setup steps completed

| Step | Status | Notes |
|---|---|---|
| `os.chdir("/content")` before clone | ✅ | Fixes FileNotFoundError on pyproject.toml |
| Clone openWakeWord repo | ✅ | 1248 objects, pyproject.toml confirmed present |
| Patch speexdsp-ns out of pyproject.toml | ✅ | regex patch applied |
| pip install torchinfo torchmetrics audiomentations mutagen pronouncing | ✅ | |
| pip install torch_audiomentations speechbrain tensorflow_hub | ✅ | |
| pip install acoustics onnx scikit-learn | ✅ | |
| pip uninstall openwakeword | ✅ | Was not installed (WARNING: Skipping) |
| apt-get install espeak-ng | ✅ | 1.51+dfsg-12build1 installed |
| Patch piper-sample-generator/generate_samples.py torch.load | ✅ | weights_only=False patch applied |
| Clone piper-sample-generator | ✅ | Cloned + requirements installed |
| Download en-us-libritts-high.pt (243MB) | ✅ | Saved to piper-sample-generator/models/ |
| Download ONNX feature models | ✅ | melspectrogram.onnx + embedding_model.onnx downloaded |
| Copy clips from Kaggle dataset | ✅ | 40 positive → /content/positive_clips/, 10 background → /content/background_clips/ |
| Download ACAV100M features (16GB) | ✅ | 16.09GB at 132MB/s, 2m 22s |
| Download validation features (176MB) | ✅ | 176.27MB at 154MB/s, 1.1s |
| Write hello_dory.yaml | ✅ | Saved to /content/hello_dory.yaml |
| Stage 1 — generate_clips | ✅ | 10,000 positive + 2,000 val + adversarial negatives generated |
| Stage 2 — augment_clips | ✅ | All 4 feature files generated: positive/negative train+test. Required --overwrite + torchaudio.info patch |
| Stage 3 — train_model (attempt 1) | ✅ | Recall 45.8%, FP/hr 0.27. Low recall — batch positive:50 too low vs 974 negatives |
| Tune yaml — increase positive batch, reduce negative weight | ✅ | positive: 50→200, max_negative_weight: 1500→500, augmentation_rounds: 3→5 |
| Stage 2 — re-augment with 5 rounds | ✅ | All 4 feature files regenerated |
| pip install onnxscript | ✅ | Required for ONNX export in PyTorch 2.x |
| Stage 3 — train_model (attempt 2) | ✅ | Recall 66.7%, FP/hr 5.1. Improved but below 90% target |
| Export ONNX as single file | ✅ | `onnx.save(..., save_as_external_data=False)` → hello_dory_single.onnx (214KB) |
| Deploy model locally | ✅ | Copied to %LOCALAPPDATA%\Dory\models\, SHA-256 updated in wake.py |
| eval_wake.py on 40 clips | ✅ | Real recall 42-45% at all thresholds — model not generalising to real voice |
| Record 60 more positive clips | ✅ | Total 100 clips (25 per condition) uploaded to durvapawar/dory-revised |
| Stage 2 — re-augment with 100 clips | ✅ | feature shape (10000,16,96) — n_samples caps output, more clips add variety |
| Stage 3 — train_model (attempt 3) | ✅ | Identical result: 66.7% recall — n_samples cap means extra clips had no effect |
| Tune yaml — increase capacity for Session 3 | ✅ | layer_size: 32→64, steps: 10000→20000, n_samples: 10000→20000, n_samples_val: 2000→4000 |
| Session 3 — pending | ⏳ | Will retrain with new yaml on next Kaggle session |

---

## Output

Expected output after training completes:
- `my_custom_model/hello_dory.onnx` — main model for inference
- `my_custom_model/hello_dory.tflite` — TFLite version (auto-converted)

The ONNX model is dropped into `%LOCALAPPDATA%\Dory\models\hello_dory.onnx`,
SHA-256 updated in `dory/audio/wake.py`, then `eval_wake.py` run to confirm ≥90% recall.

---

## Session 3 Plan (next session)

Yaml already updated with:
```yaml
n_samples: 20000
n_samples_val: 4000
layer_size: 64
steps: 20000
augmentation_rounds: 5
batch_n_per_class:
  ACAV100M: 924
  adversarial_negative: 50
  positive: 200
max_negative_weight: 500
```

Positive clips dataset: `durvapawar/dory-revised` (100 clips, 25 per condition).

Run order:
1. Full setup (clone, install, patch — same as Session 2)
2. Copy 100 clips from `/kaggle/input/datasets/durvapawar/dory-revised/positive_clips/`
3. Stage 1 — `--generate_clips`
4. Stage 2 — `--augment_clips --overwrite`
5. Stage 3 — `--train_model`
6. Export: `onnx.save(model, path, save_as_external_data=False)`
7. Download, deploy, run `eval_wake.py`, target ≥90% recall
