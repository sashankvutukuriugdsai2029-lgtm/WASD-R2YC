# Narrated demo video

Rebuilds `web/demo/neuroloop-pitch.mp4`: branded cards and the live app, recorded scene by scene, with a Sarvam AI voice.

1. Start the app on port 7860.
2. Generate the voice. Each scene in `script.json` becomes one clip in `audio/`:
   `SARVAM_API_KEY=... python tts.py`
3. Check the voice by transcribing each clip back and comparing it to the script:
   `SARVAM_API_KEY=... python stt_check.py`
4. Record the scenes in headless Chromium. This writes `frames/` and `timeline.json`:
   `node record.js <playwright-core dir> <chrome.exe>`
5. Encode the MP4. `build.py` places each voice clip at the time its scene started:
   `python build.py <ffmpeg.exe> neuroloop-pitch.mp4`

`ffmpeg` can come from `uv run --with imageio-ffmpeg`. The key is read only from the environment and is never written to disk. Generated audio and frames are not committed.
