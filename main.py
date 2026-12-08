import argparse, asyncio, html, json, os, re, shutil, subprocess, time
from pathlib import Path
import edge_tts, requests
from PIL import Image, ImageDraw, ImageFont, ImageEnhance
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

ROOT=Path(__file__).parent
BASE_OUT=ROOT/"output"
OUT=BASE_OUT
API_KEY=os.getenv("GEMINI_API_KEY","").strip()
VOICE=os.getenv("TTS_VOICE","es-ES-AlvaroNeural")
MODEL=os.getenv("GEMINI_MODEL","gemini-2.5-flash")
W,H,FPS=1080,1920,30
MAX_CLIP_MB=int(os.getenv("MAX_CLIP_MB","65"))
HEADERS={"User-Agent":"CuriosidadesAutomatic/2.0 educational project"}

def gemini_request(url, payload, attempts=6):
    """Reintenta errores temporales de Gemini con espera progresiva."""
    transient_statuses = {429, 500, 502, 503, 504}
    for attempt in range(attempts):
        try:
            response = requests.post(url, json=payload, timeout=120)
            if response.status_code in transient_statuses:
                if attempt == attempts - 1:
                    raise RuntimeError(
                        f"Gemini sigue devolviendo HTTP {response.status_code} "
                        f"tras {attempts} intentos: {response.text[:1000]}"
                    )
                wait = min(60, 5 * (2 ** attempt))
                print(
                    f"Gemini HTTP {response.status_code}; "
                    f"reintento {attempt + 1}/{attempts} en {wait}s."
                )
                time.sleep(wait)
                continue
            if not response.ok:
                raise RuntimeError(
                    f"Gemini API HTTP {response.status_code}: {response.text[:1000]}"
                )
            return response
        except (requests.Timeout, requests.ConnectionError) as exc:
            if attempt == attempts - 1:
                raise RuntimeError(
                    f"Gemini no respondió tras {attempts} intentos: {exc}"
                ) from exc
            wait = min(60, 5 * (2 ** attempt))
            print(f"Conexión con Gemini fallida; reintento en {wait}s.")
            time.sleep(wait)


def run(cmd):
    subprocess.run(cmd,check=True,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)

def reset_output(kind):
    global OUT,W,H
    W,H=(1080,1920) if kind=="short" else (1920,1080)
    OUT=BASE_OUT/kind
    if OUT.exists(): shutil.rmtree(OUT)
    OUT.mkdir(parents=True,exist_ok=True)

def gemini_pair_topic():
    """Elige un tema común para una pareja Short + largo."""
    if not API_KEY: raise RuntimeError("Falta GEMINI_API_KEY en GitHub Secrets.")
    prompt = """Elige UN tema concreto, interesante y comprobable para un canal español de curiosidades.
Devuelve SOLO JSON válido con este formato: {"topic":"tema concreto en una frase"}.
Debe permitir hacer tanto un Short como un vídeo de 6-8 minutos, con información suficiente.
Evita salud, política partidista, sucesos violentos y teorías conspirativas."""
    url="https://generativelanguage.googleapis.com/v1beta/models/"+MODEL+":generateContent?key="+API_KEY
    r=gemini_request(url,{"contents":[{"parts":[{"text":prompt}]}],"generationConfig":{"temperature":0.7,"responseMimeType":"application/json","maxOutputTokens":300}})
    raw=r.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
    data=json.loads(raw)
    topic=data.get("topic","").strip()
    if not topic: raise ValueError("Gemini no devolvió un tema para la pareja de vídeos.")
    print("Tema común de la pareja:", topic)
    return topic

