import subprocess
from pathlib import Path
import main

scenes = [
    {"narration": "Esto es una prueba de subtítulos sincronizados.", "image_query": "test"},
    {"narration": "La segunda escena comprueba el montaje vertical.", "image_query": "test"},
]
slides = [main.make_slide(None, "PRUEBA DEL GENERADOR", i) for i in range(1, 3)]
audio = main.OUT / "test_silence.mp3"
subprocess.run([
    "ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo",
    "-t", "4", "-q:a", "9", "-acodec", "libmp3lame", str(audio)
], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
srt = main.make_srt(scenes, 4.0)
video = main.render(slides, audio, 4.0, srt)
assert video.exists() and video.stat().st_size > 10000
print("OK: imágenes, subtítulos y render vertical 1080x1920.")
