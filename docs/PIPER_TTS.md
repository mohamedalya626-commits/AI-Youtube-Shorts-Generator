# Offline Piper TTS

The audio engine now checks an explicitly configured Piper voice before falling back to eSpeak/pyttsx3. It refuses to use a Piper model whose declared language does not match the requested narration language.

## Arabic voice setup

1. Install the Piper runtime: `pip install piper-tts`.
2. Download the ONNX model and its matching JSON config into `models/voices/`:
   - [Arabic Jordanian Kareem medium model](https://huggingface.co/rhasspy/piper-voices/resolve/main/ar/ar_JO/kareem/medium/ar_JO-kareem-medium.onnx)
   - [Matching model config](https://huggingface.co/rhasspy/piper-voices/resolve/main/ar/ar_JO/kareem/medium/ar_JO-kareem-medium.onnx.json)
3. Set these values in `.env`:
   ```dotenv
   PIPER_MODEL=models/voices/ar_JO-kareem-medium.onnx
   PIPER_CONFIG=models/voices/ar_JO-kareem-medium.onnx.json
   PIPER_LANGUAGE=ar_JO
TTS_PROVIDER=piper
   ```

This is an offline Arabic voice with a Jordanian pronunciation profile. It is **not Tunisian dialect**. Use it only when that voice is acceptable for the content; otherwise keep Edge TTS or supply a separately licensed Arabic/Tunisian voice model. The official Piper voice repository lists its model assets under MIT, but re-check the exact voice's current model card and terms before commercial distribution.

Piper is a fallback, not a promise of human-quality pronunciation. Always listen to the final narration, especially names, Tunisian expressions, dates and numbers.
