import json, os, re, subprocess, sys, textwrap, tempfile
from pathlib import Path
import requests
import edge_tts
from PIL import Image, ImageDraw, ImageFont
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
from google.oauth2.credentials import Credentials

ROOT = Path(__file__).parent
OUT = ROOT / "output"
OUT.mkdir(exist_ok=True)
API_KEY = os.getenv("GEMINI_API_KEY", "")
VOICE = os.getenv("TTS_VOICE", "es-ES-AlvaroNeural")
MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

def gemini_script():
    if not API_KEY:
        raise RuntimeError("Missing GEMINI_API_KEY secret")
    prompt = """Escribe un guion ORIGINAL en español de España para un vídeo de curiosidades de 60-90 segundos.
Elige un hecho verificable, evita salud, política y sucesos violentos. No inventes cifras ni fuentes.
Devuelve SOLO JSON válido con este formato:
{"title":"título breve","description":"descripción con aviso de que es divulgativo","scenes":[{"narration":"2-3 frases de narración","image_query":"consulta visual breve en inglés"}]}
Incluye entre 6 y 8 escenas. No uses listas ni emojis en la narración."""
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent?key={API_KEY}"
    resp = requests.post(url, json={"contents":[{"parts":[{"text":prompt}]}],
        "generationConfig":{"temperature":0.8,"responseMimeType":"application/json"}}, timeout=90)
    resp.raise_for_status()
    raw = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
    data = json.loads(raw)
    if not data.get("scenes") or len(data["scenes"]) < 4:
        raise ValueError("Gemini returned an incomplete script")
    return data

def commons_image(query, index):
    endpoint = "https://commons.wikimedia.org/w/api.php"
    params = {"action":"query","format":"json","generator":"search","gsrsearch":query,
              "gsrnamespace":6,"gsrlimit":8,"prop":"imageinfo","iiprop":"url|extmetadata",
              "iiurlwidth":1280}
    r = requests.get(endpoint, params=params, headers={"User-Agent":"CuriosidadesAutomatic/1.0 (educational video project)"}, timeout=40)
    r.raise_for_status()
    pages = r.json().get("query",{}).get("pages",{})
    for page in pages.values():
        info = page.get("imageinfo",[{}])[0]
        meta = info.get("extmetadata",{})
        license_name = meta.get("LicenseShortName",{}).get("value","")
        if not info.get("thumburl") or not license_name:
            continue
        img = requests.get(info["thumburl"], headers={"User-Agent":"CuriosidadesAutomatic/1.0"}, timeout=60)
        if img.ok:
            path = OUT / f"scene_{index:02d}.jpg"
            path.write_bytes(img.content)
            attribution = meta.get("Artist",{}).get("value","Unknown author")
            source = info.get("descriptionurl","")
            return path, f'{page.get("title","")} — {attribution}; {license_name}; {source}'
    raise RuntimeError(f"No suitable Wikimedia Commons image found for: {query}")

def make_slide(image_path, text, index):
    img = Image.open(image_path).convert("RGB").resize((1280,720))
    # Dark translucent caption panel
    overlay = Image.new("RGBA", img.size, (0,0,0,0))
    d = ImageDraw.Draw(overlay)
    d.rectangle((35,500,1245,690), fill=(0,0,0,175))
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 40)
    except OSError:
        font = ImageFont.load_default()
    lines = textwrap.wrap(text, width=48)[:3]
    y = 535
    for line in lines:
        d.text((65,y), line, font=font, fill="white", stroke_width=1, stroke_fill="black")
        y += 48
    final = Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")
    path = OUT / f"slide_{index:02d}.jpg"
    final.save(path, quality=90)
    return path

async def make_voice(text):
    path = OUT / "voice.mp3"
    communicate = edge_tts.Communicate(text, VOICE, rate="+2%")
    await communicate.save(str(path))
    return path

def render(slides, audio, duration):
    # A single still per scene, timed evenly; FFmpeg creates a 720p MP4.
    concat = OUT / "slides.txt"
    each = duration / len(slides)
    with concat.open("w", encoding="utf-8") as f:
        for slide in slides:
            f.write(f"file '{slide.resolve().as_posix()}'\n")
            f.write(f"duration {each:.3f}\n")
        f.write(f"file '{slides[-1].resolve().as_posix()}'\n")
    video = OUT / "curiosidad.mp4"
    cmd = ["ffmpeg","-y","-f","concat","-safe","0","-i",str(concat),"-i",str(audio),
           "-vf","fps=30,format=yuv420p","-c:v","libx264","-preset","veryfast",
           "-t",f"{duration:.2f}","-c:a","aac","-b:a","128k","-shortest",str(video)]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    return video

def upload(video, title, description):
    token = os.getenv("YOUTUBE_TOKEN_JSON")
    if not token:
        raise RuntimeError("Missing YOUTUBE_TOKEN_JSON secret")
    info = json.loads(token)
    creds = Credentials.from_authorized_user_info(info, scopes=["https://www.googleapis.com/auth/youtube.upload"])
    youtube = build("youtube","v3",credentials=creds)
    body = {"snippet":{"title":title[:100],"description":description[:4500] + "\n\nImágenes: consulta las atribuciones en el archivo media_credits.txt del proyecto.","categoryId":"27","defaultLanguage":"es"},
            "status":{"privacyStatus":os.getenv("YOUTUBE_PRIVACY","private"),"selfDeclaredMadeForKids":False}}
    request = youtube.videos().insert(part="snippet,status",body=body,media_body=MediaFileUpload(str(video),mimetype="video/mp4",resumable=True))
    response = request.execute()
    print("Uploaded video:", response.get("id"))
    return response.get("id")

def main():
    data = gemini_script()
    narration = " ".join(scene["narration"].strip() for scene in data["scenes"])
    credits, slides = [], []
    for i, scene in enumerate(data["scenes"], 1):
        image, credit = commons_image(scene.get("image_query","science nature"), i)
        credits.append(credit)
        slides.append(make_slide(image, scene["narration"], i))
    (OUT / "media_credits.txt").write_text("\n".join(credits), encoding="utf-8")
    import asyncio
    audio = asyncio.run(make_voice(narration))
    # MP3 duration via ffprobe
    probe = subprocess.run(["ffprobe","-v","error","-show_entries","format=duration","-of","default=noprint_wrappers=1:nokey=1",str(audio)],capture_output=True,text=True,check=True)
    duration = float(probe.stdout.strip())
    video = render(slides,audio,duration)
    print("Rendered:", video)
    if os.getenv("UPLOAD_TO_YOUTUBE","false").lower() == "true":
        upload(video,data["title"],data.get("description","Vídeo divulgativo en español."))
    else:
        print("Upload disabled; set UPLOAD_TO_YOUTUBE=true after OAuth setup.")

if __name__ == "__main__":
    main()
