# ComfyUI provider adapter

The first self-hosted generation adapter is available at `modules.providers.ComfyUIClient`. It talks to an already-running ComfyUI instance; it does not install ComfyUI, download model weights, start GPU workers, or charge a third-party generation service.

## Configure

Set `COMFYUI_URL` in `.env`:

```dotenv
COMFYUI_URL=http://127.0.0.1:8188
```

If the Flask app runs in Docker while ComfyUI runs on the host, use `COMFYUI_URL=http://host.docker.internal:8188`; the Compose file adds the host-gateway alias. If ComfyUI runs on another GPU worker, use its private network address or authenticated tunnel. Never expose port 8188 publicly without authentication.

Start ComfyUI on the same machine or a private network address. For a remote GPU worker, use a private VPN/tunnel or authenticated HTTPS reverse proxy. Do not expose the unauthenticated ComfyUI port directly to the public internet.

In ComfyUI, save a workflow using **Save (API Format)**. The resulting API-format JSON is the `workflow` object accepted by `submit()`.

## Current adapter surface

```python
from modules.providers import ComfyUIClient

provider = ComfyUIClient()
print(provider.health())
print(provider.capabilities())

# workflow must be ComfyUI's API-format JSON object
prompt_id = provider.submit({"workflow": workflow_json})
print(provider.status(prompt_id))
print(provider.outputs(prompt_id))

# Removes a queued prompt only; it does not interrupt a running GPU task.
provider.cancel(prompt_id)
```

The adapter uses ComfyUI's `/system_stats`, `/prompt`, `/history/{prompt_id}` and `/queue` endpoints. It returns output file metadata; the application still needs a secure asset-transfer/storage layer before exposing remote worker files to the web UI.


## Automatic AI scene generation in the Shorts pipeline

The Studio can also select one saved workflow as the automatic scene fallback used by `AssetManager`:

1. Save the official Wan2.2 5B **text-to-video** workflow in API format and import it into the Studio.
2. Select the saved workflow. The Studio lists prompt nodes; choose the **positive** text prompt node (not the negative prompt node).
3. Select **Use this workflow for automatic scene shots**. Enable the AI-first checkbox if you want AI shots even when a matching Wikimedia image exists.
4. The setting is stored in `data/studio/settings.json`. The next Shorts run reads it automatically. Each generated shot also records its workflow, model label, prompt, resolution, frame count and output filename in an `assets/final/attributions/<job-id>.generation.json` sidecar for reproducibility and license review.

When AI-first is off, the pipeline prefers relevant licensed Commons media and asks ComfyUI only for missing visual slots. When AI-first is on, it attempts to generate both scene shots with your ComfyUI workflow first, then falls back to licensed stock if a generation fails. If all sources fail, the final fallback is a subject-aware illustrated motion graphic rather than a blank colour card.

The pipeline changes common Wan video-latent node inputs to portrait 704×1280 and 81 frames by default. These defaults can be overridden in `.env` with `COMFYUI_SCENE_WIDTH`, `COMFYUI_SCENE_HEIGHT`, `COMFYUI_SCENE_FRAMES` and `COMFYUI_SCENE_TIMEOUT_SECONDS`. A generated 81-frame shot is roughly 3.4 seconds at 24 fps; the composer can loop/trim it to the narration duration.

The workflow must be a compatible text-to-video API graph with a positive text input and a video output node. This integration does not install checkpoints or custom nodes. Test the workflow in ComfyUI first. A wrong prompt-node selection, missing checkpoint or incompatible node pack will be reported as a generation failure and the pipeline will fall back safely.

## Current limitations

- The Flask Studio currently supports saving API-format workflows, submitting jobs, polling status, cancelling queued jobs, and previewing completed outputs. A full model-aware workflow builder and automated workflow installer are not yet implemented.
- No default workflow is bundled because node packs and model checkpoints differ by installation. Workflow JSON must be versioned and tested against the exact ComfyUI build and node-pack versions.
- The Studio UI can preview/download the selected completed outputs through a bounded 1 GB proxy endpoint. A production multi-user worker should still copy outputs into managed object storage and validate them before serving downloads.
- Running-job cancellation is deliberately not implemented with ComfyUI's global `/interrupt` endpoint, because that could stop another user's active job on a shared worker.
- Never commit model weights, credentials, private URLs or signed asset URLs to Git.
