# Realistic 3D character production

The project is moving from stock-footage assembly toward reusable 3D characters and shot-based cinematic rendering. The stock workflow remains available until the 3D path passes real asset and render tests.

## Character generation: Ara 3D Gen

The first reproducible character-build path uses the open-source Ara 3D Gen CLI:

- Character definition: `characters/wu_zetian.ara-character.json`.
- Generator version is pinned in CI to `ara3d@0.28.0`.
- Output formats: GLB, FBX and ZIP bundle.
- Initial animation set: locomotion.
- The workflow downloads/caches the CC0 MakeHuman character data and attaches generated files to the GitHub Actions run.
- Code licence: MIT; base character data: CC0; motion capture is sourced from the CMU Graphics Lab database. Preserve the licence bundle with exports and check every added garment, texture, voice and music asset separately.

Run it from GitHub Actions using **Build Wu Zetian 3D Character**. It also runs automatically when the character definition or workflow changes.

The initial preset is a feminine base-character draft, not a historically accurate Wu Zetian likeness or Tang-dynasty costume. The face, hair, clothing, colours and accessories still need art direction and approval. Do not describe this first generated model as the finished historical character.

## Production stages

1. **Character asset:** generate or license a consistent model with clean mesh, UV/PBR materials, and a named armature/rig.
2. **Character identity:** save the approved model, wardrobe variants, materials, rig version, voice ID, and asset/license provenance under one stable character ID.
3. **Animation:** import motion clips or create them in Blender; retarget them to the character rig. Keep named animation clips/actions per shot.
4. **Shot design:** define character, action, camera, lens, framing, lighting, environment, duration, and dialogue/audio for each shot.
5. **Render:** Blender runs headlessly and renders H.264 video. FFmpeg can later assemble shots, narration, subtitles, music, and transitions.
6. **Continuity checks:** all shots should use the same character asset and rig version unless a deliberate change is specified.

## Blender renderer

The `modules/three_d/renderer.py` adapter validates configuration and launches Blender without a paid API. The Blender scene script imports GLB/GLTF/FBX assets, can open a native BLEND project, assigns a named animation Action, creates a portrait camera and three-point area lighting, and renders an MP4.

Example command:

    python render_3d.py --config examples/wu_zetian_shot.example.json

Set `BLENDER_BIN` if Blender is not on PATH. The example render config expects a character asset at the path shown; download the generated character artifact from the Actions run and place the GLB there before rendering.

## Honest current limits

- Ara's generated character is a reusable rigged 3D asset, not a finished cinematic episode.
- The first preset is only a base model; period-accurate Tang clothing, hair, facial likeness, and materials remain to be designed.
- Facial performance capture, robust Arabic lip-sync, custom palace environments, crowd simulation, and automated long-form scene continuity still need integration and testing.
- Ara 3D Studio's own film editor is for short multi-scene films; the one-hour episode requires our own shot sequencing and render orchestration.
- Open-source software removes per-generation vendor credits, not compute, storage, electricity, or cloud-GPU costs.
