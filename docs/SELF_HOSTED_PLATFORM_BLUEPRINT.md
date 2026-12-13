# Self-Hosted AI Video Factory — Platform Blueprint

Status: architecture proposal; implementation must be delivered in tested, reviewable phases.

## Product objective

Evolve this repository from a single-purpose Shorts script into a modular, self-hosted video-production platform. Support Shorts, Reels, TikTok, explainers and long-form videos; expose one coherent UI; keep projects and assets under the user's control; and avoid mandatory per-generation vendor credits.

"Unlimited" means no artificial per-video quota imposed by this application. It does not mean infinite compute: GPU time, storage, bandwidth and electricity/cloud rental remain finite costs. The platform must show resource estimates and support local or user-controlled GPU workers.

## Current baseline and gaps

The current code is a Python/Flask + FFmpeg pipeline:
- `brain.py`: topic/script generation through Gemini with offline fallback.
- `audio.py`: Edge TTS with local system-voice fallback.
- `asset_manager.py`: Wikimedia Commons image retrieval and still-to-motion rendering.
- `composer.py`: FFmpeg scene assembly and captions.
- `webapp.py`: basic job UI; `main.py`: orchestration.

It does not yet provide a generative video backend, model registry, workflow graph, reusable project timeline, robust job queue, asset browser, review/approval UI, or automated visual/audio quality gates. The user's 7th-gen i5 / 8 GB RAM PC should be treated as a control/editing client, not a suitable host for modern large video diffusion models. Use a remote GPU worker where needed.

## Target architecture

Keep the existing Python pipeline working while introducing replaceable services behind stable interfaces.

1. **Web application** — React/TypeScript project dashboard and editor UI; responsive for desktop and phone. Keep Flask only as a compatibility API during migration.
2. **API/control plane** — FastAPI service for projects, users, jobs, settings, model catalogues, assets and exports. Use SQLite for a single-user MVP; support PostgreSQL for multi-user deployment.
3. **Job orchestration** — Redis + RQ/Celery (or equivalent durable queue), explicit job states, cancellation, bounded retries, progress events and per-job workspaces.
4. **Generation engine** — ComfyUI as the first-class visual workflow runtime, connected through its HTTP/WebSocket API. Store versioned workflow JSON templates in this repository. A provider adapter interface must allow other self-hosted engines without coupling the product to one vendor.
5. **Model registry** — declare each model's capabilities, required inputs, VRAM profile, resolution/duration limits, language support, license, commercial-use restrictions and tested version. Never label a model "commercial-safe" without checking its actual weight license.
6. **Media services** — FFmpeg for deterministic render/encode; Whisper/whisper.cpp for transcription and word timing; Arabic-aware shaping and fonts for captions; swappable TTS and music providers.
7. **Editor** — project timeline with tracks for video, voice, optional licensed local music, ambience, captions and graphics; clip trim/split/reorder, transitions, crop/reframe, keyframes, audio ducking, undo/redo and deterministic export. Evaluate MakeMyClip Editor as an MIT-licensed local editing subsystem/MCP integration, but audit its FFmpeg build licensing and test its API before adopting it.
8. **Asset library** — local/object storage, thumbnails, metadata, source URLs, creator/license/attribution, checksums, project references and retention controls.
9. **Quality assurance** — automatic media validation plus a human review screen before publish. Never publish automatically when a required check fails.
10. **Publishing** — separate optional connectors for YouTube/TikTok/Instagram. Upload permissions and platform quotas are distinct from generation quotas.

## Recommended engine strategy

- **ComfyUI** is the visual workflow runtime and integration hub, not the whole product. Submit workflows through its API, monitor queue/history, and collect output metadata.
- **Wan 2.2** is a strong open-weight candidate for text/image-to-video. Its repository is Apache-2.0; verify the precise model/version and associated assets before commercial deployment. Test the 5B path first; reserve larger variants for capable GPU workers.
- **LTX-2.5** is a candidate for synchronized audio/video and multi-shot work. Important: the inference code is Apache-2.0 but the model weights use the separate LTX-2.x Community License, not Apache. The license includes a $10M annual-revenue commercial-entity threshold and other restrictions. Do not make it the only backend or assume its weights are unrestricted.
- **MakeMyClip Editor** is a candidate for deterministic editing and timeline UX, not video generation. It is MIT-licensed; its FFmpeg binary has separate licensing implications. Evaluate a pinned release and keep a fallback FFmpeg renderer.
- **Existing external tools** (Runway, HeyGen, Makemancer) remain optional provider adapters or quality benchmarks only. Core workflows must still run when all those services are disconnected.
- **vidIQ** can assist with YouTube topic/keyword/competitor research; it is not a video renderer and must not be a required dependency.

