# Curiosidades Automatic

Generador experimental de YouTube Shorts de curiosidades en español.

## Qué hace

1. Gemini redacta un guion breve dividido en escenas.
2. Busca recursos visuales en Wikimedia Commons.
3. **Intenta descargar clips de vídeo reutilizables** relacionados con cada escena.
4. Si no encuentra un clip adecuado, usa una imagen con movimiento suave (zoom/pan) como alternativa.
5. Genera narración en español con Edge TTS.
6. Integra subtítulos temporizados.
7. FFmpeg monta un MP4 vertical 1080x1920.
8. GitHub Actions ejecuta el proceso diariamente y guarda el vídeo como artefacto.

Los clips se limitan por defecto a 65 MB cada uno para evitar descargas enormes. Se pueden ajustar con la variable `MAX_CLIP_MB`.

## Estado

- [x] Guion automático con Gemini.
- [x] Voz automática en español.
- [x] Búsqueda de clips de vídeo en Wikimedia Commons.
- [x] Alternativa de fondos con movimiento si no hay clips adecuados.
- [x] Registro de autoría y licencia disponible.
- [x] Vídeo vertical 1080x1920.
- [x] Subtítulos integrados.
- [x] Prueba de montaje sin consumir la API.
- [x] Ejecución diaria en GitHub Actions.
- [ ] Prueba real con una clave Gemini configurada.
- [ ] Configurar OAuth de YouTube y verificar una subida privada.
- [ ] Activar publicación automática tras revisar el resultado.

**La subida a YouTube sigue desactivada** hasta completar la prueba real.

## Configuración necesaria

En GitHub abre **Settings → Secrets and variables → Actions → New repository secret** y crea:

- `GEMINI_API_KEY`: clave de Gemini API.

Para activar YouTube más adelante necesitaremos:

- `YOUTUBE_TOKEN_JSON`: credenciales OAuth de tu propia cuenta con el permiso `youtube.upload`.

No pegues claves, contraseñas ni tokens en el código, commits, issues o chats.

## Ejecutar una prueba

1. Abre la pestaña **Actions**.
2. Selecciona **Generar Short de curiosidades**.
3. Pulsa **Run workflow**.
4. Comprueba que pasan los pasos de sintaxis y montaje.
5. Configura `GEMINI_API_KEY` para generar un vídeo real.
6. Descarga el artefacto `curiosidades-short` para revisar el MP4 y los créditos.

También se ejecuta diariamente a las 16:30 UTC. GitHub puede retrasar los horarios programados y aplica límites de uso.

## Coste y límites

El código no requiere una licencia de pago. GitHub Actions, Gemini API, Edge TTS y YouTube API tienen cuotas, condiciones y límites que pueden cambiar. No se garantiza uso ilimitado ni que todos los servicios permitan el alta sin tarjeta. No se activa facturación desde este repositorio.

## Limitaciones conocidas

- Wikimedia Commons no garantiza encontrar un clip de vídeo para cada tema; en esos casos se usa una imagen animada.
- La búsqueda automática no garantiza que cada clip represente perfectamente la escena.
- Los créditos se guardan en `output/media_credits.txt`; deben revisarse antes de publicar.
- El guion se genera con IA y debe revisarse por exactitud.
- El sistema genera un Short por ejecución, no varios vídeos al día.
- La publicación automática aún no está activada.
