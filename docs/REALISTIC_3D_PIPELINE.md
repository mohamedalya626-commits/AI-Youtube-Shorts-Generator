# Realistic 3D character production

The project is moving from stock-footage assembly toward reusable 3D characters and shot-based cinematic rendering. The stock workflow remains available until the 3D path passes real asset and render tests.

## Production stages

1. **Character asset:** create or license a consistent model with clean mesh, UV/PBR materials, and a named armature/rig.
2. **Character identity:** save the approved model, wardrobe variants, materials, rig version, voice ID, and asset/license provenance under one stable character ID.
3. **Animation:** import motion clips or create them in Blender; retarget them to the character rig. Named Blender Actions are selected per shot.
4. **Shot design:** define character, action, camera, lens, framing, lighting, environment, duration, and dialogue/audio for each shot.
5. **Render:** Blender runs headlessly and renders H.264 video. FFmpeg can later assemble shots, narration, subtitles, music, and transitions.
6. **Continuity checks:** all shots should use the same character asset and rig version unless a deliberate change is specified.

## Current implementation

The modules/three_d/renderer.py adapter validates configuration and launches Blender without a paid API. The Blender scene script imports GLB/GLTF/FBX assets, can open a native BLEND project, assigns a named animation Action, creates a portrait camera and three-point area lighting, and renders an MP4.

Example command:

    python render_3d.py --config examples/wu_zetian_shot.example.json

Set BLENDER_BIN if Blender is not on PATH. The example character path is a placeholder; it is not a generated Wu Zetian model.

## Honest current limits

- This is the first render-engine foundation, not a complete AI character generator.
- A rigged GLB/FBX/BLEND character and compatible animation Action are required.
- High-quality character creation, facial performance capture, lip sync, crowd simulation, and automated environment generation are separate stages and must be integrated and tested before claiming full TV-series production.
- Blender is open source; compute, storage, and cloud GPU time are not unlimited.
- Check licenses and commercial-use terms for every model, motion clip, texture, font, and voice used in a published episode.
