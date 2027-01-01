# LinxAmp 1.0.0 candidate on `main`

The [stable downloads](https://github.com/gabriel-moisa/LinxAmp/releases/latest) are for 0.7.1. See the [verification results and proposed milestones](roadmap.md#100-candidate).

Use the playback and video menus for DSP, A–B loops, subtitles and picture-in-picture. The advanced library, network and device commands below run in a terminal. See also the [plugin API](plugins.md) and [portable build instructions](../../packaging/portable/README.md). The new packages are local test builds. Hardware compatibility, external services and long playback sessions require separate validation.

## Playback and appearance

Open the playback menu in any skin. **DSP · A–B** contains the 31-band EQ, one parametric filter (Hz, Q and dB), sample rate, PCM output format, tempo, pitch in semitones, stereo width, reverb, compressor, limiter, genre preset matching, equal-power transitions and resume. Settings take effect on the next output stream. Enable the main EQ for genre presets. To loop, choose A while playing a local track and choose B at least a quarter second later. Turn A–B off to resume. Zero cancels the sleep timer.

Put UTF-8 `.lrc` and `.cue` files next to their audio file with matching stems. Open LRC for a synchronized window. Pick CUE chapters to seek within the current file. Gapless playback uses same-rate local files when shuffle, crossfade and repeat-track are off. MP3, AAC, M4A, Ogg and Opus can retain encoder padding.

For direct PCM WAV output install alsa-utils. **Lower hardware volume first.** This bypasses player gain and DSP. Use `linxamp --direct-pcm hw:0,0 FILE.wav` with the correct ALSA hardware ID. It requests no software conversion. Verify the signal on your own hardware before relying on bit accuracy.

Colors → JSON saves and imports palettes, theme mode and panel layout. The skin archive is separate. The Modern visualizer context menu offers a MilkDrop text editor, OpenGL drawing and monitor selection on multi-screen systems. Windows scripts, DLLs and unsupported AVS components remain disabled. Video → A/V provides timing, brightness, contrast, saturation, zoom, vertical crop, rotation and a software decoding preference for ordinary playbin streams. The default lets GStreamer choose the decoder. PiP opens a small always-on-top window. ASS/SSA support displays timed dialogue without styling, effects or embedded fonts.

## Local library

Commands run in the foreground. Use your own files. Outputs are created exclusively and existing files are preserved.

```sh
linxamp --library-tools analyze *.flac
linxamp --library-tools duplicates *.flac
linxamp --library-tools dj *.flac --bpm 115 --genre rock --prefer-rated --limit 30 --output mix.m3u8
linxamp --library-tools organize *.flac --output "$HOME/Organized"
```

The analyzer estimates tempo and tonal center. DJ ranks by tempo distance and optional saved ratings and alternates artists when possible. Duplicate detection groups identical Chromaprint fingerprints for tracks of at least ten seconds. These comparisons use up to the first two minutes. Organization copies into artist and album folders. FFmpeg needs the Chromaprint muxer for fingerprints.

`linxamp --library-tools identify FILE` sends the fingerprint and duration to [AcoustID](https://acoustid.org/webservice) using ACOUSTID_CLIENT and prints potential MusicBrainz matches without changing tags. `linxamp --library-tools cover RELEASE_UUID --output cover.jpg` explicitly requests a JPEG from the [Cover Art Archive](https://musicbrainz.org/doc/Cover_Art_Archive/API). Use permitted artwork only.

Optional play reporting uses the existing local play counter. Set LINXAMP_SCROBBLE to listenbrainz, lastfm or both separated by a comma before launching. Supply LISTENBRAINZ_TOKEN or LASTFM_API_KEY, LASTFM_SECRET and LASTFM_SESSION privately. It sends artist, title, approximate start time and, for ListenBrainz, the album when available. It does not retry failed reports. Remove the variable and restart to disable.

## Radio and network

```sh
linxamp --network stations --country RO --language romanian --genre rock --output radio.m3u8
linxamp --network remote
linxamp --network record --source "$AUTHORIZED_URL" --seconds 600 --authorized --output clip.opus
linxamp --network timeshift --source "$AUTHORIZED_URL" --seconds 3600 --window 600 --authorized --output buffer
```

The station command contacts Radio Browser and prints metadata with logo URLs. To save a permitted station logo use `linxamp --network logo --source HTTPS_LOGO_URL --output station.png`. To replay the most recent minute of completed segments, use `linxamp --network rewind --source buffer --seconds 60 --output replay.opus` and open replay.opus in the player. ICY history follows stream-history consent and is disabled for time-limited history. The remote serves only 127.0.0.1. Open the printed address, paste the temporary PIN and use the transport buttons. For mobile use a trusted encrypted tunnel to that loopback port. Stop with Ctrl+C. The remote never listens on all interfaces.

Only capture a stream you are allowed to record. Add `--at 2027-03-15T20:00:00` with your own future date to wait in the foreground. The timeshift job creates a rolling HLS folder. To pause and seek, open the live playlist in an HLS/DVR client. Expired segments disappear. Availability of local HLS seeking in LinxAmp depends on the GStreamer demuxer.

`linxamp --network jellyfin --source "$HTTPS_SERVER" --search TEXT` uses JELLYFIN_TOKEN. For subsonic or navidrome use SUBSONIC_USER and SUBSONIC_PASSWORD. Use only a library you are authorized to access. Supply `--track ID --output FILE` instead of a search to save a track for local playback. For an authorized media URL accessible to the receiver use `--network cast --device NAME --source URL --mime audio/mpeg` with PyChromecast, or `--network dlna --device DESCRIPTION_URL --source URL` with upnpclient. These optional integrations require the relevant accounts, devices and dependencies.

## Portable devices and discs

```sh
linxamp --device sync /path/to/first /path/to/second
linxamp --device transfer *.flac --format mp3 --output /path/to/device
linxamp --device mtp FILE 'mtp://DEVICE/Storage/Music/FILE'
linxamp --device cd-info
linxamp --device cd-play --track 1
linxamp --device rip --track 1 --format flac --output track01.flac
linxamp --device burn *.wav
```

Sync previews top-level audio additions both ways. Transfer converts in a temporary directory. MTP uses a GIO device URI and a local path in either order. Add `--apply` to copy. There is no deletion or replacement. Disc info uses cd-info from libcdio-utils. Playback and extraction need gst-launch-1.0 and cdparanoiasrc. Set `--drive /dev/sr1` for another drive. Burn prepares CD-quality tracks, checks duration and invokes wodim only with **--apply**, which writes to physical media. Check disc capacity first. Use only material you are entitled to copy.
