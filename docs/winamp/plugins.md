# Linux plugin API 1

LinxAmp starts a plugin only when you choose it in the playback menu under **LinxAmp · API 1**. The plugin runs as a separate executable with your account's permissions. It can access files and the network. Only install code you trust. No plugin runs at startup or when a playlist, skin or backup is opened.

## Install a local example

Close the existing player first. Create a private directory outside the player profile and save this example as `$HOME/.local/lib/linxamp/Track.linxamp-plugin`.

```python
#!/usr/bin/python3
import json
import sys

request = json.load(sys.stdin)
if request.get("api") != 1:
    sys.exit(1)
track = request["track"]
text = " · ".join(filter(None, (track["artist"], track["title"])))
print(json.dumps({"api": 1, "action": "notice", "value": text[:256] or "LinxAmp"}))
```

```sh
chmod 700 "$HOME/.local/lib/linxamp" "$HOME/.local/lib/linxamp/Track.linxamp-plugin"
LINXAMP_PLUGIN_DIR="$HOME/.local/lib/linxamp" linxamp
```

The launch directory must be absolute. The user must own the directory and executables. Symlinks and group or world writable entries are ignored. Remove the environment variable and restart to disable plugins.

## Protocol

The process receives a UTF-8 JSON object on standard input followed by EOF. The fields are `api` (1), `state` (Playing, Paused or Stopped), `position` and `duration` in seconds, `volume` (0–100), and `track` with title, artist, album and genre strings. No separate path field is sent. Titles can include filenames. The environment is limited to HOME, USER, LANG, LC_ALL and a system PATH.

Return one JSON object with `api` set to 1 and one of these actions. Use standard output for the response only.

| action | value |
|---|---|
| notice | 1–256 printable characters |
| volume | integer from 0 to 100 |
| seek | seconds within the current track |
| next | omit |
| pause | omit |

The player accepts one running plugin, a five-second timeout and responses up to 16 KiB. Exit with status zero. Responses arriving after a track change are discarded. Use MPRIS for long-running controllers. The JSON protocol does not load native libraries into the audio engine.

## În română

Extensiile se activează prin variabila de mediu din exemplu. Alege manual extensia din meniul de redare. Executabilul are drepturile contului tău. Instalează doar cod verificat. Datele de intrare și răspunsul sunt obiecte JSON codificate UTF-8. Extensia trebuie să răspundă în cinci secunde. Pentru dezactivare, repornește fără variabila LINXAMP_PLUGIN_DIR.
