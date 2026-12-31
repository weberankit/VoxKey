#!/bin/bash
set -euo pipefail
base="$HOME/.local/share/voicekeys"
[[ $EUID != 0 && -f "$base/.voicekeys" && ! -L "$base" ]] || { echo 'No VoiceKeys installation for this account.'; exit 1; }
if [[ -e "$HOME/.config/systemd/user/voicekeys-x.service" || -e /etc/keyd/default.conf.before-voicekeys ]]; then bash "$base/hold-x.sh" undo; fi
/usr/bin/python3 "$base/shortcuts.py" --remove
rm -f "$HOME/.local/share/applications/voicekeys-language.desktop"
rm -rf -- "$base"
echo 'VoiceKeys removed. Transcripts, shared TinyASR model cache and Ubuntu packages were kept.'
