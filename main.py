import asyncio
import html
import json
import os
import re
import subprocess
import textwrap
from pathlib import Path

import edge_tts
import requests
from PIL import Image, ImageDraw, ImageFont
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

ROOT = Path(__file__).parent
OUT = ROOT / "output"
OUT.mkdir(exist_ok=True)
API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
VOICE = os.getenv("TTS_VOICE", "es-ES-AlvaroNeural")
MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
W, H = 1080, 1920
HEADERS = {"User-Agent": "CuriosidadesAutomatic/1.0 (educational video project)"}


def gemini_script():
    if not API_KEY:
        raise RuntimeError("Falta el secreto GEMINI_API_KEY en Settings > Secrets and variables > Actions.")
    prompt = """Crea un guion ORIGINAL en español de España para un YouTube Short de 45-60 segundos sobre una curiosidad sorprendente y verificable.
Evita salud, política, sucesos violentos, teorías conspirativas y datos dudosos. No inventes cifras, fechas ni fuentes.
Devuelve SOLO JSON válido con este formato:
{"title":"título atractivo de máximo 65 caracteres","description":"descripción breve y prudente","scenes":[{"narration":"una o dos frases cortas","image_query":"visual search terms in English"}]}
Incluye exactamente 6 escenas. Empieza con un gancho fuerte, desarrolla el dato y termina con una conclusión. Sin emojis ni listas."""
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent?key={API_KEY}"
    response = requests.post(url, json={
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.65, "responseMimeType": "application/json"}
    }, timeout=90)
    response.raise_for_status()
    raw = response.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
    raw = raw.removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    data = json.loads(raw)
    scenes = data.get("scenes", [])
    if not data.get("title") or len(scenes) < 5:
        raise ValueError("Gemini devolvió un guion incompleto.")
    for scene in scenes:
        if not scene.get("narration") or not scene.get("image_query"):
            raise ValueError("Una escena no contiene narración o búsqueda visual.")
    return data


def find_commons_image(query, index):
    endpoint = "https://commons.wikimedia.org/w/api.php"
    params = {
        "action": "query", "format": "json", "generator": "search",
        "gsrsearch": query, "gsrnamespace": 6, "gsrlimit": 10,
        "prop": "imageinfo", "iiprop": "url|extmetadata", "iiurlwidth": 1200
    }
    response = requests.get(endpoint, params=params, headers=HEADERS, timeout=40)
    response.raise_for_status()
    pages = response.json().get("query", {}).get("pages", {})
    for page in pages.values():
        info = page.get("imageinfo", [{}])[0]
        meta = info.get("extmetadata", {})
        license_name = html.unescape(meta.get("LicenseShortName", {}).get("value", "")).strip()
        thumb = info.get("thumburl")
        if not thumb or not license_name:
            continue
        image_response = requests.get(thumb, headers=HEADERS, timeout=60)
        if image_response.ok:
            path = OUT / f"source_{index:02d}.jpg"
            path.write_bytes(image_response.content)
            artist = html.unescape(meta.get("Artist", {}).get("value", "Autor no indicado"))
            artist = re.sub("<[^>]+>", "", artist)
            source = info.get("descriptionurl", "")
            return path, f"{page.get('title', '')} — {artist}; licencia {license_name}; {source}"
    return None, f"No se encontró imagen reutilizable para: {query}"


def fallback_image(index):
    image = Image.new("RGB", (W, H))
    draw = ImageDraw.Draw(image)
    top = (12 + index * 9, 24 + index * 5, 65 + index * 7)
    bottom = (65, 35, 115 + index * 8)
    for y in range(H):
        t = y / H
        color = tuple(int(top[c] * (1 - t) + bottom[c] * t) for c in range(3))
        draw.line((0, y, W, y), fill=color)
    draw.ellipse((150, 480, 930, 1260), outline=(110, 150, 255), width=12)
    draw.ellipse((260, 590, 820, 1150), outline=(180, 120, 255), width=8)
    return image


def make_slide(image_path, title, index):
    if image_path:
        try:
            source = Image.open(image_path).convert("RGB")
            scale = max(W / source.width, H / source.height)
            source = source.resize((int(source.width * scale), int(source.height * scale)), Image.Resampling.LANCZOS)
            left = (source.width - W) // 2
            top = (source.height - H) // 2
            img = source.crop((left, top, left + W, top + H))
        except Exception:
            img = fallback_image(index)
    else:
        img = fallback_image(index)
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    draw.rectangle((0, 0, W, 250), fill=(0, 0, 0, 125))
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 46)
    except OSError:
        font = ImageFont.load_default()
    lines = textwrap.wrap(title, width=28)[:2]
    y = 55
    for line in lines:
        draw.text((55, y), line, font=font, fill="white", stroke_width=2, stroke_fill="black")
        y += 65
    result = Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")
    path = OUT / f"slide_{index:02d}.jpg"
    result.save(path, quality=91)
    return path


