"""Turn captured frames + narration clips into an H.264/AAC MP4."""
import json, pathlib, subprocess, sys

here = pathlib.Path(__file__).parent
ff = sys.argv[1]; out = sys.argv[2]
tl = json.loads((here / "timeline.json").read_text())
frames, scenes, end = tl["frames"], tl["timeline"], tl["end"]
t0 = frames[0][1]

lines = ["ffconcat version 1.0"]
for i, (name, ts) in enumerate(frames):
    nxt = frames[i + 1][1] if i + 1 < len(frames) else end
    lines += [f"file 'frames/{name}'", f"duration {max(nxt - ts, 0.001):.4f}"]
lines.append(f"file 'frames/{frames[-1][0]}'")
(here / "frames.ffconcat").write_text("\n".join(lines))

cmd = [ff, "-y", "-hide_banner", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(here / "frames.ffconcat")]
filters = []
for k, s in enumerate(scenes):
    cmd += ["-i", str(here / "audio" / f"{s['id']}.wav")]
    ms = int(round((s["at"] - t0) * 1000))
    filters.append(f"[{k + 1}:a]aresample=48000,adelay={ms}|{ms}[a{k}]")
    print(f"{s['id']:12s} voice at {ms / 1000:6.2f}s  ({s['dur']}s)")
dur = end - t0
filters.append("".join(f"[a{k}]" for k in range(len(scenes))) + f"amix=inputs={len(scenes)}:normalize=0,volume=0.89,apad,atrim=0:{dur:.3f},afade=t=out:st={dur - 0.8:.3f}:d=0.8[a]")
filters.append(f"[0:v]fps=30,scale=1920:1080:flags=lanczos:in_range=pc:out_range=tv:out_color_matrix=bt709,format=yuv420p,fade=t=in:st=0:d=0.5,fade=t=out:st={dur - 0.8:.3f}:d=0.8[v]")
cmd += ["-filter_complex", ";".join(filters), "-map", "[v]", "-map", "[a]", "-t", f"{dur:.3f}",
        "-c:v", "libx264", "-preset", "slow", "-crf", "20", "-tune", "stillimage", "-profile:v", "high",
        "-pix_fmt", "yuv420p", "-color_range", "tv", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-c:a", "aac", "-b:a", "192k", "-ac", "2", "-movflags", "+faststart", out]
subprocess.run(cmd, check=True)
print("wrote", out, f"{dur:.1f}s")
