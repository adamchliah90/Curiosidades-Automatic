import subprocess
import tempfile
from pathlib import Path
import main

# Keep smoke-test media out of output/, which is reserved for real generated Shorts.
main.OUT = Path(tempfile.mkdtemp(prefix="curiosidades-smoke-"))
main.OUT.mkdir(parents=True, exist_ok=True)

scenes = [
    {"narration": "Prueba de fondo en movimiento y subtítulos sincronizados.", "image_query": "test"},
    {"narration": "Segunda escena para comprobar el montaje vertical.", "image_query": "test"},
]
duration = 4.0
segments = []
for i in range(1, 3):
    image = main.fallback_image(i)
    segments.append(main.make_segment("image", image, i, 2.0))

audio = main.OUT / "test_silence.mp3"
subprocess.run([
    "ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo",
    "-t", str(duration), "-q:a", "9", "-acodec", "libmp3lame", str(audio)
], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)

srt = main.make_srt(scenes, duration)
video = main.render(segments, audio, duration, srt)
assert video.exists() and video.stat().st_size > 10000
probe = subprocess.run([
    "ffprobe", "-v", "error", "-select_streams", "v:0",
    "-show_entries", "stream=width,height", "-of", "csv=s=x:p=0", str(video)
], capture_output=True, text=True, check=True)
assert probe.stdout.strip() == "1080x1920", probe.stdout
print("OK: fondos animados, subtítulos y MP4 vertical 1080x1920.")
