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
W, H, FPS = 1080, 1920, 30
MAX_CLIP_MB = int(os.getenv("MAX_CLIP_MB", "65"))
HEADERS = {"User-Agent": "CuriosidadesAutomatic/1.1 (educational video project)"}


def run(cmd):
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)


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


def commons_media(query, index, want_video=True):
    """Fetch a reusable Commons video when possible; otherwise fetch a still image."""
    endpoint = "https://commons.wikimedia.org/w/api.php"
    params = {
        "action": "query", "format": "json", "generator": "search",
        "gsrsearch": query, "gsrnamespace": 6, "gsrlimit": 15,
        "prop": "imageinfo", "iiprop": "url|extmetadata|size", "iiurlwidth": 1200
    }
    response = requests.get(endpoint, params=params, headers=HEADERS, timeout=45)
    response.raise_for_status()
    pages = response.json().get("query", {}).get("pages", {})
    candidates = list(pages.values())
    if want_video:
        candidates.sort(key=lambda p: 0 if Path(p.get("title", "")).suffix.lower() in {".webm", ".ogv", ".mp4", ".mov"} else 1)
    for page in candidates:
        info = page.get("imageinfo", [{}])[0]
        meta = info.get("extmetadata", {})
        license_name = html.unescape(meta.get("LicenseShortName", {}).get("value", "")).strip()
        source_url = info.get("descriptionurl", "")
        if not license_name:
            continue
        title = page.get("title", "")
        ext = Path(title).suffix.lower()
        is_video = ext in {".webm", ".ogv", ".mp4", ".mov"}
        if want_video and is_video:
            size = int(info.get("size", 0) or 0)
            if size and size > MAX_CLIP_MB * 1024 * 1024:
                continue
            url = info.get("url")
            if not url:
                continue
            try:
                download = requests.get(url, headers=HEADERS, timeout=(20, 120), stream=True)
                if not download.ok:
                    continue
                path = OUT / f"background_{index:02d}{ext}"
                total = 0
                with path.open("wb") as file:
                    for chunk in download.iter_content(1024 * 512):
                        if not chunk:
                            continue
                        total += len(chunk)
                        if total > MAX_CLIP_MB * 1024 * 1024:
                            file.close()
                            path.unlink(missing_ok=True)
                            break
                        file.write(chunk)
                if path.exists() and path.stat().st_size > 100_000:
                    artist = html.unescape(meta.get("Artist", {}).get("value", "Autor no indicado"))
                    artist = re.sub("<[^>]+>", "", artist)
                    return "video", path, f"{title} — {artist}; licencia {license_name}; {source_url}"
            except requests.RequestException:
                continue
        if not is_video and info.get("thumburl"):
            try:
                img = requests.get(info["thumburl"], headers=HEADERS, timeout=45)
                if img.ok:
                    path = OUT / f"source_{index:02d}.jpg"
                    path.write_bytes(img.content)
                    artist = html.unescape(meta.get("Artist", {}).get("value", "Autor no indicado"))
                    artist = re.sub("<[^>]+>", "", artist)
                    return "image", path, f"{title} — {artist}; licencia {license_name}; {source_url}"
            except requests.RequestException:
                continue
    return None, None, f"No se encontró recurso reutilizable para: {query}"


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
    path = OUT / f"fallback_{index:02d}.jpg"
    image.save(path, quality=90)
    return path


def make_segment(media_type, media_path, index, duration):
    segment = OUT / f"segment_{index:02d}.mp4"
    crop = f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1,fps={FPS},format=yuv420p"
    if media_type == "video":
        vf = crop
        cmd = [
            "ffmpeg", "-y", "-stream_loop", "-1", "-i", str(media_path),
            "-t", f"{duration:.3f}", "-an", "-vf", vf,
            "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p",
            "-r", str(FPS), "-movflags", "+faststart", str(segment)
        ]
    else:
        # A gentle pan/zoom keeps still-image fallbacks moving instead of freezing.
        zoom = f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},zoompan=z='min(zoom+0.0008,1.12)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s={W}x{H}:fps={FPS},format=yuv420p"
        cmd = [
            "ffmpeg", "-y", "-loop", "1", "-framerate", str(FPS), "-i", str(media_path),
            "-t", f"{duration:.3f}", "-an", "-vf", zoom,
            "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p",
            "-r", str(FPS), "-movflags", "+faststart", str(segment)
        ]
    run(cmd)
    return segment


