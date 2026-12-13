# Commercial licensing and provenance audit

This is an engineering checklist, not legal advice. A repository being open source does not mean every checkpoint, voice, node pack, input image, music track or FFmpeg build is unrestricted.

## Current components and known review points

| Component | Known license / terms | Commercial deployment notes |
|---|---|---|
| This repository | See root LICENSE | Keep notices for bundled dependencies and any copied source. |
| ComfyUI | GPL-3.0 in the upstream repository | The app currently connects to a separately installed ComfyUI server over HTTP and does not vendor its source. If ComfyUI is bundled, modified or distributed with the product, review GPL obligations with counsel. |
| Wan 2.2 TI2V 5B | Model card lists Apache-2.0 | Verify the exact checkpoint, VAE, text encoder, custom nodes and any repackaged files; retain their licenses and notices. |
| Qwen 2.5 3B | Model card lists Apache-2.0 | Verify the exact Ollama tag and model-card terms before commercial distribution. |
| Piper engine / Kareem voice | Piper voice repository lists MIT | Voice is Jordanian Arabic, not Tunisian. Check the exact voice model card and dataset/voice rights. |
| MakeMyClip Editor | MIT | Include MIT notice if redistributed. It is an optional separate editor. |
| MakeMyClip default ffmpeg-static | GPLv3 on Windows, Linux and Intel macOS per its project documentation | For commercial redistribution, use a separately audited FFmpeg build and configure MAKEMYCLIP_FFMPEG_PATH; do not assume the editor's MIT license covers FFmpeg. |
| FFmpeg used by this app | Depends on the exact binary build and enabled codecs | Record ffmpeg -version and ffmpeg -buildconf for the production image. Some distro builds enable GPL components. Choose and comply with the intended LGPL/GPL build. |
| Wikimedia Commons media | Per-file license varies | Keep source URL, author, license and attribution for every selected file. Review share-alike and attribution requirements. |
| Edge TTS / Gemini | Hosted service terms | These are optional hosted paths, not self-hosted. Use Ollama and Piper modes when local generation is required. |
| Background music | No track is bundled | Add only tracks with documented commercial rights and keep proof/license text with each asset. |

## Required before selling or distributing

1. Generate a software bill of materials (SBOM) for Python, Node, ComfyUI custom nodes, FFmpeg and model/voice assets.
2. Pin model IDs, model revisions, ComfyUI commit, custom-node commits and Python/npm dependency versions.
3. Store the full license text and source URL for every model, voice, custom node, music track and stock asset.
4. Verify every Wikimedia image attribution and any ShareAlike obligations in the final video/description.
5. Decide whether ComfyUI is user-installed as a separate service or redistributed as part of the product. Do not silently bundle GPL components.
6. Audit FFmpeg build flags and codecs for the production OS/container.
7. Review all model and voice terms against the intended business model and expected revenue.
8. Keep AI generation provenance sidecars and stock/music credits with each exported project.
9. Have a qualified lawyer review the final distribution and service architecture before commercial launch.

## Product defaults

- No model weights are committed to Git.
- No copyrighted music is bundled.
- Every Commons asset should have an attribution record.
- The local Ollama and Piper paths avoid hosted generation requests when explicitly selected.
- The ComfyUI server should be separately installed and reachable only on a trusted private network.