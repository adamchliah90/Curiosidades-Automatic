# Curiosidades Automatic

Generador experimental de YouTube Shorts de curiosidades en español.

## Qué hace ahora el proyecto

1. Gemini redacta un guion breve dividido en escenas.
2. Busca imágenes en Wikimedia Commons y registra los créditos/licencias disponibles.
3. Genera la narración en español con Edge TTS.
4. Crea imágenes verticales 1080x1920.
5. Genera subtítulos temporizados y los integra en el vídeo.
6. FFmpeg renderiza un MP4 vertical.
7. GitHub Actions ejecuta el proceso diariamente y conserva el MP4 como artefacto descargable.

Si no encuentra una imagen adecuada, usa un fondo gráfico de reserva para que una búsqueda fallida no detenga todo el vídeo.

## Estado actual

- [x] Generación de guion con Gemini.
- [x] Voz automática.
- [x] Búsqueda de imágenes con atribuciones.
- [x] Formato vertical 1080x1920.
- [x] Subtítulos integrados.
- [x] Prueba automática del montaje sin consumir la API.
- [x] Ejecución diaria en GitHub Actions.
- [ ] Prueba real con una clave Gemini configurada.
- [ ] Configurar OAuth de YouTube y verificar una subida privada.
- [ ] Activar publicación automática después de comprobar el resultado.

**La subida a YouTube permanece desactivada deliberadamente** hasta completar la prueba real. No publiques automáticamente contenido que todavía no se ha comprobado.

## Configuración necesaria

En GitHub abre **Settings → Secrets and variables → Actions → New repository secret** y crea:

- `GEMINI_API_KEY`: clave de Gemini API.

Para YouTube, más adelante añadiremos:

- `YOUTUBE_TOKEN_JSON`: credenciales OAuth de tu propia cuenta con el permiso `youtube.upload`.

No pegues claves, contraseñas ni tokens en el código, commits, issues o chats.

## Ejecutar una prueba

1. Abre la pestaña **Actions** del repositorio.
2. Selecciona **Generar Short de curiosidades**.
3. Pulsa **Run workflow**.
4. Abre la ejecución y comprueba que pasan los pasos de sintaxis y montaje.
5. Cuando esté configurada la clave Gemini, el proceso generará el vídeo real.
6. Descarga el artefacto `curiosidades-short` para revisar el MP4 y los créditos.

También se ejecuta diariamente a las 16:30 UTC. GitHub puede retrasar los horarios programados y aplica límites de uso.

## Coste y límites

El código no requiere una licencia de pago. GitHub Actions, Gemini API, Edge TTS y YouTube API tienen cuotas, condiciones y límites que pueden cambiar. No se garantiza uso ilimitado ni que todos los servicios permitan el alta sin tarjeta. No se activa facturación desde este repositorio.

## Limitaciones conocidas

- El guion se genera con IA; hay que comprobar que los hechos sean correctos.
- La búsqueda automática no garantiza que cada imagen represente perfectamente la escena.
- Los créditos se guardan en `output/media_credits.txt`; deben revisarse antes de publicar.
- El sistema genera un Short por ejecución, no varios vídeos al día.
- La subida automática aún no está activada.
