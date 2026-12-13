# Video AI tools evaluation and platform choices

Decision record for the self-hosted AI Video Studio. The goal is to avoid mandatory per-generation vendor credits while keeping optional hosted services available as adapters or benchmarks.

## Tool comparison

| Tool | Best at | Cost / limit model | Decision |
|---|---|---|---|
| Runway | Hosted generative video, image/video editing and advanced visual effects | Hosted plans and generation credits/limits | Do not make it a required backend. Use only as an optional benchmark/provider if the user chooses. |
| HeyGen | Talking avatars, presenter videos, lip-sync and dubbing | Hosted plans/usage limits | Optional presenter/avatar module; not the core documentary-scene engine. |
| Makemancer | Multi-model image/video/audio generation, voiceovers and creative workflows | Hosted generation/credit model depends on selected workflow | Useful benchmark and optional connector; excluded from the self-hosted core. |
| vidIQ | YouTube topic research, keywords, competitor analysis and channel optimization | Subscription/features vary | Research and publishing intelligence only; not a video renderer. |
| NoCapMocap | Roblox R15/Humanoid motion capture and animation | Plugin workflow | Specialized 3D character animation; not a general video engine. |
| ComfyUI | Self-hosted graph-based image/video/audio generation workflows | Local or user-controlled GPU resources; no vendor generation credits | Core generation runtime. Separate GPL-3.0 service; review distribution obligations. |
| Wan 2.2 TI2V 5B | Text-to-video and image-to-video generation | Local GPU time and storage | First video model candidate; model card lists Apache-2.0. |
| MakeMyClip Editor | Browser timeline, trimming, transitions, captions, reframing and exports | Local execution | Optional editing subsystem; MIT code, FFmpeg binary license separate. |
| FFmpeg | Deterministic media composition, filters, codecs and final exports | Local CPU/GPU encoding | Core renderer and media validation layer. Audit the exact binary build. |
| Ollama + Qwen 2.5 | Local scriptwriting, structured JSON and metadata | Local CPU/GPU resources | Local LLM path; removes Gemini request quotas when selected. |
| Piper | Offline speech synthesis | Local CPU resources | Optional same-language TTS fallback. Arabic Kareem voice is Jordanian, not Tunisian. |
| Wikimedia Commons | Licensed historical images and archival media | Free access; each file has its own license/attribution | Stock fallback when a matching asset passes relevance checks. |

## Architecture decisions

1. **No hosted renderer is mandatory.** Runway, HeyGen and Makemancer remain optional adapters, never required to create/export a video.
2. **ComfyUI is the generation runtime, not the product UI.** The Studio stores workflows, submits jobs, tracks outputs, and selects a workflow for automatic scene generation.
3. **Wan 2.2 is the first video model.** Start with the 5B workflow; use a remote GPU worker when the local PC lacks sufficient memory. Generated shot duration and resolution depend on the workflow.
4. **Ollama is the local scriptwriter.** Set LLM_PROVIDER=ollama to avoid Gemini API quotas.
5. **Piper is an offline voice option, not a Tunisian voice solution.** Keep language matching strict and never silently switch Arabic narration to English.
6. **MakeMyClip is an editor, not a generator.** The Studio can import a rendered MP4 into a new timeline project.
7. **FFmpeg remains the deterministic finishing layer.** It handles caption overlays, transitions, optional licensed music with voice ducking, loudness normalization and export.
8. **Quality gates outrank automation.** Reject unrelated stock images and anachronistic visuals; record AI provenance; inspect real frames and listen to output before release.

## Why the core is self-hosted

- No per-video credits are charged by this application when using ComfyUI, Ollama, Piper and local FFmpeg.
- There is no artificial video-count quota in the core code. Actual throughput is limited by GPU time, RAM/VRAM, disk, electricity and worker availability.
- Model weights and workflows stay on user-controlled storage; model weights are not committed to Git.
- Hosted tools can still be used when they offer a measurable quality advantage, but they are not hard dependencies.

## Current implementation boundary

The repository now has the ComfyUI Studio UI/API, saved workflow and job records, image upload, output preview, automatic AI scene fallback, model catalogue, optional MakeMyClip timeline import, Ollama LLM and Piper TTS adapters. Full multi-user SaaS, distributed queue orchestration, automatic model installation, full in-browser node graph editor, and a dedicated cloud-GPU fleet manager remain future work.