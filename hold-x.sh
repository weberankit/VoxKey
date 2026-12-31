#!/bin/bash
set -euo pipefail
cd "$(dirname "$(realpath "$0")")"
base="$HOME/.local/share/voicekeys"
unit="$HOME/.config/systemd/user/voicekeys-x.service"
binding=org.gnome.settings-daemon.plugins.media-keys.custom-keybinding:/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/voicekeys-mic/
action=${1:-install}
[[ $action = install || $action = undo ]] || exit 2
[[ $EUID != 0 ]] || { echo 'Run as your desktop user, without sudo.'; exit 1; }
[[ -f "$base/live.py" && -f live.py ]]
systemctl --user show-environment >/dev/null
sudo /bin/bash -s -- "$action" <<'ROOT'
set -euo pipefail
file=/etc/keyd/default.conf
marker=/etc/keyd/.voicekeys-created
[[ -x /usr/local/bin/keyd && -d /etc/keyd ]] || { echo "Install keyd 2.6 in /usr/local first."; exit 1; }
systemctl is-active --quiet keyd || { echo "Start keyd before continuing."; exit 1; }
service=/etc/systemd/system/voicekeys-x.service
backup=/etc/keyd/default.conf.before-voicekeys
rule='x = overloadt(voicekeys, x, 500)'
mkdir -p /etc/keyd
candidate=$(mktemp /etc/keyd/.tinyasr.XXXXXX)
trap 'rm -f "$candidate"' EXIT
if [[ $1 = undo ]]; then
    if [[ -e $backup ]]; then
        { cat "$backup"; printf '%s\n\n[voicekeys]\n' "$rule"; } | cmp -s - "$file" || { echo "Keyboard config changed. Kept it intact."; exit 1; }
        if [[ -f $marker ]]; then rm "$file" "$marker"; else cp -p "$backup" "$file"; fi
        /usr/local/bin/keyd reload
        rm "$backup"
    fi
    if [[ -f $service ]] && grep -q 'VoiceKeys hold signal' "$service"; then
        systemctl disable --now voicekeys-x.service
        rm "$service"
        systemctl daemon-reload
    fi
    exit 0
fi
if [[ -e $service ]] && ! grep -q 'VoiceKeys hold signal' "$service"; then exit 1; fi
if [[ ! -e $backup ]]; then
    if compgen -G '/etc/keyd/*.conf' >/dev/null; then
        echo "Custom keyd configuration found. No changes made. Use Ctrl+Alt+J."; exit 1
    fi
    printf '[ids]\n*\n\n[main]\n' > "$file"
    touch "$marker"
    cp -p "$file" "$backup"
fi
{ cat "$backup"; printf '%s\n\n[voicekeys]\n' "$rule"; } > "$candidate"
cmp -s "$backup" "$file" || cmp -s "$candidate" "$file" || exit 1
/usr/local/bin/keyd check "$candidate"
cat > "$service" <<'UNIT'
[Unit]
Description=VoiceKeys hold signal
After=keyd.service
Requires=keyd.service
PartOf=keyd.service
[Service]
DynamicUser=yes
SupplementaryGroups=keyd
RuntimeDirectory=voicekeys-x
WorkingDirectory=/run/voicekeys-x
NoNewPrivileges=yes
ProtectHome=yes
ProtectSystem=strict
RestrictAddressFamilies=AF_UNIX
ExecStart=/bin/bash -c 'rm -f held; /usr/bin/stdbuf -oL /usr/local/bin/keyd listen | while read -r event; do case "$$event" in +voicekeys) cat /proc/sys/kernel/random/uuid > next && mv next held ;; -voicekeys) rm -f held ;; esac; done; rm -f held'
Restart=always
RestartSec=1
[Install]
WantedBy=multi-user.target
UNIT
chmod 644 "$candidate"
mv "$candidate" "$file"
trap 'cp -p "$backup" "$file"; /usr/local/bin/keyd reload' ERR
/usr/local/bin/keyd reload
systemctl daemon-reload
systemctl enable --now voicekeys-x.service
sleep 1
systemctl is-active --quiet voicekeys-x.service
ROOT
if [[ $action = undo ]]; then
    systemctl --user disable --now voicekeys-x.service || true
    rm -f "$unit"
    systemctl --user daemon-reload
    gsettings set "$binding" binding '<Control><Alt>j'
    echo 'Restored X and Ctrl+Alt+J.'
    exit
fi

cat > "$base/hold.py" <<'PY'
import subprocess as sp, os, time
from pathlib import Path
from gi.repository import Gio, GLib
signal=Path('/run/voicekeys-x/held')
stop=Path(os.environ['XDG_RUNTIME_DIR'])/'voicekeys-live/mic.stop'
bus=Gio.bus_get_sync(Gio.BusType.SESSION,None)
def unlocked():
    try:
        return not bus.call_sync('org.gnome.ScreenSaver','/org/gnome/ScreenSaver','org.gnome.ScreenSaver','GetActive',None,None,Gio.DBusCallFlags.NONE,350,None).unpack()[0]
    except GLib.Error:return False
def token():
    try:return signal.read_text().strip()
    except OSError:return ''
previous=token()
child=None
last=0
while True:
    now=token()
    if now!=previous:
        previous=now
        if now and unlocked() and token()==now:
            child=sp.Popen(['/usr/bin/python3',str(Path(__file__).with_name('live.py')),'mic'],env=dict(os.environ,TINY_X_TOKEN=now))
    if child and child.poll() is not None:child=None
    if child and now and time.monotonic()-last>0.6:
        last=time.monotonic()
        if not unlocked() and stop.parent.exists():stop.touch()
    time.sleep(.035)
PY
mkdir -p "$(dirname "$unit")"
cat >"$unit" <<'UNIT'
[Unit]
Description=Hold X for live voice typing
PartOf=graphical-session.target
[Service]
ExecStart=/usr/bin/python3 %h/.local/share/voicekeys/hold.py
Restart=on-failure
[Install]
WantedBy=graphical-session.target
UNIT
systemctl --user daemon-reload
systemctl --user enable --now voicekeys-x.service
sleep 1
systemctl --user is-active --quiet voicekeys-x.service
if [[ $(gsettings get "$binding" binding) == "'<Control><Alt>j'" ]]; then gsettings set "$binding" binding "''"; fi
echo 'Ready. Tap X to type. Hold X for half a second to dictate. Release to stop.'
