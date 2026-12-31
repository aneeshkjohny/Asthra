# Models

**Settings → Models** lists the models that you have, finds new ones and removes them.

![The installed models in two columns, each with its size and what it can do.](../images/models.webp)

Asthra runs models in three ways. You only notice it when you add one:

| Models for | Run by | Runs on |
|---|---|---|
| Chat, code, looking at pictures | [Ollama](https://ollama.com) | Graphics card, or processor |
| Pictures and video | [stable-diffusion.cpp](https://github.com/leejet/stable-diffusion.cpp), an extra download | Graphics card |
| Objects, depth, speech | Asthra itself | Processor |

## Find a Model

Search for words, or paste the address of a model on Hugging Face.

![A model found on Hugging Face: what it can do, its scores, and a version that runs well on this computer.](../images/find-model.webp)

- **Features** says what it can do.
- **Scores** are those that were published for the original. Asthra did not check them.
- **Versions** are the same model in different sizes. A smaller one needs less memory and is less exact. **Good Balance** marks a sensible one.
- **Runs Well Here** compares the size with the memory of your computer and its graphics card. This is an estimate: it does not know what else is running. It works for cards from NVIDIA, on Linux also from AMD, and for Macs with an Apple chip.

From the **Ollama library**, enter a name with its version, such as `gemma4:12b`.

A download goes on when you close the page. If Asthra stops, start the download again: it goes on from where it was.

> [!WARNING]
> Models are made by many people, and Asthra was only tried with some of them. Read what the publisher says before you rely on one.

**Private models:** [give Hugging Face the key of your Ollama](https://huggingface.co/docs/hub/ollama#run-private-ggufs-from-the-hugging-face-hub), and enter the name with a version, such as `hf.co/you/your-model:Q4_K_M`.

## Add Your Own

**Add Your Own Model…** takes one file:

- **A GGUF file with the whole model**, for chatting. After training, convert it with [`convert_hf_to_gguf.py`](https://github.com/ggml-org/llama.cpp) of llama.cpp. Join a separate adapter (LoRA) with its model first. Asthra needs as much free space as the file is large, for a copy that it deletes afterwards. Models that read pictures from a second file (`mmproj`) can only be added through Hugging Face.
- **An ONNX file of up to 2 GB**, for objects and depth: see below.

## For Objects and Depth

Add an ONNX file, for example from `yolo export format=onnx`. Asthra guesses from the file what the model does and what its objects are called. You can correct both with the pencil beside it.

| Test | Models that work |
|---|---|
| Detect Objects | YOLO 5, 8 and newer, and the DETR family, such as RT-DETR and D-FINE |
| Outline Objects | YOLO "seg" and "sem", SegFormer and similar ones |
| Estimate Depth | Depth Anything, MiDaS, YOLO "depth" |

A model for outlining that is not from Ultralytics gets its pictures the way SegFormer does. One that was trained in another way finds less.

ONNX models are not available with Python 3.15 or newer, or on Macs with Intel processors.

## For Pictures and Video

1. Download the program: **Settings → Models → Programs** (23 to 48 MB).
2. Search for a model, such as `z-image turbo`, `sdxl` or `wan 2.1 1.3b`.
3. Download it. Asthra recognises what kind of model it is, whoever published it, and gets the other files that this kind needs.

| | |
|---|---|
| Pictures | Z-Image, FLUX.2 Klein 4B, Stable Diffusion 1.5 and XL |
| Video | Wan 2.1 1.3B |
| Form | One GGUF or safetensors file that everyone may download |

**The program needs** Linux with glibc 2.38 or newer (such as Ubuntu 24.04 or Debian 13) and Vulkan, or Windows, or macOS 26 on a Mac with an Apple chip. For other computers, [build it yourself](https://github.com/leejet/stable-diffusion.cpp/blob/master/docs/build.md), and set `ASTHRA_SD_CLI` to where `sd-cli` is.

## For Speech

Search for `whisper base`, for example. Whisper models in ONNX files work, from any publisher, if they have an encoder and a "merged" decoder of up to 2 GB each.

We measured three with a recording in English of nearly 4 minutes, on 16 threads of a Xeon Gold 6246R:

| Model | Wrong words | Time | Memory |
|---|---|---|---|
| `whisper-base` | 8 of 100 | 16 s | 0.6 GB |
| `whisper-small` | 5 of 100 | 28 s | 1.3 GB |
| `whisper-large-v3-turbo` | 3 of 100 | 50 s | 4 GB |

Distil-Whisper models before large-v3 repeat some words in recordings longer than half a minute.

## Models on Another Computer

Under **Model Server** at the end of **Settings → Models**, enter the address of an Ollama on another computer. Your chats and files are then sent there. Without `https`, they are not encrypted, unless your network does that, for example with Tailscale or an SSH tunnel.

Do not make Ollama reachable from the internet: it has no passwords either.

## Licences

Models are not part of Asthra. You download them, and each has its own licence. These are the ones that Asthra suggests or uses, as their pages said on 28 December 2026:

| Model | Licence |
|---|---|
| [`llama3.2:3b`](https://ollama.com/library/llama3.2:3b) | Llama 3.2 Community License, with an acceptable use policy |
| [`gemma4:12b`](https://ollama.com/library/gemma4:12b) | Apache 2.0 |
| [`qwen3.8`](https://ollama.com/library/qwen3.8:latest) | Apache 2.0 |
| [`glm-ocr`](https://ollama.com/library/glm-ocr), for scanned pages | MIT |
