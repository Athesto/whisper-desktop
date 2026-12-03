#!/usr/bin/env sh
set -eu

# ----------------------------------------------------------------------
# METADATA AND HELP
# ----------------------------------------------------------------------

PROGRAM=$(basename "$0")
DEFAULT_ARG='--help'
HELP=$(cat <<EOF
Usage: ./${PROGRAM} [command]

Commands:
  local [py|app]  Run from Python (default) or open dist/Whisper-Desktop.app on macOS
  website [port]  Serve pages/ locally at http://127.0.0.1:<port> (default 8000)
  transcribe      Generate subtitles from a file without opening the app
  build           Build dist/Whisper-Desktop.app + DMG (macOS) or .exe (Windows)
  version         Print the version from pyproject.toml
  publish         Push the v<version> tag from pyproject.toml to origin
  doctor          Check Python, runtime dependencies, and WebView runtime
  changelog       Generate CHANGELOG.md from Git commits
  --help          Show this help
EOF
)
cmd=${1:-$DEFAULT_ARG}
[ "$cmd" = "--help" ] && printf '%s\n' "$HELP" && exit 0

# ----------------------------------------------------------------------
# FUNCTIONS
# ----------------------------------------------------------------------

cd "$(dirname "$0")"

cmd_version() {
    uv run --locked --python 3.13 --no-sync python - <<-'PY'
	import tomllib as t

	with open("pyproject.toml", "rb") as f:
	    print(t.load(f)["project"]["version"])
	PY
}

cmd_local() {
    mode=${1:-py}
    case "$mode" in
        py)
            printf '%s\n' 'Abriendo Whisper Desktop desde Python...' >&2
            uv run --locked --python 3.13 --no-dev app.py
            ;;
        app)
            if [ "$(uname -s)" != "Darwin" ]; then
                printf '%s\n' 'El modo app solo está disponible en macOS.' >&2
                return 1
            fi
            if [ ! -d "dist/Whisper-Desktop.app" ]; then
                printf '%s\n' 'No se encontró dist/Whisper-Desktop.app. Ejecuta ./run.sh build.' >&2
                return 1
            fi
            printf '%s\n' 'Abriendo dist/Whisper-Desktop.app...' >&2
            open dist/Whisper-Desktop.app
            ;;
        *)
            printf 'Modo local desconocido: %s. Usa py o app.\n' "$mode" >&2
            return 1
            ;;
    esac
}

cmd_website() {
    port=${1:-8000}
    printf 'Sirviendo pages/ en http://127.0.0.1:%s (Ctrl+C para detener)\n' "$port" >&2
    uv run --locked --no-sync --python 3.13 python -m http.server "$port" --bind 127.0.0.1 --directory pages
}

cmd_transcribe() {
    uv run --locked --python 3.13 --no-dev app.py transcribe "$@"
}


cmd_changelog() {
    if [ "$#" -eq 0 ]; then
        set -- --output CHANGELOG.md
    fi
    uv run --locked --no-sync --python 3.13 python scripts/changelog.py "$@"
}


cmd_doctor() {
    if ! command -v uv >/dev/null 2>&1; then
        printf '%s\n' '[ERROR] uv no está instalado o no está en PATH.' >&2
        return 1
    fi
    uv --version
    if ! doctor_python=$(uv python find --no-project --no-python-downloads 3.13); then
        printf '%s\n' '[ERROR] Falta Python 3.13. Instálalo con uv python install 3.13.' >&2
        return 1
    fi
    "$doctor_python" -u scripts/doctor.py
}


