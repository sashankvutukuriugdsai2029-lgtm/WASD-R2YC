"""Generate one WAV per scene with Sarvam TTS. Key comes from SARVAM_API_KEY (never written to disk)."""
import base64, json, os, sys, urllib.request, wave, pathlib

here = pathlib.Path(__file__).parent
out = here / "audio"; out.mkdir(exist_ok=True)
key = os.environ["SARVAM_API_KEY"]
speaker = os.environ.get("SPEAKER", "shubh")
pace = float(os.environ.get("PACE", "1.0"))
only = sys.argv[1:]  # optional scene ids
durs = {}
for sc in json.loads((here / "script.json").read_text(encoding="utf-8")):
    if only and sc["id"] not in only:
        continue
    body = json.dumps({"text": sc["text"], "language_code": "en-IN", "model": "bulbul:v3", "speaker": speaker,
                       "pace": pace, "speech_sample_rate": 48000, "enable_preprocessing": True}).encode()
    req = urllib.request.Request("https://api.sarvam.ai/text-to-speech", data=body, method="POST",
                                 headers={"api-subscription-key": key, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            data = json.load(r)
    except urllib.error.HTTPError as e:
        print(sc["id"], "HTTP", e.code, e.read()[:400]); sys.exit(1)
    raw = b"".join(base64.b64decode(a) for a in data["audios"])
    f = out / f"{sc['id']}.wav"; f.write_bytes(raw)
    with wave.open(str(f)) as w:
        durs[sc["id"]] = round(w.getnframes() / w.getframerate(), 2)
    print(sc["id"], durs[sc["id"]], "s")
prev = json.loads((here / "durations.json").read_text()) if (here / "durations.json").exists() else {}
prev.update(durs)
(here / "durations.json").write_text(json.dumps(prev, indent=1))
print("total", round(sum(prev.values()), 1), "s")