## Provider contract

Every generation/edit provider should implement a common contract:
- `capabilities()`: media types, modes, aspect ratios, duration, resolution, reference inputs and language support.
- `estimate(request)`: expected GPU time, storage and any external charge; unknown values must be marked unknown.
- `submit(request)`, `status(job_id)`, `cancel(job_id)`, `outputs(job_id)`.
- `health()`: availability, version and device information.

Provider errors must be explicit. Do not silently replace Arabic narration with English, substitute unrelated images, or use a generic colour card when a scene asset is missing. Mark the scene as blocked or use a clearly labelled designed fallback.

## Production workflow

Brief/topic → research and fact-check → script → scene/shot plan → storyboard/keyframes → generate/collect shots → voice and sound → timeline assembly → captions/graphics → QA → preview/approval → export/publish.

For documentary content, every scene must carry a visual intent and relevance score. If no relevant asset clears the threshold, generate a suitable visual or use a designed infographic; never fill the gap with an unrelated stock image. Preserve source attribution and model provenance per shot.

## Acceptance and test programme

A successful Python test suite is necessary but not sufficient. Release candidates must pass:

### Unit and contract tests
- Script schema validation, language detection, word/scene timing and missing fields.
- Provider adapters: mocked success, timeout, rate-limit, cancellation and malformed responses.
- Job isolation, resumability, idempotency and safe cleanup.
- Media metadata probing, corrupt-file detection, codec/pixel-format and duration checks.
- License/attribution metadata completeness.

### Visual QA
- Render test scenes with Arabic, Tunisian Arabic, English and mixed numerals.
- Check Arabic shaping, RTL order, punctuation, font fallback, line wrapping, safe zones and text clipping.
- Sample opening/middle/ending frames of every scene; detect black frames, blank colour cards, duplicate/reused shots and irrelevant imagery.
- Compare each scene's visual brief with its selected asset; block low-relevance matches.
- Check aspect ratio, frame rate, resolution, transitions and consistency across cuts.

### Audio QA
- Confirm audio stream exists, is not silent/clipped, and matches target loudness (default -14 LUFS, -1.5 dBTP).
- If a music bed is enabled, confirm it is licensed, ducked under narration, and does not mask speech.
- Transcribe final audio and compare it with the approved script; flag omissions, language mismatch and timing drift.
- Listen to a human-reviewed sample; automated metrics alone cannot certify natural pronunciation.

### End-to-end release gate
- Produce at least 2 distinct videos per candidate release: one Arabic/Tunisian-Arabic and one English, with different visual subjects.
- Run on the target GPU profile and on CPU-only mode where supported.
- Inspect all sampled frames and listen to audio; store a QA report and artifacts.
- Repeat after each fix. A green CI badge alone never means creative quality is approved.

Suggested initial regression set: 10 scripted topics across history, science, biography, product explainer and abstract concept; 3 language modes; both 9:16 and 16:9; at least 30 rendered scene samples. Expand to 20 videos before calling the platform production-ready.

## Delivery phases

**Phase 0 — audit and baseline:** freeze current outputs, inspect the two Arabic test videos, document defects, and make the current pipeline deterministic.

**Phase 1 — foundations:** introduce project/job schemas, provider interfaces, ComfyUI connection/health check, workflow versioning, model/licence registry and integration tests. Keep old pipeline as a provider.

**Phase 2 — visual generation:** add ComfyUI workflows for image generation, image-to-video and video generation; implement reference consistency, shot retries and relevance gates.

**Phase 3 — full editor:** add timeline/project model, preview, captions, audio tracks, undo/redo and deterministic exports. Evaluate MakeMyClip integration versus an in-repo editor.

**Phase 4 — complete studio:** asset library, reusable styles/characters, templates, batch generation, multi-format export, user-controlled GPU workers and optional publishing.

**Phase 5 — hardening:** stress tests, failure recovery, security review, cost/resource dashboards, commercial-license audit and real-world pilot.

## Non-negotiable rules

- No vendor lock-in; no single provider is mandatory.
- No claim of "unlimited" compute or free cloud GPUs.
- No commercial-use assumption based only on a repository being open source.
- No silent language downgrade, unrelated stock substitution or missing credits.
- No release without both automated checks and actual visual/audio inspection.
- Keep secrets out of Git; keep model weights out of the repository; pin dependencies and model versions.
