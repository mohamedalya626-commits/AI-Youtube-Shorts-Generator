# Local LLM with Ollama

The scriptwriter and metadata generator can use a local Ollama model. This removes Gemini API keys and request quotas from the content-generation path. Model quality, speed and factual reliability still depend on the selected model and hardware.

## Install and pull a model

Install Ollama on the same machine as the app or on a private GPU worker. Then pull a small starter model:

```bash
ollama pull qwen2.5:3b
```

For a stronger model, choose a larger Qwen model only when the worker has enough RAM/VRAM. The first pull downloads model weights; subsequent generations run locally.

## Configure

Set these in `.env`:

```dotenv
LLM_PROVIDER=ollama
OLLAMA_URL=http://127.0.0.1:11434
OLLAMA_MODEL=qwen2.5:3b
OLLAMA_TIMEOUT_SECONDS=600
```

If the Flask app runs inside Docker and Ollama runs on the host, use `http://host.docker.internal:11434` (the compose file includes the host-gateway alias). If Ollama runs on another GPU worker, use its private network address or authenticated tunnel.

- `LLM_PROVIDER=ollama`: always use local Ollama; Gemini is skipped.
- `LLM_PROVIDER=auto`: use Gemini when configured, then Ollama if `OLLAMA_MODEL` or `OLLAMA_URL` is explicitly set.
- `LLM_PROVIDER=gemini`: use Gemini only.

The app requests JSON mode for structured scripts and metadata. It still validates and sanitizes the response and falls back to topic-specific offline templates if the local model fails or returns unusable data. Review facts before publishing; local LLM output is not automatically fact-checked.
