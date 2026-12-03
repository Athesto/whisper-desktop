# Whisper para escritorio

Abre un video con pywebview y exporta sus subtítulos como un archivo `.srt` en UTF-8. La aplicación usa faster-whisper en CPU. El primer uso de cada modelo requiere internet para descargarlo. La transcripción se realiza en el equipo. En un Mac con Apple Silicon compatible puedes activar la opción experimental **Usar GPU del Mac (Metal)**. La app usa CPU por defecto.

## Ejecutar en Windows y macOS

Desde la carpeta `whisper-desktop`, con `uv` instalado:

```sh
uv run --python 3.13 app.py
```

En Windows la ventana usa Microsoft Edge WebView2 (si no está instalado, instala el runtime de WebView2). En macOS usa WebKit nativo del sistema. faster-whisper incluye la decodificación de audio mediante PyAV.

1. Pulsa **Elegir archivos** y selecciona un video o audio.
2. Elige el modelo y el idioma del audio, o deja la detección automática.
3. (Opcional) Marca **Identificar quién habla** para etiquetar cada línea del SRT con nombres genéricos (`Pedro, Pablo, Andrea, Laura…`, elegidos según el tono de voz estimado) o **Nombres personalizados** (donde escribes cada persona y, de forma opcional, el minuto en que habla como `01:20`; el número de interlocutores se toma de esa lista). También puedes renombrar los interlocutores detectados antes de exportar.
4. Pulsa **Transcribir** y espera a que termine.
5. Pulsa **Exportar SRT** y elige dónde guardar los subtítulos.

Para transcribir en lote, selecciona varios archivos, elige **SRT**, **JSON** o **SRT y JSON**, y pulsa **Transcribir lote…**. Elige la carpeta de destino. Los archivos se guardan conforme termina cada transcripción. La cola muestra los resultados y continúa si un archivo falla.

## Transcribir desde la terminal

Desde la raíz del proyecto:

    sh run.sh transcribe "grabacion.mkv" --language es --format both
    .\run.ps1 transcribe "grabacion.mkv" --language es --format both

Para identificar quién habla en el SRT y JSON:

    sh run.sh transcribe "entrevista.mp4" --language es --diarize --speaker-at "1:20=Laura" --speaker-at "3:45=Daniel"
    sh run.sh transcribe "reunion.mp4" --diarize --num-speakers 3
    sh run.sh transcribe "podcast.mp3" --diarize --speakers "Laura,Daniel,Carlos"

Por defecto genera un SRT junto al archivo original. Usa `--output-dir` para elegir otra carpeta. El comando escribe un objeto JSON en stdout con el idioma, la cantidad de segmentos y las rutas generadas. Los mensajes de estado y los errores salen por stderr. Si no detecta voz, devuelve una lista de salidas vacía.


## Desarrollo y publicación

Desde PowerShell en Windows, en la raíz del proyecto:

    .\run.ps1 local py
    .\run.ps1 local exe
    .\run.ps1 version
    .\run.ps1 doctor
    .\run.ps1 build
    .\run.ps1 publish

Desde macOS (o Git Bash / BusyBox en Windows):

    ./run.sh local          # abre desde Python
    ./run.sh local app      # abre dist/Whisper-Desktop.app en macOS
    ./run.sh website        # previsualiza pages/ en http://127.0.0.1:8000
    ./run.sh doctor
    ./run.sh build          # genera dist/Whisper-Desktop.app y .dmg en macOS, o .exe en Windows
    ./run.sh publish

- local abre la app desde el código fuente con uv y Python 3.13 (o el paquete compilado con `local app` en macOS / `local exe` en Windows).
- website sirve la carpeta `pages/` en local con `python -m http.server` (puerto opcional, por defecto `8000`).
- doctor comprueba uv, Python 3.13, WebView2/WebKit y las dependencias de ejecución. También prueba la decodificación y el detector de voz sin conexión. No instala dependencias ni descarga modelos.
- build genera `dist/Whisper-Desktop.app` y `dist/Whisper-Desktop-macOS-<arch>.dmg` en macOS, o `dist/Whisper-Desktop.exe` en Windows, con Python y todas las dependencias incluidas. En macOS, como la app no está firmada con cuenta Apple Developer, la primera vez puedes abrirla con clic derecho → **Abrir** (o desde Ajustes del Sistema → Privacidad y seguridad).
- publish requiere un repositorio GitHub configurado como origin. Actualiza project.version en pyproject.toml, sincroniza uv.lock con uv lock y haz commit de los cambios. El comando sube el tag v<versión> del commit actual. GitHub Actions compila para Windows y macOS, prueba ambos paquetes y los adjunta al Release.

## Registro de cambios

Cada tag de versión genera automáticamente las notas del Release a partir de los commits y adjunta el historial completo como `CHANGELOG.md` (no se rastrea en Git). Para previsualizar o generar `CHANGELOG.md` localmente, incluidos los cambios sin publicar:

    .\run.ps1 changelog
    sh run.sh changelog

Los mensajes `feat:` y `fix:` (así como las secciones `Added`, `Changed`, `Fixed`, etc. en el cuerpo del commit) se agrupan en **Añadido**, **Cambiado** y **Corregido**. Los commits internos con prefijos como `ci:` o `chore:` aparecen en los detalles del Release.

## Licencia y avisos de terceros

Este proyecto se distribuye bajo la licencia [MIT](LICENSE).

- **Ícono de la aplicación**: adaptado de Google Material Icons (*Subtitles*), licencia Apache-2.0 (`assets/LICENSE-Material-Icons`).
- **Decodificación de audio**: PyAV (BSD-3-Clause) incluye bibliotecas dinámicas de FFmpeg bajo LGPL-2.1.
- **Modelos descargados bajo demanda** (no incluidos en el repositorio ni en el ejecutable): modelos de Whisper (MIT) y embeddings de voz WeSpeaker VoxCeleb (código Apache-2.0, pesos CC-BY-4.0).
