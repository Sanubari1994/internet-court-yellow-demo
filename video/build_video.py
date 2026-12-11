#!/usr/bin/env python3
"""Assemble the Mission 101 demo video from rendered frames.

6 scenes, subtle Ken Burns zoom, 0.6s crossfades, total ~44s (max 45s).
Usage: python3 build_video.py [output.mp4]
"""
import subprocess, sys, os

HERE = os.path.dirname(os.path.abspath(__file__))
FRAMES = os.path.join(HERE, "frames")
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "demo-45s.mp4")

# (frame, duration_seconds)
SCENES = [
    ("s1_title.png", 5),
    ("s2_deal.png", 8),
    ("s3_dispute.png", 8),
    ("s4_verdict.png", 11),
    ("s5_settle.png", 7),
    ("s6_end.png", 5),
]
FADE = 0.6
FPS = 30

inputs = []
filters = []
for i, (name, dur) in enumerate(SCENES):
    inputs += ["-framerate", str(FPS), "-loop", "1", "-t", str(dur), "-i", os.path.join(FRAMES, name)]
    # slow zoom 1.00 -> ~1.06, centered
    filters.append(
        f"[{i}:v]scale=2560:1440,zoompan=z='1+0.06*on/{int(dur*FPS)}':"
        f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s=1280x720:fps={FPS},"
        f"format=yuv420p[v{i}]"
    )

# chain xfades
cur = "v0"
offset = SCENES[0][1] - FADE
for i in range(1, len(SCENES)):
    filters.append(
        f"[{cur}][v{i}]xfade=transition=fade:duration={FADE}:offset={offset:.2f}[x{i}]"
    )
    cur = f"x{i}"
    offset += SCENES[i][1] - FADE

total = sum(d for _, d in SCENES) - FADE * (len(SCENES) - 1)
filters.append(f"[{cur}]format=yuv420p[out]")

cmd = [
    "ffmpeg", "-y",
    *inputs,
    "-filter_complex", ";".join(filters),
    "-map", "[out]",
    "-c:v", "libx264", "-preset", "medium", "-crf", "20",
    "-movflags", "+faststart",
    "-t", f"{total:.2f}",
    OUT,
]
print("total duration: %.1fs" % total)
print(" ".join(cmd[:6]), "...")
r = subprocess.run(cmd, capture_output=True, text=True)
if r.returncode != 0:
    print(r.stderr[-3000:])
    sys.exit(1)
print("wrote", OUT)
r2 = subprocess.run(
    ["ffprobe", "-v", "error", "-show_entries", "format=duration,size",
     "-of", "default=noprint_wrappers=1", OUT],
    capture_output=True, text=True)
print(r2.stdout)
