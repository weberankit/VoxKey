#!/bin/bash
set -euo pipefail
umask 077
cd "$(dirname "$(realpath "$0")")"
base="$HOME/.local/share/voicekeys"
[[ $EUID != 0 && $(uname -m) = x86_64 && ${XDG_CURRENT_DESKTOP:-} = *GNOME* ]] || { echo 'Use an Ubuntu 24.04 x86-64 GNOME desktop as a regular user.'; exit 1; }
if [[ -e "$base" && ! -f "$base/.voicekeys" ]]; then echo "Existing unrelated directory at $base. Stopping."; exit 1; fi
if ! /usr/bin/python3 -c 'import sys, gi, ensurepip; assert sys.version_info[:2]==(3,12); gi.require_version("IBus","1.0"); gi.require_version("Gtk","3.0")' 2>/dev/null || ! (for a in parec wl-copy notify-send zenity xdg-open; do command -v "$a" >/dev/null || exit 1; done); then
    echo "Installing required Ubuntu desktop packages. Review the package list before accepting."
    sudo apt-get install python3-venv python3-gi gir1.2-ibus-1.0 gir1.2-gtk-3.0 ibus pulseaudio-utils wl-clipboard libnotify-bin zenity xdg-utils
fi
/usr/bin/python3 -c 'import sys;sys.exit(0 if sys.version_info[:2]==(3,12) else "Requires Ubuntu system Python 3.12")'
mkdir -p "$base" "$HOME/.local/share/applications"
touch "$base/.voicekeys"
echo 'Setting up the private Python environment…'
if [[ ! -x "$base/venv/bin/pip" ]]; then /usr/bin/python3 -m venv "$base/venv"; fi
py="$base/venv/bin/python"
"$py" -m pip install --disable-pip-version-check --only-binary=:all: tinyasr==0.2.0 av==19.1.0 platformdirs==4.16.0
"$py" - <<'PY'
import tinyasr
for model,lang in [('en-ru-uk','en'),('hi-mr-ur','hi-Deva')]:
    print('Checking or downloading',model,flush=True)
    recognizer=tinyasr.Model(model)
    if lang not in recognizer.languages:raise RuntimeError('Model language unavailable')
    with recognizer.stream(language=lang) as stream:stream.finish()
PY
for f in live.py shortcuts.py language.sh hold-x.sh uninstall.sh README.md; do
    if [[ ! "$f" -ef "$base/$f" ]]; then install -m 600 "$f" "$base/$f"; fi
done
if [[ ! -f "$base/language" ]]; then echo en >"$base/language"; fi
/usr/bin/python3 "$base/shortcuts.py"
cat >"$HOME/.local/share/applications/voicekeys-language.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=VoiceKeys Language
Exec=/bin/bash "$base/language.sh"
Icon=audio-input-microphone
Categories=Utility;
Terminal=false
EOF
echo 'VoiceKeys installed. Toggle Ctrl+Alt+J for microphone or Ctrl+Alt+K for computer audio. Open VoiceKeys Language to switch languages.'