def gemini_script(kind, topic=None):
    if not API_KEY: raise RuntimeError("Falta GEMINI_API_KEY en GitHub Secrets.")
    if kind=="short":
        target="Guion original de 45-60 segundos, entre 95 y 125 palabras en total, exactamente 6 escenas breves. Respeta estrictamente el límite: ninguna escena debe alargarse."
        count=6
    else:
        target="Guion original para un vídeo de AL MENOS 8 minutos, unas 1800-2000 palabras, exactamente 10 escenas desarrolladas con transiciones y sin relleno. No resumas ni acortes: desarrolla cada apartado con explicaciones, contexto y ejemplos concretos."
        count=10
    topic_rule = f"El tema OBLIGATORIO es: {topic}. Desarrolla este mismo tema sin desviarte." if topic else "Elige un tema concreto, interesante y comprobable."
    prompt=f"""Eres el guionista principal de DatoNexo, un canal de curiosidades de alta calidad en español de España.
{topic_rule}
{target}
ESTRUCTURA EDITORIAL OBLIGATORIA:
- Abre con una pregunta, dato sorprendente o contradicción que despierte curiosidad en los primeros 2-3 segundos. Nada de "¿Sabías que...?" genérico.
- Cada escena debe aportar un dato o avance NUEVO; no repitas la misma idea con otras palabras.
- Explica por qué ocurre, cómo se descubrió o qué consecuencias tiene. Usa comparaciones sencillas cuando ayuden a entender.
- Mantén pequeños avances y preguntas abiertas entre escenas para que apetezca seguir viendo.
- Cierra resolviendo la curiosidad inicial y deja una última idea memorable. CTA breve y natural solo si encaja.
- Alterna frases cortas y medias, lenguaje claro, ritmo oral natural y español de España. Evita introducciones largas, relleno, listas leídas y frases artificiales.
PRECISIÓN:
- No inventes cifras, fechas, nombres, citas, experimentos ni fuentes.
- Distingue claramente hechos demostrados, hipótesis y asuntos debatidos. No presentes teorías como hechos.
- Prioriza explicaciones respaldadas por instituciones científicas, universidades, museos, organismos oficiales o publicaciones reconocidas.
- Si no estás seguro de un dato concreto, omítelo o exprésalo con cautela.
VISUAL:
- Cada escena necesita un título visual corto de 2-5 palabras y una búsqueda en inglés de un objeto, lugar, experimento o fenómeno concreto que pueda encontrarse como foto o vídeo. Evita búsquedas abstractas o repetidas.
- Las escenas deben tener variedad visual y estar directamente relacionadas con lo narrado.
Devuelve SOLO JSON válido con este formato: {{"title":"título atractivo y preciso","description":"descripción breve que explique el valor del vídeo","scenes":[{{"scene_title":"título breve de escena","narration":"texto narrado","image_query":"specific visual search terms in English"}}],"sources":["URL de fuente fiable"]}}
Incluye exactamente {count} escenas. Sin emojis ni listas dentro de la narración."""
    url=f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent?key={API_KEY}"
    r=gemini_request(url,{"contents":[{"parts":[{"text":prompt}]}],"generationConfig":{"temperature":0.55,"responseMimeType":"application/json","maxOutputTokens":12288}})
    raw=r.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
    fence=chr(96)*3
    raw=raw.removeprefix(fence+"json").removeprefix(fence).removesuffix(fence).strip()
    data=json.loads(raw)
    scenes=data.get("scenes",[])
    if not data.get("title") or len(scenes)!=count: raise ValueError(f"Guion incompleto: se esperaban {count} escenas.")
    if any(not s.get("narration") or not s.get("image_query") for s in scenes): raise ValueError("Escena sin narración o búsqueda visual.")
    words=sum(len(s["narration"].split()) for s in scenes)
    if kind=="long" and words<1700: raise ValueError(f"Guion largo demasiado corto: {words} palabras; se necesitan al menos 1700 para alcanzar la duración objetivo.")
    if kind=="short" and words>180:
        print(f"El guion del Short tiene {words} palabras; solicitando una versión más breve.")
        compact_prompt = (
            "Reescribe y comprime este guion en español de España para un YouTube Short de 45-60 segundos. "
            "Devuelve SOLO JSON válido con las mismas claves title, description y scenes. "
            "Conserva exactamente 6 escenas y sus image_query; cada escena debe tener narration. "
            "El total de narration debe quedar entre 95 y 145 palabras. "
            "Conserva el dato central, el gancho y el cierre; elimina repeticiones y detalles secundarios. "
            "No inventes información. Guion original: " + json.dumps(data, ensure_ascii=False)
        )
        compact_response=gemini_request(
            url,
            {"contents":[{"parts":[{"text":compact_prompt}]}],
             "generationConfig":{"temperature":0.25,"responseMimeType":"application/json","maxOutputTokens":3500}}
        )
        compact_raw=compact_response.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
        compact_raw=compact_raw.removeprefix(fence+"json").removeprefix(fence).removesuffix(fence).strip()
        compact_data=json.loads(compact_raw)
        compact_scenes=compact_data.get("scenes",[])
        compact_words=sum(len(s.get("narration","").split()) for s in compact_scenes)
        if len(compact_scenes)!=6 or not 65<=compact_words<=180 or any(not s.get("narration") or not s.get("image_query") for s in compact_scenes):
            raise ValueError(f"Gemini no pudo ajustar el Short a la duración: {compact_words} palabras.")
        data=compact_data
        scenes=compact_scenes
        words=compact_words
    if kind=="short" and not 65<=words<=180: raise ValueError(f"Longitud de Short incorrecta: {words} palabras.")
    return data