async def make_voice(text):
    path = OUT / "voice.mp3"
    await edge_tts.Communicate(text, VOICE, rate="+2%").save(str(path))
    return path


def make_srt(scenes, duration):
    weights = [max(1, len(s["narration"].split())) for s in scenes]
    total = sum(weights)
    cursor = 0.0
    entries = []
    for i, (scene, weight) in enumerate(zip(scenes, weights), 1):
        end = duration if i == len(scenes) else cursor + duration * weight / total
        text = scene["narration"].strip()
        # Split long captions into readable chunks.
        words = text.split()
        chunks = [" ".join(words[j:j + 7]) for j in range(0, len(words), 7)]
        span = max(0.5, (end - cursor) / max(1, len(chunks)))
        for chunk in chunks:
            chunk_end = min(end, cursor + span)
            def stamp(seconds):
                ms = int(seconds * 1000)
                h, ms = divmod(ms, 3600000)
                m, ms = divmod(ms, 60000)
                s, ms = divmod(ms, 1000)
                return f"{h:02}:{m:02}:{s:02},{ms:03}"
            entries.append(f"{len(entries)+1}\n{stamp(cursor)} --> {stamp(chunk_end)}\n{chunk}\n")
            cursor = chunk_end
        cursor = end
    srt = OUT / "subtitles.srt"
    srt.write_text("\n".join(entries), encoding="utf-8")
    return srt


def render(slides, audio, duration, srt):
    concat = OUT / "slides.txt"
    weights = [1] * len(slides)
    each = duration / len(slides)
    with concat.open("w", encoding="utf-8") as file:
        for slide in slides:
            file.write(f"file '{slide.resolve().as_posix()}'\n")
            file.write(f"duration {each:.3f}\n")
        file.write(f"file '{slides[-1].resolve().as_posix()}'\n")
    video = OUT / "curiosidad_short.mp4"
    subtitle_path = srt.resolve().as_posix().replace(":", "\\:")
    vf = f"subtitles='{subtitle_path}':force_style='FontName=DejaVu Sans,FontSize=18,PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,BorderStyle=1,Outline=3,Shadow=1,Alignment=2,MarginV=180'"
    cmd = [
        "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat), "-i", str(audio),
        "-vf", vf, "-r", "30", "-s", f"{W}x{H}", "-c:v", "libx264",
        "-preset", "veryfast", "-pix_fmt", "yuv420p", "-t", f"{duration:.2f}",
        "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", "-shortest", str(video)
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    return video


def upload(video, title, description):
    token = os.getenv("YOUTUBE_TOKEN_JSON", "").strip()
    if not token:
        raise RuntimeError("Falta el secreto YOUTUBE_TOKEN_JSON.")
    info = json.loads(token)
    credentials = Credentials.from_authorized_user_info(
        info, scopes=["https://www.googleapis.com/auth/youtube.upload"]
    )
    youtube = build("youtube", "v3", credentials=credentials)
    body = {
        "snippet": {
            "title": title[:100],
            "description": description[:4000] + "\n\nCréditos de imágenes: consulta media_credits.txt en los archivos del vídeo.",
            "categoryId": "27", "defaultLanguage": "es"
        },
        "status": {
            "privacyStatus": os.getenv("YOUTUBE_PRIVACY", "private"),
            "selfDeclaredMadeForKids": False
        }
    }
    result = youtube.videos().insert(
        part="snippet,status", body=body,
        media_body=MediaFileUpload(str(video), mimetype="video/mp4", resumable=True)
    ).execute()
    print("Vídeo subido a YouTube. ID:", result.get("id"))


def main():
    data = gemini_script()
    scenes = data["scenes"]
    narration = " ".join(scene["narration"].strip() for scene in scenes)
    credits, slides = [], []
    for i, scene in enumerate(scenes, 1):
        image, credit = find_commons_image(scene["image_query"], i)
        credits.append(credit)
        slides.append(make_slide(image, data["title"], i))
        print(f"Escena {i}/{len(scenes)} preparada.")
    (OUT / "media_credits.txt").write_text("\n".join(credits), encoding="utf-8")
    audio = asyncio.run(make_voice(narration))
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(audio)],
        capture_output=True, text=True, check=True
    )
    duration = float(probe.stdout.strip())
    subtitles = make_srt(scenes, duration)
    video = render(slides, audio, duration, subtitles)
    (OUT / "video_info.txt").write_text(
        f"Título: {data['title']}\nDuración: {duration:.1f} segundos\nFormato: 1080x1920 vertical\n",
        encoding="utf-8"
    )
    print("Vídeo generado:", video)
    if os.getenv("UPLOAD_TO_YOUTUBE", "false").lower() == "true":
        upload(video, data["title"], data.get("description", "Curiosidades"))
    else:
        print("Subida desactivada: vídeo generado para revisión.")


if __name__ == "__main__":
    main()
