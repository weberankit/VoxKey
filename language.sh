#!/bin/bash
set -eu
base="$HOME/.local/share/voicekeys"
case "${1:-}" in
    en|hi) choice="$1";;
    *) choice=$(zenity --list --title='VoiceKeys Language' --text='Choose the language for the next recording' --column=Code --column=Language en English hi 'हिन्दी (Hindi)' --height=270 --width=400) || exit 0;;
esac
[[ $choice == en || $choice == hi ]] || exit 0
echo "$choice" > "$base/language"
notify-send 'VoiceKeys' "Next recording language · $choice"