def no_attribution_license(meta):
    name=html.unescape(meta.get("LicenseShortName",{}).get("value","")).lower()
    terms=html.unescape(meta.get("UsageTerms",{}).get("value","")).lower()
    return "cc0" in name+" "+terms or "public domain" in name+" "+terms or "dominio público" in name+" "+terms

def commons_media(query,index):
    params={"action":"query","format":"json","generator":"search","gsrsearch":query,"gsrnamespace":6,"gsrlimit":20,"prop":"imageinfo","iiprop":"url|extmetadata|size","iiurlwidth":1600}
    r=requests.get("https://commons.wikimedia.org/w/api.php",params=params,headers=HEADERS,timeout=45); r.raise_for_status()
    pages=list(r.json().get("query",{}).get("pages",{}).values())
    pages.sort(key=lambda p:0 if Path(p.get("title","")).suffix.lower() in {".webm",".ogv",".mp4",".mov"} else 1)
    for page in pages:
        info=page.get("imageinfo",[{}])[0]; meta=info.get("extmetadata",{})
        if not no_attribution_license(meta): continue
        title=page.get("title",""); ext=Path(title).suffix.lower(); is_video=ext in {".webm",".ogv",".mp4",".mov"}
        license_name=html.unescape(meta.get("LicenseShortName",{}).get("value","CC0/Public domain"))
        artist=re.sub("<[^>]+>","",html.unescape(meta.get("Artist",{}).get("value","")))
        record={"title":title,"creator":artist,"license":license_name,"source_url":info.get("descriptionurl","")}
        if is_video:
            size=int(info.get("size",0) or 0)
            if size>MAX_CLIP_MB*1024*1024: continue
            path=OUT/f"clip_{index:02d}{ext}"
            try:
                d=requests.get(info.get("url",""),headers=HEADERS,timeout=(20,120),stream=True)
                if not d.ok: continue
                total=0
                with path.open("wb") as f:
                    for chunk in d.iter_content(512*1024):
                        if not chunk: continue
                        total+=len(chunk)
                        if total>MAX_CLIP_MB*1024*1024: break
                        f.write(chunk)
                if total<=MAX_CLIP_MB*1024*1024 and path.exists() and path.stat().st_size>100000: return "video",path,record
                path.unlink(missing_ok=True)
            except requests.RequestException:
                path.unlink(missing_ok=True)
        elif info.get("thumburl"):
            try:
                im=requests.get(info["thumburl"],headers=HEADERS,timeout=45)
                if im.ok and len(im.content)>1000:
                    path=OUT/f"image_{index:02d}.jpg"; path.write_bytes(im.content); return "image",path,record
            except requests.RequestException: pass
    return None,None,{"query":query,"note":"No se encontró recurso CC0/dominio público."}

