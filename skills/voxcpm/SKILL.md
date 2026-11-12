---
name: voxcpm
description: Use OpenBMB VoxCPM for multilingual text-to-speech, voice design, controllable voice cloning, high-fidelity cloning, streaming synthesis, Web Demo, and fine-tuning. Trigger when the user asks for VoxCPM, TTS, speech synthesis, voice cloning, voice design, 文字转语音, 语音合成, 音色设计, 声音克隆, or wants to run the OpenBMB/VoxCPM repo.
---

# voxcpm

This is a local wrapper skill for `OpenBMB/VoxCPM`.

Upstream source:

- Repository: `https://github.com/OpenBMB/VoxCPM`
- Local source snapshot: this skill directory
- Captured commit: `f3b65758c626b8bdeee51a42eacefbc8dbcd2dcf`
- Latest release at install time: `2.0.3`

Use this skill to help the user run VoxCPM2 for multilingual speech generation, creative voice design, controllable voice cloning, high-fidelity cloning, streaming synthesis, Web Demo, production serving notes, and fine-tuning.

## Safety Rules

- Voice cloning requires clear permission to use the reference voice. If permission is unclear, ask for confirmation before cloning.
- Do not help impersonate a real person deceptively, bypass consent, create fraud, or make unlabeled synthetic speech for misleading use.
- For public or commercial output, recommend labeling audio as AI-generated when the context could confuse listeners.
- Keep private reference audio paths local. Do not upload or share them unless the user explicitly asks and understands the destination.

## Source Files

Read these first when needed:

- `README_zh.md`: Chinese quick start and project overview.
- `README.md`: English quick start and project overview.
- `pyproject.toml`: package requirements and CLI entrypoint.
- `src/voxcpm/cli.py`: actual CLI behavior.
- `examples/`: sample audio and batch data.
- `conf/`: fine-tuning config examples.

## Environment

VoxCPM is a Python package with heavy ML dependencies.

Required upstream baseline:

- Python `>=3.10,<3.13`
- PyTorch `>=2.5.0`
- CUDA `>=12.0` recommended for practical performance

Apple Silicon can use `--device auto` / `mps` for the Web Demo, but expect slower or memory-limited runs compared with CUDA GPUs.

Prefer creating an isolated environment outside the skill source if the user asks to actually run generation:

```bash
python3 -m venv .venv-voxcpm
source .venv-voxcpm/bin/activate
pip install -U pip
pip install voxcpm
```

If the user wants to work from this local source snapshot:

```bash
python3 -m venv .venv-voxcpm
source .venv-voxcpm/bin/activate
pip install -U pip
pip install -e skills/voxcpm
```

If model download from Hugging Face is slow or blocked, use ModelScope:

```bash
pip install modelscope
```

Then download `OpenBMB/VoxCPM2` and load from the local path.

## Default Model

Use VoxCPM2 unless the user explicitly asks for an older version.

Default Hugging Face model ID:

```text
openbmb/VoxCPM2
```

ModelScope model ID:

```text
OpenBMB/VoxCPM2
```

## CLI Patterns

Use the installed `voxcpm` CLI for normal tasks.

Voice design, no reference audio:

```bash
voxcpm design \
  --text "VoxCPM2 带来高质量多语言语音合成体验。" \
  --output out.wav
```

Voice design with style control:

```bash
voxcpm design \
  --text "VoxCPM2 带来高质量多语言语音合成体验。" \
  --control "年轻女声，温暖温柔，略带微笑" \
  --output out.wav
```

Controllable voice cloning:

```bash
voxcpm clone \
  --text "这是一个声音克隆的演示。" \
  --reference-audio path/to/voice.wav \
  --output out.wav
```

High-fidelity cloning with prompt transcript:

```bash
voxcpm clone \
  --text "这是一个高保真声音克隆的演示。" \
  --prompt-audio path/to/voice.wav \
  --prompt-text "参考音频的准确转录文本" \
  --reference-audio path/to/voice.wav \
  --output out.wav
```

Batch processing:

```bash
voxcpm batch --input examples/input.txt --output-dir outs
```

Help:

```bash
voxcpm --help
```

## Python API Patterns

Minimal text-to-speech:

```python
from voxcpm import VoxCPM
import soundfile as sf

model = VoxCPM.from_pretrained(
    "openbmb/VoxCPM2",
    load_denoiser=False,
)

wav = model.generate(
    text="VoxCPM2 是目前推荐使用的多语言语音合成版本。",
    cfg_value=2.0,
    inference_timesteps=10,
)

sf.write("demo.wav", wav, model.tts_model.sample_rate)
```

Voice design:

```python
wav = model.generate(
    text="(年轻女性，声音温柔甜美)你好，欢迎使用 VoxCPM2。",
    cfg_value=2.0,
    inference_timesteps=10,
)
```

Controllable cloning:

```python
wav = model.generate(
    text="(稍快一点，欢快的语气)这是带风格控制的克隆语音。",
    reference_wav_path="path/to/voice.wav",
    cfg_value=2.0,
    inference_timesteps=10,
)
```

Streaming:

```python
import numpy as np

chunks = []
for chunk in model.generate_streaming(text="使用 VoxCPM 进行流式语音合成。"):
    chunks.append(chunk)

wav = np.concatenate(chunks)
```

## Web Demo

Run from this skill directory when the user asks for a local UI:

```bash
cd skills/voxcpm
python app.py --port 8808 --device auto
```

Then open:

```text
http://localhost:8808
```

Supported device values include `auto`, `cpu`, `mps`, `cuda`, and `cuda:N`.

## Fine-Tuning

Use the upstream configs in `conf/`:

- `conf/voxcpm_v2/voxcpm_finetune_lora.yaml`
- `conf/voxcpm_v2/voxcpm_finetune_all.yaml`
- older `voxcpm_v1.5` and `voxcpm_v1` configs for legacy models

Example script:

```bash
python scripts/train_voxcpm_finetune.py --config conf/voxcpm_v2/voxcpm_finetune_lora.yaml
```

Before fine-tuning, inspect `examples/train_data_example.jsonl` and make sure the user's dataset has matching fields and local audio paths.

## Workflow

1. Clarify task type: TTS, voice design, clone, high-fidelity clone, batch, Web Demo, serving, or fine-tuning.
2. Confirm consent for any reference voice.
3. Choose environment: installed package or local editable source.
4. Select device and model path. Prefer `openbmb/VoxCPM2`.
5. Generate to a clear output path, usually under `outputs/voxcpm/`.
6. Report the output path, model, device, and any remaining quality caveats.