def make_voice(text):
    path = OUT / "voice.mp3"
    asyncio.run(edge_tts.Communicate(text, VOICE, rate="+2%").save(str(path)))
    return path


def make_srt(scenes, duration):
    weights = [max(1, len(s["narration"].split())) for s in scenes]
    total = sum(weights)
    cursor = 0.0
    entries = []
    def stamp(seconds):
        ms = int(seconds * 1000)
        h, ms = divmod(ms, 3600000)
        m, ms = divmod(ms, 60000)
        s, ms = divmod(ms, 1000)
        return f"{h:02}:{m:02}:{s:02},{ms:03}"
    for i, (scene, weight) in enumerate(zip(scenes, weights), 1):
        end = duration if i == len(scenes) else cursor + duration * weight / total
        words = scene["narration"].strip().split()
        chunks = [" ".join(words[j:j + 7]) for j in range(0, len(words), 7)]
        span = max(0.5, (end - cursor) / max(1, len(chunks)))
        for chunk in chunks:
            chunk_end = min(end, cursor + span)
            entries.append(f"{len(entries)+1}\n{stamp(cursor)} --> {stamp(chunk_end)}\n{chunk}\n")
            cursor = chunk_end
        cursor = end
    srt = OUT / "subtitles.srt"
    srt.write_text("\n".join(entries), encoding="utf-8")
    return srt


def render(segments, audio, duration, srt):
    concat = OUT / "segments.txt"
    with concat.open("w", encoding="utf-8") as file:
        for segment in segments:
            file.write(f"file '{segment.resolve().as_posix()}'\n")
    background = OUT / "background.mp4"
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat),
         "-c", "copy", str(background)])
    video = OUT / "curiosidad_short.mp4"
    subtitle_path = srt.resolve().as_posix().replace(":", "\\:")
    vf = f"subtitles='{subtitle_path}':force_style='FontName=DejaVu Sans,FontSize=18,PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,BorderStyle=1,Outline=3,Shadow=1,Alignment=2,MarginV=180'"
    run([
        "ffmpeg", "-y", "-i", str(background), "-i", str(audio),
        "-vf", vf, "-r", str(FPS), "-c:v", "libx264", "-preset", "veryfast",
        "-pix_fmt", "yuv420p", "-t", f"{duration:.2f}", "-c:a", "aac",
        "-b:a", "128k", "-shortest", "-movflags", "+faststart", str(video)
    ])
    return video


def upload(video, title, description):
    token = os.getenv("YOUTUBE_TOKEN_JSON", "").strip()
    if not token:
        raise RuntimeError("Falta el secreto YOUTUBE_TOKEN_JSON.")
    info = json.loads(token)
    credentials = Credentials.from_authorized_user_info(info, scopes=["https://www.googleapis.com/auth/youtube.upload"])
    youtube = build("youtube", "v3", credentials=credentials)
    body = {
        "snippet": {
            "title": title[:100],
            "description": description[:4000] + "\n\nCréditos de recursos visuales: consulta media_credits.txt en los archivos del vídeo.",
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
    voice = make_voice(narration)
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(voice)],
        capture_output=True, text=True, check=True
    )
    duration = float(probe.stdout.strip())
    weights = [max(1, len(scene["narration"].split())) for scene in scenes]
    total_words = sum(weights)
    credits, segments = [], []
    cursor = 0.0
    for i, (scene, weight) in enumerate(zip(scenes, weights), 1):
        segment_duration = duration - cursor if i == len(scenes) else duration * weight / total_words
        media_type, media_path, credit = commons_media(scene["image_query"], i, want_video=True)
        credits.append(credit)
        if media_type == "video":
            print(f"Escena {i}: clip de vídeo descargado.")
        else:
            if media_path is None:
                media_path = fallback_image(i)
                media_type = "image"
                print(f"Escena {i}: fondo animado de reserva.")
            else:
                print(f"Escena {i}: imagen con movimiento (no se encontró clip de vídeo).")
        segments.append(make_segment(media_type, media_path, i, segment_duration))
        cursor += segment_duration
    (OUT / "media_credits.txt").write_text("\n".join(credits), encoding="utf-8")
    subtitles = make_srt(scenes, duration)
    video = render(segments, voice, duration, subtitles)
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
