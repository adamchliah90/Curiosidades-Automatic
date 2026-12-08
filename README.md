# Curiosidades Automatic

Generador experimental de vídeos de curiosidades en español.

## Calendario y vídeos extra

- El workflow programado intenta generar cada día un Short vertical y un vídeo largo horizontal.
- Si se piden ambos formatos y uno falla, el otro se conserva; el artefacto guarda también `generation_report.json` con el resultado y los errores.
- Un workflow separado valida el montaje vertical y horizontal sin consumir Gemini ni necesitar secretos.
- Desde Actions > Generador de curiosidades > Run workflow puedes pedir un Short, un largo o ambos como contenido EXTRA. No cambia ni sustituye el calendario diario.
- Short: 1080x1920, objetivo 45-60 segundos.
- Largo: 1920x1080, mínimo real de 8 minutos; el generador rechaza audios más cortos.
- Gemini redacta con estructura de gancho, desarrollo y cierre; Edge TTS narra; Commons busca recursos; FFmpeg monta y subtitula.
- Cada escena incorpora una cabecera visual de DatoNexo, título de capítulo y barra de progreso. Los fondos de reserva usan un diseño gráfico de marca en lugar de un simple degradado.
- Subtítulos más grandes, en negrita y con fondo semitransparente para mejorar la lectura en móvil.
- Los vídeos largos incluyen una miniatura personalizada 1280×720 y capítulos con marcas de tiempo en la descripción.
- Los guiones piden títulos de escena, búsquedas visuales concretas, variedad de datos y mayor rigor al distinguir hechos de hipótesis.

## Recursos visuales

Se filtran para priorizar archivos CC0 o de dominio público. La procedencia se guarda en media_credits.json dentro del artefacto y no se añade a la descripción del canal. La licencia de cada archivo debe verificarse; este filtro no es una garantía legal automática.

## Secrets necesarios

En Settings > Secrets and variables > Actions crea:
- GEMINI_API_KEY: clave de Gemini API.
- YOUTUBE_TOKEN_JSON: credencial OAuth de YouTube con permiso youtube.upload (cuando configuremos la subida).

No pegues claves ni tokens en el chat ni en el código.

## Publicación y límites

Si no existe YOUTUBE_TOKEN_JSON, los vídeos se guardan como artefactos. Cuando exista ese secreto, el workflow los sube automáticamente con privacidad privada para la primera comprobación. Tras revisar una subida privada correcta, se podrá cambiar YOUTUBE_PRIVACY a public. GitHub Actions, Gemini, Edge TTS y YouTube tienen cuotas y límites; no se garantiza que una ejecución diaria doble quepa siempre en los planes gratuitos. Los horarios programados pueden retrasarse.

El guion y las fuentes sugeridas por el modelo no equivalen a verificación independiente. Revisa los vídeos antes de publicarlos. Commons puede no encontrar clips adecuados y usar imágenes animadas.

## Duplicar

Duplica el repositorio y configura sus propios secretos, temática, idioma y voz. Duplicar proyectos no multiplica las cuotas gratuitas.