cmd_build() {
    if [ "${OS:-}" = "Windows_NT" ]; then
        PYINSTALLER_CONFIG_DIR="$PWD/build/pyinstaller-cache" UV_PROJECT_ENVIRONMENT=.venv-build MSYS2_ARG_CONV_EXCL="*" uv run --locked --python 3.13 --group build pyinstaller \
            --noconfirm --onefile --windowed --noupx \
            --name Whisper-Desktop --specpath build --icon '../assets/whisper.ico' \
            --add-data '../index.html:.' --add-data '../ui.js:.' --add-data '../assets:assets' --add-data '../pyproject.toml:.' \
            --collect-data webview --collect-all faster_whisper \
            --collect-all ctranslate2 --collect-all onnxruntime app.py
        return 0
    fi

    if [ "$(uname -s)" = "Darwin" ]; then
        arch=$(uname -m)
        project_version=$(cmd_version)
        PYINSTALLER_CONFIG_DIR="$PWD/build/pyinstaller-cache" UV_PROJECT_ENVIRONMENT=.venv-build uv run --locked --python 3.13 --group build pyinstaller \
            --noconfirm --onedir --windowed --noupx \
            --name Whisper-Desktop --specpath build --icon '../assets/whisper.icns' \
            --osx-bundle-identifier 'io.github.athesto.whisper-desktop' \
            --add-data '../index.html:.' --add-data '../ui.js:.' --add-data '../assets:assets' --add-data '../pyproject.toml:.' \
            --collect-data webview --collect-all faster_whisper \
            --collect-all ctranslate2 --collect-all onnxruntime app.py

        plist="dist/Whisper-Desktop.app/Contents/Info.plist"
        if [ -x /usr/libexec/PlistBuddy ] && [ -f "$plist" ]; then
            /usr/libexec/PlistBuddy -c "Set :CFBundleShortVersionString $project_version" "$plist" 2>/dev/null \
                || /usr/libexec/PlistBuddy -c "Add :CFBundleShortVersionString string $project_version" "$plist"
            /usr/libexec/PlistBuddy -c "Set :CFBundleVersion $project_version" "$plist" 2>/dev/null \
                || /usr/libexec/PlistBuddy -c "Add :CFBundleVersion string $project_version" "$plist"
            /usr/libexec/PlistBuddy -c "Set :CFBundleDisplayName Whisper Desktop" "$plist" 2>/dev/null \
                || /usr/libexec/PlistBuddy -c "Add :CFBundleDisplayName string Whisper Desktop" "$plist"
        fi

        if [ "${SKIP_DMG:-0}" != "1" ] && command -v hdiutil >/dev/null 2>&1; then
            dmg_stage="build/dmg"
            dmg_out="dist/Whisper-Desktop-macOS-${arch}.dmg"
            rm -rf "$dmg_stage" "$dmg_out"
            mkdir -p "$dmg_stage"
            ditto dist/Whisper-Desktop.app "$dmg_stage/Whisper-Desktop.app"
            ln -s /Applications "$dmg_stage/Applications"
            hdiutil create -volname "Whisper Desktop" -srcfolder "$dmg_stage" -ov -format UDZO "$dmg_out"
            rm -rf "$dmg_stage"
            printf 'Paquete generado: %s\n' "$dmg_out" >&2
        fi
        return 0
    fi

    printf '%s\n' 'Build is supported on Windows and macOS.' >&2
    return 1
}

cmd_publish() {
    git remote get-url origin >/dev/null
    status=$(git status --porcelain)
    if [ -n "$status" ]; then
        printf '%s\n' 'Commit the release changes before publishing.' >&2
        return 1
    fi

    project_version=$(cmd_version)
    tag="v$project_version"

    if git rev-parse --verify --quiet "refs/tags/$tag" >/dev/null; then
        if [ "$(git rev-parse "refs/tags/$tag^{commit}")" != "$(git rev-parse HEAD)" ]; then
            printf 'Tag %s already points to a different commit. Bump the version.\n' "$tag" >&2
            return 1
        fi
    else
        git tag "$tag"
    fi
    git push origin "refs/tags/$tag"
}

# ----------------------------------------------------------------------
# ENTRYPOINT
# ----------------------------------------------------------------------

fn="cmd_$cmd"
if ! printf '%s\n' "$fn" | grep -Eq '^cmd_[a-z][[:alnum:]_]*$' ||
   ! command -v "$fn" >/dev/null 2>&1; then
    printf 'Unknown command: %s\n' "$cmd" >&2
    exit 1
fi

now_ms() {
    ms=$(date +%s%3N 2>/dev/null || true)
    case "$ms" in
        ''|*[!0-9]*)
            if command -v perl >/dev/null 2>&1; then
                perl -MTime::HiRes=time -e 'printf "%.0f\n", time()*1000'
            else
                printf '%s000\n' "$(date +%s)"
            fi
            ;;
        *) printf '%s\n' "$ms" ;;
    esac
}

shift
started_at=$(now_ms)
"$fn" "$@"
elapsed_ms=$(($(now_ms) - started_at))
printf 'Task completed in %d.%03ds\n' "$((elapsed_ms / 1000))" "$((elapsed_ms % 1000))" >&2
