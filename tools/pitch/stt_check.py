"""Transcribe each narration clip back with Sarvam STT so we can compare it to the script."""
import json, os, pathlib, uuid, urllib.request, sys

here = pathlib.Path(__file__).parent
key = os.environ["SARVAM_API_KEY"]
only = sys.argv[1:]
for sc in json.loads((here / "script.json").read_text(encoding="utf-8")):
    if only and sc["id"] not in only:
        continue
    wav = (here / "audio" / f"{sc['id']}.wav").read_bytes()
    b = uuid.uuid4().hex
    parts = []
    for name, val in [("model", "saarika:v2.5"), ("language_code", "en-IN")]:
        parts.append(f'--{b}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{val}\r\n'.encode())
    parts.append(f'--{b}\r\nContent-Disposition: form-data; name="file"; filename="a.wav"\r\nContent-Type: audio/wav\r\n\r\n'.encode() + wav + b"\r\n")
    parts.append(f"--{b}--\r\n".encode())
    req = urllib.request.Request("https://api.sarvam.ai/speech-to-text", data=b"".join(parts), method="POST",
                                 headers={"api-subscription-key": key, "Content-Type": f"multipart/form-data; boundary={b}"})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            t = json.load(r).get("transcript")
    except urllib.error.HTTPError as e:
        t = f"HTTP {e.code} {e.read()[:300]}"
    print(f"[{sc['id']}]\n  SCRIPT: {sc['text']}\n  HEARD : {t}\n")
