# Formats, decoders and discovery

[Inventory and delivery order](README.md) · [Shortcut map](shortcuts.md)

The scope follows the Windows guide’s named extensions and input components. A filename can be selectable, discoverable in a folder, decodable, seekable, editable and associated with the desktop independently. LinuxWinamp tries explicitly opened files even when their extension is outside the scan list. “Available” below covers the stated sample, with the tested plugins installed.

Check the Linux side in [`media.py`](../../media.py), [`launcher.py`](../../launcher.py), [`install_deps.py`](../../install_deps.py), [`playlists.py`](../../playlists.py), [`test_linuxwinamp.py`](../../test_linuxwinamp.py).

## Audio files

The samples here were decoded through the player’s Deck with distribution GStreamer plugins. For details see [probe conditions](#probe-conditions). See [Winamp’s Windows guide](https://support.winamp.com/winamp-desktop-player-for-windows) and [Winamp release history](https://winampheritage.com/version-history).

| ID | Winamp behavior | LinuxWinamp 0.2.0 | Status | Plan | Acceptance check |
| --- | --- | --- | --- | --- | --- |
| AUDIO-01 | MP3 and MP2 | Folder discovery and signal output worked for both. | Available | Keep | Check VBR duration, seeking, tags and end of stream independently. |
| AUDIO-02 | MP1 | Missing from discovery. No separate Layer I signal fixture was tested. | Unverified | Study | Use a valid Layer I fixture and probe before adding the suffix. |
| AUDIO-03 | AAC and M4A | ADTS AAC and AAC in M4A produced samples. ALAC in M4A also played. | Available | Keep | Distinguish raw and wrapped AAC and test seeking after a tag read. |
| AUDIO-04 | FLAC | Discovery and playback work, including tag editing on supported files. | Available | Keep | Check mono, stereo, 24-bit source data and an embedded picture. |
| AUDIO-05 | OGG Vorbis | OGG and OGA produced audio. | Available | Keep | Check chained content and late comments separately from a simple file. |
| AUDIO-06 | WAV, AIF and AIFF | PCM, 24-bit WAV, float WAV and AIFF samples played. | Available | Keep | Test both byte orders, unusual headers and a file with metadata chunks. |
| AUDIO-07 | AU | An uncompressed AU file played. | Available | Keep | Check a second supported encoding, duration and seek. |
| AUDIO-08 | SND, VOC and W64 | Direct SND, Creative Voice and Wave64 samples produced audio. Folder discovery missed them. | Partial | First | Add tested suffixes to discovery and selection. Check duration fallback and unsupported variants. |
| AUDIO-09 | WMA without protection | A WMA v2 file played. | Available | Keep | Test seeking and Windows Media tags. Treat unsupported protected content explicitly. |
| AUDIO-10 | ASF audio and video | Both test containers decoded on direct open. The suffix was skipped by scans. | Partial | First | Discover the extension without assuming every ASF has pictures. Verify sound-only and audiovisual cases. |
| AUDIO-11 | MKA | A Matroska file with FLAC audio played. | Available | Keep | Check audio-only behavior and multiple audio tracks. |
| AUDIO-12 | VLB and NSA | Legacy suffixes have no dedicated support claim. | Missing | Study | Find an authorized test sample and identify its encoding before proposing a decoder. |
| AUDIO-13 | Windows Media DRM entitlement handling | No Windows license service exists. The 5.8 changes removed DRM support. | Missing | Archive | Give a clear unsupported-media message. Keep unprotected playback independent. |
| AUDIO-14 | Surround MP3 and other multichannel sources | The current signal path is stereo. | Partial | Next | Test decoding separately from channel preservation in [output routing](sound.md). |

## Sequenced and tracker formats

An installed decoder alone does not establish support. MIDI additionally depends on synthesis resources. No third-party song data is required for these checks. See [Winamp’s Windows guide](https://support.winamp.com/winamp-desktop-player-for-windows) and [5.8 beta changes](https://www.neowin.net/software/winamp-58-build-3660-beta-official/).

| ID | Winamp behavior | LinuxWinamp 0.2.0 | Status | Plan | Acceptance check |
| --- | --- | --- | --- | --- | --- |
| SEQ-01 | MID and MIDI synthesis | Directly opened calibration events produced samples via midiparse and fluiddec with a soundfont. Folder scans missed both suffixes. | Partial | Next | Test a missing soundfont, an available synth and timed playback. Clear the observed plugin warning before advertising full support. |
| SEQ-02 | RMI and KAR | A RIFF-wrapped MIDI event and a basic MIDI event named KAR played. No lyrics or karaoke behavior was tested. | Partial | Next | Add detection tests, a genuine timed-text fixture and a no-synth error case. |
| SEQ-03 | MIZ | Compressed MIDI is outside the scan list. | Unverified | Study | Check a small known-good compressed event file and enforce limits before accepting archives. |
| SEQ-04 | MOD | Discovery and a silent one-pattern module reached the audio sink. | Available | Keep | Check nonzero signal with a calibration sample and verify Stop on a looping pattern. |
| SEQ-05 | XM, IT, S3M, MTM and 669 | These are in the folder scan set. The simple MOD test does not cover them. | Unverified | Next | Supply one independent fixture per type and verify output, length and loop behavior. |
| SEQ-06 | AMF, FAR, NST, OKT, PTM, STM and ULT | No discovery mapping or fixture evidence for these tracker families. | Unverified | Study | Probe each extension and add only verified variants with bounded playback and error tests. |
| SEQ-07 | ITZ, MDZ, S3Z and STZ | Compressed tracker names are absent from discovery. | Unverified | Study | Confirm archive and decoder support separately using small valid and malformed fixtures. |

## Video containers and legacy inputs

This section tests decoding. [Video windows](video.md) covers controls, aspect ratio and track switching. See [Winamp’s Windows guide](https://support.winamp.com/winamp-desktop-player-for-windows) and [5.8 beta changes](https://www.neowin.net/software/winamp-58-build-3660-beta-official/).

| ID | Winamp behavior | LinuxWinamp 0.2.0 | Status | Plan | Acceptance check |
| --- | --- | --- | --- | --- | --- |
| CONTAINER-01 | AVI | MPEG-4 Part 2 and H.264 in AVI played with MP3 sound. | Available | Keep | Check video frames and audio samples after seek and near EOF. |
| CONTAINER-02 | MP4 and unprotected M4V | H.264 with AAC in MP4 and MPEG-4 Part 2 with AAC in M4V played. | Available | Keep | Compare audio-only MP4, video MP4 and unprotected M4V. Reject unsupported protected content clearly. |
| CONTAINER-03 | MKV | H.264 and FLAC in Matroska played. | Available | Keep | Verify audio and subtitle switching on a second multi-track fixture. |
| CONTAINER-04 | MPG and MPEG | MPEG-1 and MPEG-2 program streams with MP2 produced sound and pictures. | Available | Keep | Test each container through a folder import and a playlist. |
| CONTAINER-05 | M2V elementary video | A direct-open MPEG-2 video-only file rendered frames. It was absent from discovery. | Partial | First | Scan the file, show a picture with no audio stream and stop cleanly. |
| CONTAINER-06 | WEBM | VP8 with Vorbis and VP9 with Opus played. | Available | Keep | Confirm duration, frame delivery and unmuted samples for each pairing. |
| CONTAINER-07 | FLV | Sorenson-style FLV and H.264 with audio worked for the generated samples. | Available | Keep | Exercise timestamp jumps without requiring a Flash runtime. |
| CONTAINER-08 | WMV | WMV2 with WMA2 played. | Available | Keep | Confirm aspect, seek and end of stream. Keep protected files out of the acceptance fixture. |
| CONTAINER-09 | NSV and legacy VP codecs | No discovery support. A demuxer name is insufficient evidence. | Unverified | Study | Use an authorized local fixture and check both audio and decoded pictures before listing support. |
| CONTAINER-10 | SWF and legacy Flash playback | No Flash player or script runtime is embedded. | Missing | Archive | Identify unsupported input without launching code or silently treating it as FLV. |
| CONTAINER-11 | CDA disc tracks | The software cannot open audio CDs through the drive. | Missing | Study | Use the [disc workflow](devices.md). A small CDA shortcut alone has no audio to decode. |
| CONTAINER-12 | Line input via a special location | Open URL currently accepts HTTP(S) only. | Missing | Study | Offer an explicit, permission-aware capture input if pursued. Stop must release the device and never save audio implicitly. |

### Probe conditions

The comparison used the 0.2.0 player code in isolated x86-64 Ubuntu 24.04 and 26.04 environments with GStreamer 1.24.2 and 1.28.2 respectively. The standard [TestCodecs suite](../../test_linuxwinamp.py) checks scanned containers and a silent MOD. Extra one-off probes used locally generated test tones, small video patterns, a single MIDI calibration event and a RIFF wrapper. The probes compared folder discovery with direct decoding, checked for end-of-stream, nonzero signal where expected and decoded video frames. A silent module tests delivery of buffers only.

* Both environments returned audio from the MIDI event with a soundfont installed. The first 26.04 MIDI load also emitted GLib property-registration warnings. Running `gst-inspect-1.0 fluiddec` by itself reproduced the same warnings with the Ubuntu 1.28.2 `gst-plugins-bad` module. This happens before opening a file and without loading LinuxWinamp.
* Additional Linux formats exercised include M4B, Opus, WavPack, AC-3, MOV, OGV and MPEG transport stream. APE is discoverable but has no corresponding encoder fixture in the standard suite. A direct Speex-in-Ogg sample played with a .spx suffix outside the discovery list.
* An extra M2TS check returned sound and pictures with AC-3, while the MP2 variant returned pictures only. This is why a container result never guarantees its other codec combinations.
* Playlist formats M3U, M3U8, PLS, B4S, ASX and WPL are in [file exchange](playlists.md). ICY, HLS and protocols are in [radio and services](online.md). The guide’s [file list](https://support.winamp.com/winamp-desktop-player-for-windows) explicitly leaves some rare variants unnamed.

### Before adding an extension

Verify a good fixture, an invalid file, detection by the picker, folder discovery, playlist import and desktop MIME registration. Recheck the playing title and duration. Add a regression test that fails if the expected audio or video stream goes missing. Keep the tests independent of the user’s sound card and personal media.