def fallback_image(index):
    # Fondo abstracto de marca para cuando no aparece una imagen temática.
    im=Image.new("RGB",(W,H)); d=ImageDraw.Draw(im)
    top=(5,12,34); bottom=(20,38,86)
    for y in range(H):
        t=y/H
        d.line((0,y,W,y),fill=tuple(int(top[c]*(1-t)+bottom[c]*t) for c in range(3)))
    step=max(54,W//18)
    for x in range(0,W,step):
        d.line((x,0,x,H),fill=(22,42,82),width=1)
    for y in range(0,H,step):
        d.line((0,y,W,y),fill=(22,42,82),width=1)
    cx,cy=W//2,H//2
    for radius in (min(W,H)//5,min(W,H)//3,min(W,H)//2):
        d.ellipse((cx-radius,cy-radius,cx+radius,cy+radius),outline=(35,91,157),width=max(2,W//500))
    for j in range(18):
        x=(j*173+index*97)%W; y=(j*251+index*131)%H
        r=3+(j%4)*2
        d.ellipse((x-r,y-r,x+r,y+r),fill=(52,127,201))
    p=OUT/f"fallback_{index:02d}.jpg"; im.save(p,quality=92); return p

def make_scene_overlay(index,scene,total):
    overlay=Image.new("RGBA",(W,H),(0,0,0,0)); d=ImageDraw.Draw(overlay)
    short=H>W; margin=48 if short else 72
    panel_w=W-2*margin; panel_h=230 if short else 176
    top=62 if short else 54
    d.rounded_rectangle((margin,top,margin+panel_w,top+panel_h),radius=28,
                        fill=(5,12,29,205),outline=(50,151,235,230),width=3)
    font_dir="/usr/share/fonts/truetype/dejavu"
    try:
        brand=ImageFont.truetype(f"{font_dir}/DejaVuSans-Bold.ttf",24 if short else 22)
        heading=ImageFont.truetype(f"{font_dir}/DejaVuSans-Bold.ttf",42 if short else 38)
        small=ImageFont.truetype(f"{font_dir}/DejaVuSans.ttf",19 if short else 17)
    except OSError:
        brand=heading=small=ImageFont.load_default()
    d.text((margin+26,top+18),"DATO NEXO  •  CURIOSIDADES",font=brand,fill=(93,195,255,255))
    title=(scene.get("scene_title") or f"Descubre el dato {index}").strip()
    max_chars=30 if short else 44
    if len(title)>max_chars: title=title[:max_chars-1].rsplit(" ",1)[0]+"…"
    d.text((margin+26,top+(82 if short else 76)),title,font=heading,fill=(255,255,255,255),stroke_width=1,stroke_fill=(0,0,0,100))
    d.text((margin+26,top+panel_h-37),f"CAPÍTULO {index:02d} / {total:02d}",font=small,fill=(190,211,235,255))
    bar_y=H-(82 if short else 48)
    d.rounded_rectangle((margin,bar_y,W-margin,bar_y+7),radius=4,fill=(255,255,255,65))
    d.rounded_rectangle((margin,bar_y,margin+int(panel_w*index/max(1,total)),bar_y+7),radius=4,fill=(70,178,255,255))
    p=OUT/f"overlay_{index:02d}.png"; overlay.save(p); return p

def make_segment(kind,path,index,duration,scene=None,total=1):
    out=OUT/f"segment_{index:02d}.mp4"
    overlay=make_scene_overlay(index,scene or {},total)
    crop=f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1,fps={FPS}"
    if kind=="video":
        cmd=["ffmpeg","-y","-stream_loop","-1","-i",str(path),"-loop","1","-i",str(overlay),
             "-t",f"{duration:.3f}","-filter_complex",f"[0:v]{crop}[base];[1:v]format=rgba[ov];[base][ov]overlay=0:0:shortest=1,format=yuv420p[v]",
             "-map","[v]","-an","-c:v","libx264","-preset","veryfast","-pix_fmt","yuv420p","-r",str(FPS),str(out)]
    else:
        zoom=f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},zoompan=z='min(zoom+0.0008,1.12)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s={W}x{H}:fps={FPS}"
        cmd=["ffmpeg","-y","-loop","1","-framerate",str(FPS),"-i",str(path),"-loop","1","-i",str(overlay),
             "-t",f"{duration:.3f}","-filter_complex",f"[0:v]{zoom}[base];[1:v]format=rgba[ov];[base][ov]overlay=0:0:shortest=1,format=yuv420p[v]",
             "-map","[v]","-an","-c:v","libx264","-preset","veryfast","-pix_fmt","yuv420p","-r",str(FPS),str(out)]
    run(cmd); return out

async def _make_voice_with_boundaries(text, path):
    communicate=edge_tts.Communicate(text,VOICE,rate="+2%")
    boundaries=[]
    with path.open("wb") as audio_file:
        async for chunk in communicate.stream():
            if chunk["type"]=="audio":
                audio_file.write(chunk["data"])
            elif chunk["type"]=="WordBoundary":
                boundaries.append({"text":chunk.get("text",""),"start":chunk.get("offset",0)/10_000_000,"duration":chunk.get("duration",0)/10_000_000})
    return boundaries

def make_voice(text):
    p=OUT/"voice.mp3"
    boundaries=asyncio.run(_make_voice_with_boundaries(text,p))
    if not boundaries:
        print("Aviso: el TTS no devolvió marcas de palabras; se usará sincronización aproximada.")
    return p,boundaries

def duration_of(path):
    r=subprocess.run(["ffprobe","-v","error","-show_entries","format=duration","-of","default=noprint_wrappers=1:nokey=1",str(path)],capture_output=True,text=True,check=True)
    return float(r.stdout.strip())

def make_srt(scenes,duration,word_boundaries=None):
    entries=[]
    def stamp(v):
        ms=max(0,int(v*1000)); h,ms=divmod(ms,3600000); m,ms=divmod(ms,60000); s,ms=divmod(ms,1000); return f"{h:02}:{m:02}:{s:02},{ms:03}"

    # Use the actual word timestamps emitted by Edge TTS.
    if word_boundaries:
        group=[]
        def flush_group():
            if not group: return
            start=max(0,group[0]["start"])
            last=group[-1]
            end=min(duration,max(start+0.25,last["start"]+max(0.12,last["duration"])))
            caption=" ".join(item["text"].strip() for item in group if item["text"].strip())
            if caption and end>start:
                entries.append(f"{len(entries)+1}\n{stamp(start)} --> {stamp(end)}\n{caption}\n")
            group.clear()
        for item in word_boundaries:
            word=item["text"].strip()
            if not word: continue
            group.append(item)
            if len(group)>=6 or re.search(r"[.!?;:]$",word):
                flush_group()
        flush_group()

    # Fallback for environments without word-level TTS timings.
    if not entries:
        weights=[max(1,len(s["narration"].split())) for s in scenes]
        total=sum(weights); cursor=0
        for i,(scene,w) in enumerate(zip(scenes,weights),1):
            end=duration if i==len(scenes) else cursor+duration*w/total
            words=scene["narration"].split()
            chunks=[" ".join(words[j:j+7]) for j in range(0,len(words),7)]
            span=max(.7,(end-cursor)/max(1,len(chunks)))
            for chunk in chunks:
                stop=min(end,cursor+span)
                entries.append(f"{len(entries)+1}\n{stamp(cursor)} --> {stamp(stop)}\n{chunk}\n")
                cursor=stop
            cursor=end
    p=OUT/"subtitles.srt"; p.write_text("\n".join(entries),encoding="utf-8"); return p

def render(segments,audio,duration,srt,filename):
    concat=OUT/"segments.txt"
    with concat.open("w",encoding="utf-8") as f:
        for seg in segments: f.write(f"file '{seg.resolve().as_posix()}'\n")
    bg=OUT/"background.mp4"; run(["ffmpeg","-y","-f","concat","-safe","0","-i",str(concat),"-c","copy",str(bg)])
    sub=srt.resolve().as_posix().replace(":","\\:")
    fs=29 if H>W else 34; margin=285 if H>W else 105
    vf=f"subtitles='{sub}':force_style='FontName=DejaVu Sans,FontSize={fs},Bold=1,PrimaryColour=&H00FFFFFF,OutlineColour=&H00101828,BackColour=&H99061020,BorderStyle=3,Outline=2,Shadow=0,Alignment=2,MarginL=70,MarginR=70,MarginV={margin},Spacing=0.5'"
    video=OUT/filename
    run(["ffmpeg","-y","-i",str(bg),"-i",str(audio),"-vf",vf,"-r",str(FPS),"-c:v","libx264","-preset","veryfast","-pix_fmt","yuv420p","-t",f"{duration:.2f}","-c:a","aac","-b:a","160k","-shortest","-movflags","+faststart",str(video)])
    return video

def make_thumbnail(source,title):
    """Crea una miniatura horizontal con el primer plano del propio vídeo."""
    frame=OUT/"thumbnail_frame.jpg"; thumb=OUT/"thumbnail.jpg"
    run(["ffmpeg","-y","-ss","1","-i",str(source),"-frames:v","1","-vf","scale=1280:720:force_original_aspect_ratio=increase,crop=1280:720",str(frame)])
    im=Image.open(frame).convert("RGB")
    im=ImageEnhance.Contrast(im).enhance(1.12)
    im=ImageEnhance.Color(im).enhance(1.08)
    shade=Image.new("RGBA",im.size,(0,0,0,0)); sd=ImageDraw.Draw(shade)
    for x in range(1280):
        alpha=int(205*(1-x/1280)**1.4)
        sd.line((x,0,x,720),fill=(3,9,23,alpha))
    im=Image.alpha_composite(im.convert("RGBA"),shade)
    d=ImageDraw.Draw(im)
    try:
        brand=ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",25)
        headline=ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",66)
        tag=ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",20)
    except OSError:
        brand=headline=tag=ImageFont.load_default()
    d.rounded_rectangle((62,54,340,104),radius=18,fill=(4,17,39,225),outline=(66,176,255,255),width=2)
    d.text((82,66),"DATO NEXO",font=brand,fill=(104,203,255,255))
    d.rounded_rectangle((64,145,280,185),radius=12,fill=(255,203,66,255))
    d.text((82,154),os.getenv("THUMBNAIL_LABEL","CURIOSIDAD"),font=tag,fill=(16,25,42,255))
    # Ajusta el titular a un máximo de tres líneas legibles.
    words=title.split(); lines=[]; current=""
    for word in words:
        candidate=(current+" "+word).strip()
        if d.textbbox((0,0),candidate,font=headline)[2] <= 690:
            current=candidate
        else:
            if current: lines.append(current)
            current=word
        if len(lines)==3: break
    if current and len(lines)<3: lines.append(current)
    if len(lines)==3 and len(words)>sum(len(x.split()) for x in lines):
        lines[-1]=lines[-1].rstrip(" .,:;")+"…"
    y=225
    for line in lines:
        d.text((65,y),line,font=headline,fill=(255,255,255,255),stroke_width=3,stroke_fill=(0,0,0,180))
        y+=82
    d.rectangle((0,704,1280,720),fill=(61,174,255,255))
    im.convert("RGB").save(thumb,quality=93,optimize=True)
    return thumb

def build_description(data,scenes,duration,kind):
    lines=[data.get("description","").strip()]
    if kind=="long":
        weights=[max(1,len(x["narration"].split())) for x in scenes]
        total=sum(weights); elapsed=0
        lines.extend(["","CAPÍTULOS"])
        for i,(scene,weight) in enumerate(zip(scenes,weights)):
            seconds=int(duration*elapsed/total)
            stamp=f"{seconds//60:02d}:{seconds%60:02d}"
            heading=(scene.get("scene_title") or f"Parte {i+1}").strip()
            lines.append(f"{stamp} {heading}")
            elapsed+=weight
    lines.extend(["","#Curiosidades #DatoNexo"])
    return "\n".join(x for x in lines if x is not None).strip()[:3900]

def upload(video,title,description,thumbnail=None):
    token=os.getenv("YOUTUBE_TOKEN_JSON","").strip()
    if not token: raise RuntimeError("Falta YOUTUBE_TOKEN_JSON en GitHub Secrets.")
    creds=Credentials.from_authorized_user_info(json.loads(token),scopes=["https://www.googleapis.com/auth/youtube.upload"])
    yt=build("youtube","v3",credentials=creds)
    body={"snippet":{"title":title[:100],"description":description[:4000],"categoryId":"27","defaultLanguage":"es"},"status":{"privacyStatus":os.getenv("YOUTUBE_PRIVACY","private"),"selfDeclaredMadeForKids":False}}
    result=yt.videos().insert(part="snippet,status",body=body,media_body=MediaFileUpload(str(video),mimetype="video/mp4",resumable=True)).execute()
    video_id=result.get("id")
    print("Subido a YouTube. ID:",video_id)
    if thumbnail and video_id:
        try:
            yt.thumbnails().set(videoId=video_id,media_body=MediaFileUpload(str(thumbnail),mimetype="image/jpeg")).execute()
            print("Miniatura personalizada aplicada.")
        except Exception as exc:
            print("Aviso: el vídeo se subió, pero no se pudo aplicar la miniatura:",exc)

def generate_one(kind, topic=None):
    reset_output(kind); data=gemini_script(kind, topic=topic); scenes=data["scenes"]
    voice,word_boundaries=make_voice(" ".join(s["narration"].strip() for s in scenes)); duration=duration_of(voice)
    if kind=="long" and duration<480:
        raise ValueError(f"El audio del vídeo largo dura solo {duration/60:.1f} minutos; se requieren al menos 8 minutos.")
    weights=[max(1,len(s["narration"].split())) for s in scenes]; total=sum(weights); cursor=0; records=[]; segments=[]
    for i,(scene,w) in enumerate(zip(scenes,weights),1):
        span=duration-cursor if i==len(scenes) else duration*w/total
        media,path,record=commons_media(scene["image_query"],i); records.append(record)
        if path is None: path=fallback_image(i); media="image"
        segments.append(make_segment(media,path,i,span,scene=scene,total=len(scenes))); cursor+=span
    (OUT/"media_credits.json").write_text(json.dumps(records,ensure_ascii=False,indent=2),encoding="utf-8")
    description=build_description(data,scenes,duration,kind)
    thumbnail=None
    if kind=="long":
        try:
            thumbnail=make_thumbnail(segments[0],data["title"])
        except Exception as exc:
            print("Aviso: no se pudo crear la miniatura personalizada:",exc)
    info={"title":data["title"],"description":description,"duration_seconds":round(duration,2),"format":f"{W}x{H}","thumbnail":str(thumbnail) if thumbnail else None,"sources_suggested_by_model":data.get("sources",[])}
    if topic: info["pair_topic"]=topic
    (OUT/"video_info.json").write_text(json.dumps(info,ensure_ascii=False,indent=2),encoding="utf-8")
    srt=make_srt(scenes,duration,word_boundaries); filename="curiosidad_short.mp4" if kind=="short" else "curiosidad_largo.mp4"
    video=render(segments,voice,duration,srt,filename); print(f"Vídeo {kind} listo: {video} ({duration/60:.1f} min)")
    if os.getenv("UPLOAD_TO_YOUTUBE","false").lower()=="true": upload(video,data["title"],description,thumbnail=thumbnail)
    return video

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--mode",choices=["short","long","both"],default=os.getenv("VIDEO_MODE","both"))
    mode=parser.parse_args().mode
    kinds=["short","long"] if mode=="both" else [mode]
    errors=[]
    completed=[]
    # Only a single --mode both run creates a related pair. Separate
    # short-only and long-only runs always choose their own independent topics.
    pair_topic=None
    if mode=="both":
        try:
            pair_topic=gemini_pair_topic()
        except Exception as exc:
            message=f"pair topic: {type(exc).__name__}: {exc}"
            print(f"ERROR al elegir tema común: {message}")
            errors.append(message)
    if mode=="both" and pair_topic is None:
        kinds=[]
    for kind in kinds:
        try:
            video=generate_one(kind, topic=pair_topic)
            completed.append({"kind":kind,"video":str(video),"pair_topic":pair_topic})
        except Exception as exc:
            message=f"{kind}: {type(exc).__name__}: {exc}"
            print(f"ERROR al generar {message}")
            errors.append(message)
    # Preserve successful outputs even if another requested format fails.
    BASE_OUT.mkdir(parents=True,exist_ok=True)
    (BASE_OUT/"generation_report.json").write_text(
        json.dumps({"completed":completed,"errors":errors},ensure_ascii=False,indent=2),
        encoding="utf-8"
    )
    if errors:
        raise SystemExit(1)
    if not completed:
        raise SystemExit("No se generó ningún vídeo.")

if __name__=="__main__": main()
