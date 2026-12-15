# Multi-character 3D production: Character Library v1

## Purpose
A series needs a persistent cast, not a newly generated person for every shot.
The Character Library stores each character's stable ID, appearance lock, model
and profile asset references, rig information, animation action map, and voice
profile. Shot plans refer to characters by ID.

## Files
- `characters/library.json`: persistent cast index.
- `characters/*.ara-character.json`: generator input/profile files.
- `assets/characters/<id>/`: intended location for imported, approved model assets.
- `modules/character_library.py`: registry API.

## Rules
1. Every character has a permanent lowercase slug ID. Do not use display names as IDs.
2. Keep the approved appearance prompt, seed/reference images, and costume notes in
   `identity`. Do not regenerate a character just because a new shot is needed.
3. Store model, rig, animation and voice references on the character record.
4. A shot/episode cast contains IDs only; resolve those IDs through
   `CharacterLibrary.resolve_cast()`.
5. Registering an existing ID fails. Use the explicit `update()` method for edits.
6. Missing model files are reported by `asset_status()`; a profile record is not
   proof that its model has been imported.

## Minimal profile
```json
{
  "id": "general_li",
  "name": "General Li",
  "aliases": ["Li"],
  "identity": {
    "appearance_prompt": "Approved face, armor, hair, colors and silhouette.",
    "seed": 42017,
    "reference_images": []
  },
  "assets": {
    "model": "assets/characters/general_li/character.glb",
    "profile": "characters/general_li.ara-character.json"
  },
  "rig": {"format": "glb", "skeleton": "ara3d"},
  "animations": {"idle": "Idle", "walk": "Walk", "run": "Run"},
  "voice": {"language": "zh-CN", "profile_id": "general-li-voice"},
  "metadata": {"role": "supporting"}
}
```

## Usage
```python
from modules.character_library import CharacterLibrary

library = CharacterLibrary(".")
library.register(profile)                 # first approved registration
cast = library.resolve_cast(["wu_zetian", "general_li"])
print(library.asset_status("wu_zetian"))
```

## Next integration stages
- Import the successful character-generation artifact into the approved asset folder.
- Add a cast field to episode/shot manifests and resolve it before Blender rendering.
- Reuse one approved rig/model across shots; select actions by logical animation name.
- Add a Colab worker adapter for GPU-heavy generation/render tasks. The registry stays
  cloud-neutral and does not depend on an active notebook session.


## CI validation
The repository Python checks run on pushes to `channel1/**`; the character registry
unit tests are included in the standard unittest discovery suite.
