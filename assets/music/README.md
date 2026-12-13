# Local background music

Place only music you own or are licensed to use in this folder. Set `BACKGROUND_MUSIC_FILE` in `.env` to the selected track. The renderer loops it to the video duration, fades it in/out, ducks it under narration with sidechain compression, then normalizes the final mix to the configured loudness target.

No music track is bundled by default. This avoids silently shipping copyrighted music or making an unsupported "licensed music included" claim. Keep the track's source, creator, license, and proof of commercial rights alongside it (for example, `ambient-track.mp3.license.txt`).

Defaults:
- `BACKGROUND_MUSIC_GAIN=0.12` (low background level before ducking)
- `AUDIO_TARGET_LUFS=-14`
- `AUDIO_TRUE_PEAK=-1.5`

The final output is still subject to human listening review; loudness normalization cannot fix poor voice quality or incorrect pronunciation.
