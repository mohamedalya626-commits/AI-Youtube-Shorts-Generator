# ComfyUI provider adapter

The first self-hosted generation adapter is available at `modules.providers.ComfyUIClient`. It talks to an already-running ComfyUI instance; it does not install ComfyUI, download model weights, start GPU workers, or charge a third-party generation service.

## Configure

Set `COMFYUI_URL` in `.env`:

```dotenv
COMFYUI_URL=http://127.0.0.1:8188
```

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

## Current limitations

- The Flask Studio currently supports saving API-format workflows, submitting jobs, polling status, cancelling queued jobs, and previewing completed outputs. A full model-aware workflow builder and automated workflow installer are not yet implemented.
- No default workflow is bundled because node packs and model checkpoints differ by installation. Workflow JSON must be versioned and tested against the exact ComfyUI build and node-pack versions.
- The Studio UI can preview/download the selected completed outputs through a bounded 1 GB proxy endpoint. A production multi-user worker should still copy outputs into managed object storage and validate them before serving downloads.
- Running-job cancellation is deliberately not implemented with ComfyUI's global `/interrupt` endpoint, because that could stop another user's active job on a shared worker.
- Never commit model weights, credentials, private URLs or signed asset URLs to Git.
