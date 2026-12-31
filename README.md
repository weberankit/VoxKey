# VoiceKeys

**Offline voice typing and live computer audio captions for Ubuntu.** Dictate into a text field, or follow a lecture through headphones and save the transcript. VoiceKeys runs [TinyASR](https://huggingface.co/TelegramMessenger/TinyASR) on your CPU and supports many (default English and Hindi in Devanagari).

**Ubuntu preview** · Ubuntu 24.04 · GNOME on Wayland · Intel or AMD 64-bit · Python 3.12

[Install](#install) · [Use VoiceKeys](#use-voicekeys) · [Hold X to talk](#optional-hold-x-to-talk) · [How it works](#how-it-works) · [Privacy](#privacy-and-local-data) · [Troubleshooting](#troubleshooting) · [Uninstall](#uninstall)

| What you want to do | How to start | How to stop | Where the words go |
| --- | --- | --- | --- |
| Dictate with your microphone | Press **Ctrl + Alt + J** | Press it again | The focused text field and, when finished, the clipboard |
| Transcribe what your computer plays | Press **Ctrl + Alt + K** | Press it again | A live captions window and a dated text file |
| Dictate while holding a key | Hold **X** for 0.5 seconds | Release **X** | Same as microphone dictation. Requires [optional setup](#optional-hold-x-to-talk) |

VoiceKeys needs an internet connection for installation. Once the models are cached, speech recognition runs locally without an account, API key, GPU or subscription. TinyType is not required.

## Install

1. On GitHub, choose **Code → Download ZIP** and extract the archive. If you cloned the repository, open your local copy.
2. Open the folder containing [install.sh](install.sh). Right-click an empty area and choose **Open in Terminal**.
3. Review the installer, then run it as your regular desktop user.

```bash
bash install.sh
```

Ubuntu may ask for your password to install missing desktop packages. Run the script itself **without sudo**. It creates a Python environment for your account, installs dependencies, downloads and checks approximately 65 MiB of speech models, registers GNOME shortcuts and adds **VoiceKeys Language** to the applications menu. The Python packages take additional space.

The installer targets the default Ubuntu 24.04 desktop with IBus and a PulseAudio-compatible sound server such as PipeWire with PipeWire-Pulse. Windows, macOS, ARM and other desktop environments are outside this preview's supported configuration.

**After a restart**, sign in to GNOME and use the shortcuts. The standard setup starts a process when you press a shortcut. You do not need to launch an app at login.

## Use VoiceKeys

### Dictate into an application

1. Open **Text Editor** and click in a blank document.
2. Press **Ctrl + Alt + J** once. Allow a moment for the model to load, then speak a sentence.
3. Keep the cursor in the same field. In compatible applications, provisional words appear at the cursor and may change as you speak.
4. Press **Ctrl + Alt + J** again and wait for the last words to finish.

The microphone mode has no separate captions window. If the field stays empty, press **Ctrl + V** once after recording stops. If text already appeared, pasting the full transcript will duplicate it. To replace inaccurate text, select only the dictated passage before pasting.

> [!IMPORTANT]
> A completed microphone transcript replaces the clipboard, including when inline typing works. Clipboard managers may keep previous entries.

### Caption system audio only

Play a video, lecture or podcast. Press **Ctrl + Alt + K** to start the captions window. Press it again to stop. When VoiceKeys detects speech, it opens the saved transcript in your default text editor.

A typical output path is `~/Documents/Transcripts/Audio-20261231-143015.txt`. VoiceKeys uses your desktop's configured Documents directory.

This mode listens to the **default audio output**. It works with speakers or headphones and includes other apps playing through that output. It does not open a separate microphone stream. If your microphone is routed into the output mix, it can still appear in the transcript. Pause other audio when you want a single source. The saved file contains text only.

### Switch between English and Hindi

Open **VoiceKeys Language** from the GNOME applications menu. Choose a language before starting your next microphone or system audio session. Both modes share this selection.

| Language | Model | Recognition setting | Example |
| --- | --- | --- | --- |
| English, the default | `en-ru-uk` | `en` | Please send the notes after the meeting. |
| हिन्दी | `hi-mr-ur` | `hi-Deva` | कृपया बैठक के बाद नोट्स भेज दें। |

You can also change the language from Terminal. Run one of these commands.

```bash
# English
bash ~/.local/share/voicekeys/language.sh en

# Hindi in Devanagari
bash ~/.local/share/voicekeys/language.sh hi
```

The selection persists across restarts. VoiceKeys uses one recognition language per session. Accuracy can vary with mixed English and Hindi, accents, background noise and overlapping speakers.

## Optional hold X to talk

Use this mode if you prefer to hold a key while speaking. A quick tap still types `x`. Holding X for half a second starts dictation. Releasing X stops audio capture, and the recognizer finishes processing any buffered speech.

> [!WARNING]
> This optional change affects **all keyboards and users on the computer**. A long press no longer repeats X. Use it on a single-user machine. The standard shortcuts work without this change.

This add-on expects [keyd](https://github.com/rvaiya/keyd) 2.6 at `/usr/local/bin/keyd`, a running `keyd.service`, the `keyd` group and an existing `/etc/keyd/` directory with no other `.conf` files. It does not install keyd. If you already have keyboard mappings, keep using **Ctrl + Alt + J**. Do not delete your configuration to enable this feature.

After the standard installation, review [hold-x.sh](hold-x.sh) and run it as your regular user. The system changes require administrator approval.

```bash
bash ~/.local/share/voicekeys/hold-x.sh
```

This creates a keyd mapping and two systemd services named `voicekeys-x.service`, one system-wide and one for your account. It disables the default **Ctrl + Alt + J** binding. **Ctrl + Alt + K** remains available.

To restore the previous keyboard behavior, run this before removing keyd.

```bash
bash ~/.local/share/voicekeys/hold-x.sh undo
```

## How it works

```mermaid
flowchart TD
    J[Ctrl + Alt + J] --> M[Default microphone]
    X[Optional hold X] --> H[keyd and systemd]
    H --> M
    K[Ctrl + Alt + K] --> O[Default output monitor]
    M --> P[parec audio capture]
    O --> P
    P --> Q[In-memory audio queue]
    Q --> A[TinyASR streaming recognition]
    A -->|Microphone| I[IBus draft and committed text]
    A -->|Final microphone transcript| C[Clipboard]
    A -->|Computer audio| G[GTK live captions]
    G --> F[Text file]
```

### From audio to words

- **Capture.** The `parec` process reads the default microphone or output monitor as 16 kHz mono, signed 16-bit little-endian PCM. Each full 5,120-byte block contains 160 ms of sound. This is the input chunk size. Actual display latency also depends on the CPU, speech and application.
- **Recognition.** A capture thread feeds a queue while a worker runs TinyASR with four CPU threads and offline mode enabled. The recognizer emits provisional and final results. VoiceKeys starts a fresh recognition stream about every 295 seconds for longer sessions.
- **Inline typing.** A temporary IBus input method shows provisional text at the cursor. When consecutive drafts agree on earlier words, VoiceKeys commits them to the field. It avoids deleting text already entered, so the final clipboard version may differ from what the app displays. VoiceKeys attempts to restore the previous input method when the session ends.
- **Computer captions.** GTK displays the recent draft. Finalized speech is appended to the transcript file as recognition progresses.
- **Stopping.** A separate lock for each mode prevents duplicate capture sessions. The second shortcut press signals the running process to stop. A short stretch of silence helps the recognizer finish the last phrase.

Microphone sessions are limited to **10 minutes**. Computer audio sessions are limited to **60 minutes**. Start a new session for longer recordings. Wait for the previous transcription to finish first.

### Repository guide

| File | Responsibility |
| --- | --- |
| [install.sh](install.sh) | Checks the desktop, installs dependencies and models, and creates the menu entry |
| [live.py](live.py) | Captures audio, streams recognition, types through IBus and saves captions |
| [shortcuts.py](shortcuts.py) | Adds and removes the two GNOME custom shortcuts |
| [language.sh](language.sh) | Selects the language through Zenity or a command-line argument |
| [hold-x.sh](hold-x.sh) | Installs or removes the optional system-wide keyboard rule and the two listeners |
| [uninstall.sh](uninstall.sh) | Removes the installed application and its desktop integration |

### What changes on your computer

| Location | Contents |
| --- | --- |
| `~/.local/share/voicekeys/` | Installed scripts, Python environment, README and language preference |
| `~/.local/share/applications/voicekeys-language.desktop` | Language picker in the applications menu |
| `~/.cache/tinyasr/` | Shared model cache by default. The location follows `XDG_CACHE_HOME` |
| GNOME custom keyboard shortcuts | Entries for dictation and computer audio |
| `$XDG_RUNTIME_DIR/voicekeys-live/` | Per-session lock and stop files |
| `Documents/Transcripts/` | Saved system audio transcripts |

Only the optional hold-X installer adds a keyd configuration in `/etc/keyd/`, service files in `/etc/systemd/system/` and `~/.config/systemd/user/`, and a user listener named `hold.py`. The system service watches keyd layer changes. While the voice layer is active, it creates `/run/voicekeys-x/held`. The user listener checks that signal and the GNOME lock state to decide when to start dictation.

## Privacy and local data

- VoiceKeys processes audio in memory. The application does not write raw recordings to disk or send speech to a transcription server.
- Your destination application, clipboard manager and any folder synchronization tools can retain or sync the text. Choose a suitable destination for sensitive content.
- Avoid dictating passwords or secrets. Stop recording before switching fields, changing users or locking the computer.
- Only transcribe audio you have permission to capture, especially during calls or meetings.

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| A shortcut does nothing | Open **Settings → Keyboard → View and Customize Shortcuts → Custom Shortcuts**. Look for VoiceKeys. If another shortcut already uses the combination, assign an unused one. Notifications still show the defaults. |
| “No speech detected” | Check the input meter in **Settings → Sound**. For computer audio, confirm the app is playing through the default output. Choose the correct language and try a longer sentence. |
| Words appear only after you stop | Test in GNOME Text Editor. Some applications display only committed words or ignore IBus composition. Use the clipboard fallback if necessary. |
| The first words are delayed | The model loads at the start of each session. Allow a moment before speaking. Slow CPUs may take longer to finish. |
| A cached model is missing | Rerun `bash install.sh` from the extracted repository while online. The installer verifies and downloads missing models. |
| Hold-X setup refuses to continue | Check the keyd requirements above. Existing keyboard configuration is preserved. Use the default shortcut instead. |

For an audio routing check, these commands print device names without starting a recording.

```bash
pactl get-default-source
pactl get-default-sink
```

For **optional hold-X mode only**, check the system and user services separately.

```bash
systemctl status voicekeys-x.service
systemctl --user status voicekeys-x.service
```

## Uninstall

Stop both recording modes first. Run the following as the account that installed VoiceKeys.

```bash
bash ~/.local/share/voicekeys/uninstall.sh
```

The uninstaller removes the VoiceKeys application directory, menu entry and shortcuts. If hold-X is installed, it runs the keyboard undo step, which may request administrator approval. If the keyd configuration has since changed, the script stops instead of overwriting your edits.

Saved transcripts, the shared TinyASR cache, Ubuntu packages and the downloaded repository remain on disk.

## Development and testing

For a quick smoke test after making changes, install from a clean Ubuntu user account. Dictate a short sentence in Text Editor, switch to Hindi, then caption a short audio sample. Check the beginning and end of the saved file. After uninstalling, confirm that unrelated shortcuts and saved transcripts remain.

The preview was exercised in an isolated Linux desktop session with sample audio. Tests covered installation, IBus text updates, transcript creation, language selection, shortcut registration and removal. The hold-X rule was checked with simulated keyboard events. Behavior on other keyboards, desktop sessions and applications may vary.

When reporting a problem, include your Ubuntu version, session type, target application, selected language and a short reproduction using non-sensitive text. Remove personal transcripts and account details from logs and screenshots.

## Dependencies and credits

- [Telegram TinyASR models](https://huggingface.co/TelegramMessenger/TinyASR) and the [TinyASR recognition engine](https://github.com/dkaraush/tinyasr)
- [TinyASR Python bindings 0.2.0](https://pypi.org/project/tinyasr/0.2.0/), [PyAV](https://pyav.org/) and [platformdirs](https://platformdirs.readthedocs.io/)
- [IBus](https://github.com/ibus/ibus), GTK, PulseAudio-compatible audio tools and [wl-clipboard](https://github.com/bugaevc/wl-clipboard)
- [keyd](https://github.com/rvaiya/keyd) for optional hold-to-talk behavior

VoiceKeys is an independent project. Each third-party component retains its own license.
