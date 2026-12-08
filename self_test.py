import subprocess, tempfile
from pathlib import Path
import main
from PIL import Image

main.OUT=Path(tempfile.mkdtemp(prefix="curiosidades-smoke-"))
main.OUT.mkdir(parents=True,exist_ok=True)
scenes=[{"narration":"Prueba de fondo en movimiento y subtítulos sincronizados.","image_query":"test"},{"narration":"Segunda escena para comprobar el montaje.","image_query":"test"}]
duration=4.0
audio=main.OUT/"silence.mp3"
subprocess.run(["ffmpeg","-y","-f","lavfi","-i","anullsrc=r=44100:cl=stereo","-t",str(duration),"-q:a","9","-acodec","libmp3lame",str(audio)],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
for kind,width,height in [("short",1080,1920),("long",1920,1080)]:
    main.W,main.H=width,height
    segments=[]
    for i in range(1,3):
        img=main.fallback_image(i)
        segments.append(main.make_segment("image",img,i,2.0))
    srt=main.make_srt(scenes,duration)
    video=main.render(segments,audio,duration,srt,f"test_{kind}.mp4")
    assert video.exists() and video.stat().st_size>10000
    probe=subprocess.run(["ffprobe","-v","error","-select_streams","v:0","-show_entries","stream=width,height","-of","csv=s=x:p=0",str(video)],capture_output=True,text=True,check=True)
    assert probe.stdout.strip()==f"{width}x{height}",probe.stdout
    if kind=="long":
        thumbnail=main.make_thumbnail(video,"Una curiosidad sorprendente para probar DatoNexo")
        with Image.open(thumbnail) as image:
            assert image.size==(1280,720),image.size
        description=main.build_description({"description":"Descripción de prueba"},scenes,duration,kind)
        assert "00:00" in description and "CAPÍTULOS" in description
        print("OK: miniatura 1280x720 y capítulos.")
    print(f"OK: {kind} {width}x{height} con subtítulos.")
print("OK: ambos formatos.")
