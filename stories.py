import argparse,json,os,subprocess
from pathlib import Path
import main as core

ROOT=Path(__file__).parent
BASE=ROOT/"output_stories"
API=os.getenv("GEMINI_API_KEY","").strip()
MODEL=os.getenv("GEMINI_MODEL","gemini-2.5-flash")
DRIVE_ID="1AqkU88S8d9Ec3LuTRpTXOOjWRkY_Nm3l"

def ask(prompt,tokens=12000,temp=.7):
    url=f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent?key={API}"
    r=core.gemini_request(url,{"contents":[{"parts":[{"text":prompt}]}],"generationConfig":{"temperature":temp,"responseMimeType":"application/json","maxOutputTokens":tokens}})
    return json.loads(r.json()["candidates"][0]["content"]["parts"][0]["text"])

def choose_idea():
    d=ask("""Elige una idea atractiva para una historia narrada en español de España.
Alterna entre misterio, terror atmosférico no gráfico, historia curiosa, suceso extraño documentado,
supervivencia no gráfica y ficción. Si dices que es real, debe estar documentada y no inventes hechos.
Evita gore, violencia explícita, detalles operativos de delitos y teorías conspirativas.
Devuelve SOLO JSON: {"idea":"...", "genre":"...", "truth_basis":"real|fiction"}.""",500,.9)
    if not d.get("idea"): raise ValueError("No se recibió una idea.")
    print("Historia:",d["idea"])
    return d

def make_script(kind,idea):
    long=kind=="long"; n=10 if long else 6
    target=("Al menos 8 minutos, 1800-2000 palabras, 10 escenas desarrolladas." if long else "45-60 segundos, 95-145 palabras, 6 escenas. Cuenta la historia completa en formato breve, con principio, desarrollo y desenlace. NO añadas llamada a ver otro vídeo.")
    prompt=f"""Escribe una historia cautivadora en español de España para YouTube.
IDEA: {idea['idea']} | GÉNERO: {idea.get('genre','variado')} | BASE: {idea.get('truth_basis','real')}
{target}
Gancho inmediato, tensión progresiva, ritmo oral natural, transiciones claras y final satisfactorio.
Si es real, no inventes nombres, fechas, citas ni detalles; separa hechos e incertidumbres e incluye URLs fiables.
Si no hay base suficiente, conviértela en ficción y no la presentes como real. Terror atmosférico sin gore.
Devuelve SOLO JSON: {{"title":"...", "description":"...", "scenes":[{{"scene_title":"...", "narration":"..."}}], "sources":["URL"]}}
Exactamente {n} escenas, sin emojis ni relleno."""
    d=ask(prompt,12288 if long else 3500,.65)
    scenes=d.get("scenes",[]); words=sum(len(s.get("narration","").split()) for s in scenes)
    if not d.get("title") or len(scenes)!=n or any(not s.get("narration") for s in scenes): raise ValueError("Guion incompleto.")
    if long and words<1700: raise ValueError(f"Guion largo corto: {words} palabras.")
    if not long and not 65<=words<=180: raise ValueError(f"Short fuera de duración: {words} palabras.")
    return d

def make_related_short(long_data):
    long_text="\\n".join(s["narration"] for s in long_data["scenes"])
    prompt=f"""Crea el GUION CORTO PROMOCIONAL de la MISMA historia larga de abajo.
No inventes otra historia ni cambies protagonista, escenario, hechos, misterio o sucesos.
Debe sentirse como una versión resumida/condensada del mismo guion: gancho, desarrollo con los
momentos clave y cierre en un punto intrigante que anime a ver la historia completa.
Termina EXACTAMENTE con una frase natural equivalente a: "La historia completa está en mi perfil".
La llamada a la acción solo va al final. No la pongas en título ni descripción.
Duración 45-60 segundos, entre 95 y 145 palabras EN TOTAL incluyendo la llamada a la acción.
Exactamente 6 escenas, español de España, narración natural, sin emojis.
Si la historia larga se basa en hechos reales, conserva sus matices y no añadas datos.
TÍTULO LARGO: {long_data["title"]}
GUION LARGO:
{long_text}
Devuelve SOLO JSON válido: {{"title":"...", "description":"...", "scenes":[{{"scene_title":"...", "narration":"..."}}], "sources":["URL"]}}"""
    d=ask(prompt,3500,.55)
    scenes=d.get("scenes",[]); words=sum(len(s.get("narration","").split()) for s in scenes)
    if not d.get("title") or len(scenes)!=6 or not 65<=words<=180:
        raise ValueError(f"Short relacionado inválido: {words} palabras, {len(scenes)} escenas.")
    final=" ".join(s["narration"].strip() for s in scenes).lower()
    if not any(x in final for x in ["historia completa", "completa está en mi perfil", "completa en mi perfil"]):
        raise ValueError("El Short relacionado no incluye la llamada a ver la historia completa en el perfil.")
    d["description"]=f"Versión corta de: {long_data['title']}\\n\\n"+d.get("description","")
    d["sources"]=long_data.get("sources",[])
    return d

