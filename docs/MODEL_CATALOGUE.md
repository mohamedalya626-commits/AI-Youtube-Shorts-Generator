# Model catalogue and first video model

The machine-readable catalogue is `models/catalog.json`. It records capabilities, workflow defaults, download locations, approximate disk sizes, license information and a release status. These entries are metadata, not an automatic downloader.

## First integration: Wan 2.2 TI2V 5B

ComfyUI ships a native **Wan2.2 5B video generation** template. It supports both text-to-video and image-to-video. The official ComfyUI docs state that the 5B workflow can fit 8 GB of GPU VRAM with native offloading; performance still depends on GPU architecture, host RAM, precision, resolution and model loading.

### Setup

1. Install/update ComfyUI on a GPU worker and open **Workflow → Browse Templates → Video → Wan2.2 5B video generation**.
2. Let ComfyUI download the three models, or place them manually in the folders listed in `models/catalog.json`.
3. First run the untouched official template inside ComfyUI. This isolates GPU/model installation errors from this application's API integration.
4. In ComfyUI, choose **Save (API Format)**.
5. Open this app's **AI Video Studio**, paste the API-format JSON, give it a name and save it.
6. Select the saved workflow and submit a job. The Studio stores the prompt ID in SQLite, polls the ComfyUI queue/history and proxies finished output files for preview.

The template's standard defaults are 1280×704, 121 frames and 24 fps. 121 frames at 24 fps is about 5 seconds; longer videos should be built as a sequence of planned shots and assembled by the editor, rather than asking one diffusion call for a long film.

### Storage and compute

The listed model files total approximately 16.9 GB on disk, before caches and generated videos. The 8 GB VRAM guidance does **not** mean 8 GB system RAM is enough or that generation will be fast. Use a dedicated GPU worker with adequate system RAM and free disk. The user's existing older 8 GB RAM PC should be a client/control surface unless its actual GPU and memory profile prove otherwise.

## Commercial use

Wan-AI's Hugging Face model page lists Apache-2.0 for TI2V-5B. Check the exact repackaged model files, text encoder, VAE, custom nodes, input assets and current license texts before commercial distribution. A repository's code license does not automatically license every model dependency.

LTX-2.x remains an experimental option only: the inference code and model weights have separate licenses. Do not enable it as a default commercial engine without a fresh review of the current weights license.


## Local scriptwriter: Qwen 2.5 3B via Ollama

The catalogue includes `qwen2.5:3b` as the small local starter for script and metadata generation. Ollama pulls the model on first use. It runs without Gemini API requests or per-generation vendor credits. Larger Qwen variants can be selected on stronger GPU workers. The model card lists Apache-2.0; verify the exact model tag and quantization before commercial deployment.

## Offline speech: Piper Arabic Kareem Medium

The catalogue includes the official Piper `ar_JO-kareem-medium` voice as an optional offline Arabic fallback. It is Jordanian Arabic, not Tunisian dialect. The Piper voice repository lists MIT, but the exact model card and voice data rights must still be reviewed before commercial use. See [Piper setup](PIPER_TTS.md).
