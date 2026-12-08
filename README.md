# Curiosidades Automatic

Generador experimental de vídeos de curiosidades en español.

## Flujo actual
- Gemini genera un guion original en español.
- Wikimedia Commons busca imágenes y guarda atribuciones/licencias en `output/media_credits.txt`.
- Edge-TTS crea la narración.
- FFmpeg monta un MP4 horizontal 16:9.
- GitHub Actions guarda el vídeo como artefacto.
- La subida a YouTube está preparada, pero desactivada hasta configurar OAuth.

## Requisitos gratuitos (con límites)
El código es gratuito. GitHub Actions en repositorios públicos, Gemini API y Edge-TTS están sujetos a sus políticas, cuotas y disponibilidad. No hay garantía de uso ilimitado ni de que el alta de todos los servicios sea posible sin tarjeta. No se activa facturación.

## Configuración
En GitHub: **Settings → Secrets and variables → Actions → New repository secret**.

Añade:
- `GEMINI_API_KEY`: clave de Google AI Studio.
- `YOUTUBE_TOKEN_JSON`: JSON de credenciales OAuth de usuario autorizado con el ámbito `https://www.googleapis.com/auth/youtube.upload`.

No pegues claves ni tokens en el código, commits, issues o chats.

Para habilitar la subida, cambia `UPLOAD_TO_YOUTUBE` a `true` en el workflow. La privacidad inicial está configurada como `private` mediante `YOUTUBE_PRIVACY`; mantenla así durante las pruebas.

## Ejecución
- **Actions → Generar vídeo → Run workflow** para ejecutar manualmente.
- Hay una ejecución programada diaria a las 16:00 UTC.
- Los vídeos generados se guardan como artefactos durante 7 días.

## Limitaciones importantes
Esta es una primera base, no un sistema terminado ni probado de extremo a extremo. Actualmente genera un vídeo horizontal con imágenes fijas y narración; todavía no crea Shorts verticales, subtítulos dinámicos ni una cola inteligente de temas. La publicación pública mediante YouTube Data API puede requerir verificación del proyecto OAuth. Comprueba los datos y las licencias antes de publicar.
