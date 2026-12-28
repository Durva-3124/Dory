# Wake Word Model Training — "hello dory"

## Goal

Train a custom openWakeWord ONNX model to detect the phrase "hello dory" using
synthetic TTS-generated clips augmented with our own recorded samples.

---

## Environment

- Platform: Google Colab (T4 GPU, 15GB VRAM)
- Python: 3.13
- CUDA: 13.0, Driver: 580.82.07

Kaggle was attempted first but abandoned — `datasets==2.14.6` uses
`pa.PyExtensionType` which was removed in pyarrow 15+, and no pyarrow <15
wheel exists for Python 3.13.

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
pip install torch_audiomentations speechbrain tensorflow_hub
pip install acoustics onnx onnx-tf scikit-learn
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
Patched:
```python
# before
model = torch.load(model_path)
# after
model = torch.load(model_path, weights_only=False)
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
Solution: uploaded our own 10 × 60s negative clips recorded locally
(`%LOCALAPPDATA%\Dory\eval\negative\`) as background audio.
Zipped on Windows, uploaded via `google.colab.files.upload()`.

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
Zipped and uploaded to Colab into `positive_clips/`.
4 conditions × 10 clips: near_quiet, near_fan, far_quiet, far_fan.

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
| `torch.load` weights_only=True in PyTorch 2.6 | Patch `generate_samples.py` |
| `libespeak-ng.so` missing | `apt-get install espeak-ng` |
| datasets 5.x audio API changed | Use `decoder.get_all_samples().data` |
| `rudraml/fma` dataset script unsupported | Use own negative clips as background |
| AudioSet tar URL broken | Use own negative clips as background |

---

## Output

Expected output after training completes:
- `my_custom_model/hello_dory.onnx` — main model for inference
- `my_custom_model/hello_dory.tflite` — TFLite version (auto-converted)

The ONNX model is dropped into `dory/audio/` and loaded by the wake word
detection module (P16).