def get_gameplay():
    import gdown
    BASE.mkdir(parents=True,exist_ok=True); p=BASE/"minecraft_parkour.mp4"
    if p.exists() and p.stat().st_size>10_000_000: return p
    print("Descargando gameplay desde Drive...")
    result=gdown.download(id=DRIVE_ID,output=str(p),quiet=False,fuzzy=True)
    if not result or not p.exists() or p.stat().st_size<10_000_000:
        p.unlink(missing_ok=True)
        raise RuntimeError("Drive no entregó el MP4. Revisa acceso general: cualquier persona con enlace.")
    print(f"Gameplay listo: {p.stat().st_size/1024/1024:.1f} MB")
    return p

def render(kind,data,gameplay):
    core.reset_output(kind)
    audio,bounds=core.make_voice(" ".join(s["narration"].strip() for s in data["scenes"]))
    duration=core.duration_of(audio)
    if kind=="long" and duration<480: raise ValueError(f"Audio de {duration/60:.1f} min; mínimo 8.")
    srt=core.make_srt(data["scenes"],duration,bounds)
    w,h=(1080,1920) if kind=="short" else (1920,1080)
    sub=srt.resolve().as_posix().replace(":","\\:")
    fs,margin=(29,285) if kind=="short" else (34,90)
    vf=f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},setsar=1,subtitles='{sub}':force_style='FontName=DejaVu Sans,FontSize={fs},Bold=1,PrimaryColour=&H00FFFFFF,OutlineColour=&H00101828,BackColour=&H99061020,BorderStyle=3,Outline=2,Alignment=2,MarginL=70,MarginR=70,MarginV={margin}'"
    out=core.OUT/("historia_short.mp4" if kind=="short" else "historia_larga.mp4")
    subprocess.run(["ffmpeg","-y","-stream_loop","-1","-i",str(gameplay),"-i",str(audio),"-vf",vf,"-map","0:v:0","-map","1:a:0","-t",f"{duration:.2f}","-r","30","-c:v","libx264","-preset","veryfast","-pix_fmt","yuv420p","-c:a","aac","-b:a","160k","-shortest","-movflags","+faststart",str(out)],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
    desc=(data.get("description","")+"\n\n#Historias #Misterios #DatoNexo").strip()
    (core.OUT/"video_info.json").write_text(json.dumps({"title":data["title"],"description":desc,"duration_seconds":duration,"sources":data.get("sources",[])},ensure_ascii=False,indent=2),encoding="utf-8")
    thumb=None
    if kind=="long":
        try: thumb=core.make_thumbnail(out,data["title"])
        except Exception as e: print("Miniatura no disponible:",e)
    print(f"Historia {kind} lista: {duration/60:.1f} min")
    if os.getenv("UPLOAD_TO_YOUTUBE","false").lower()=="true": core.upload(out,data["title"],desc,thumbnail=thumb)
    return str(out)

def main():
    p=argparse.ArgumentParser(); p.add_argument("--mode",choices=["short","long","both"],default="both"); a=p.parse_args()
    if not API: raise SystemExit("Falta GEMINI_API_KEY.")
    idea=choose_idea(); gameplay=get_gameplay(); completed=[]; errors=[]
    if a.mode=="both":
        # El vídeo largo es la historia principal; el Short se resume directamente de ese mismo guion.
        try:
            long_data=make_script("long",idea)
            completed.append(render("long",long_data,gameplay))
            short_data=make_related_short(long_data)
            completed.append(render("short",short_data,gameplay))
        except Exception as e:
            errors.append(f"both: {type(e).__name__}: {e}"); print("ERROR:",errors[-1])
    else:
        # Si se solicita solo un Short, cuenta una historia completa y autónoma, sin CTA a otro vídeo.
        try: completed.append(render(a.mode,make_script(a.mode,idea),gameplay))
        except Exception as e: errors.append(f"{a.mode}: {type(e).__name__}: {e}"); print("ERROR:",errors[-1])
    (BASE/"generation_report.json").write_text(json.dumps({"idea":idea,"completed":completed,"errors":errors},ensure_ascii=False,indent=2),encoding="utf-8")
    if errors: raise SystemExit(1)
    if not completed: raise SystemExit("No se generó ningún vídeo.")
if __name__=="__main__": main()
