# Equalizer, ReplayGain, output and transitions

[Inventory and delivery order](README.md) · [Shortcut map](shortcuts.md)

LinxAmp mixes through GStreamer. The mixer uses floating-point stereo at 48 kHz by default and preserves the sample rate during gapless album playback. It applies ReplayGain, EQ preamp, ten filters, balance, optional mono mixing, a peak limiter and master gain with fades. Desktop routing and the final converter determine the output device format.

Check the Linux side in [`equalizer.py`](../../equalizer.py), [`eq_dialog.py`](../../eq_dialog.py), [`replaygain.py`](../../replaygain.py), [`media.py`](../../media.py), [`player.py`](../../player.py), [`classic_panels.py`](../../classic_panels.py).

## 0.7.0 playback controls

Open **Settings** with **Ctrl+P**. Gapless playback and mono start off. The output buffer starts at **System default**.

- **Gapless playback** (MIX-03) joins consecutive local WAV and FLAC files on one output stream. Turn **Crossfade** off to enable it. Turning crossfade back on keeps your gapless preference. Both tracks need known durations and the same sample rate of 44.1, 48, 88.2, 96, 176.4 or 192 kHz. The player follows queue order without comparing album tags.
- **Mono output** (OUT-05) averages the left and right channels after balance, sending the same signal to both speakers. Saving changes applies to both sides of an active fade.
- **Output buffer** (OUT-08) requests 50, 100, 200 or 500 ms when the next audio output opens. **System default** leaves buffering to the sink. Some drivers choose different hardware sizes. A larger buffer can help with dropouts and delay the audible response to a control.

**Shuffle**, repeat-one, pending requests and changes to a saved per-track EQ curve use ordinary track changes. The player checks the queue again before the next track reaches the mixer. Stop-after, new requests and reordering therefore take precedence over a preloaded file. Seeking reopens the audible file alone, with the next boundary using an ordinary transition. Lossy encoder padding and playlist wraparound have no gapless guarantee.

The [album checks](../../test_album_playback.py) split a synthetic stereo signal into three files at uneven boundaries and compare every decoded sample and buffer timestamp at the silent sink. The 48 kHz WAV and FLAC tests each check 121,920 stereo frames. The 44.1 kHz FLAC test checks 112,014 frames. [Private PipeWire checks](../../pipewire_checks.py) cover buffer requests with automatic and explicit device selection.

## 0.5.0

**Scan ReplayGain** measures the selected local files with FFmpeg. Use **Track gain** for individual tracks. For **Album gain**, select the complete album first. The scanner groups the selection by album artist and album across discs, falling back to the track artist when needed. Files without an album use their parent folder. It only measures files in the selection.

Review the suggested gain at −18 LUFS and the sample peaks. Click a filename to toggle it or use **Check album**. Only **Save checked files** writes tags. Audio samples stay unchanged. WAV is preview-only. Opus stores R128 gains and shows peaks in the preview. Reload a track to hear the new tags with ReplayGain enabled. See the [measurement and write checks](../../test_gain_scan.py) and [review dialog checks](../../test_gain_dialog.py).

**Audio output** lists PulseAudio and PipeWire-Pulse devices through GStreamer. Choose an output from the playback menu for an immediate switch, or open **Ctrl+P** and save the setting. The choice belongs to LinxAmp. Removing the selected device returns both decks to **System default** with a notice. Other backends keep automatic routing. Run [test-pipewire.sh](../../test-pipewire.sh) to switch between two private sinks during playback, pause and crossfade and verify fallback, volume, balance and the unchanged desktop default.

The comparison tables below keep the 0.2.0 baseline.

## Graphic equalizer

**Update for 0.3.1** · [EQ-06 now includes 50 built-in presets](../../README.md#equalizer-and-windows-presets). The table records the 0.2.0 baseline. Verify that browsing leaves playback unchanged, choosing a preset enables EQ and the same selection reaches the dialog and detached Classic panel. Check a saved curve named Deep House alongside the built-in and an existing Deep House (2). The user curve should reappear as Deep House (3) after upgrading.

**Classic centers in Hz** are 70, 180, 320, 600, 1000, 3000, 6000, 12000, 14000 and 16000. **ISO** uses 31.5, 63, 125, 250, 500, 1000, 2000, 4000, 8000 and 16000. Older artwork can show different rounded labels. See [Winamp’s Windows guide](https://support.winamp.com/winamp-desktop-player-for-windows) and [General Preferences](https://www.meggamusic.co.uk/winamp/docs/help/General_Preferences.htm).

| ID | Winamp behavior | LinuxWinamp 0.2.0 | Status | Plan | Acceptance check |
| --- | --- | --- | --- | --- | --- |
| EQ-01 | Show or hide the graphic EQ | Alt+G opens a separate tool or toggles the Classic panel. | Available | Keep | Adjust a band while navigating the library and keep both windows responsive. |
| EQ-02 | Enable or bypass the curve | Enabled is independent of stored gains. | Available | Keep | Apply a non-flat curve, bypass it and re-enable it without losing settings. |
| EQ-03 | Adjust ten bands and a preamp | Each control spans −12 to +12 dB with fine steps in the full editor. | Available | Keep | Test both limits, small changes, numeric input, reset and restart. |
| EQ-04 | Change frequency layout | Classic and ISO centers are applied to the filters. | Available | Keep | Verify the actual frequencies, the displayed units and the order in a right-to-left locale. |
| EQ-05 | Select the original 4Front or Constant-Q implementation | GStreamer equalizer-nbands provides a different filter implementation. | Missing | Study | Measure center response, bandwidth and interaction with neighboring bands. Describe any supported alternative precisely. |
| EQ-06 | Select a built-in curve | Eight built-ins include Flat and Rock. | Available | Keep | Apply a preset with the equalizer off. Confirm the graph, controls and output agree. |
| EQ-07 | Save, replace and delete custom presets | Named presets live in the profile. | Available | Keep | Cancel an overwrite, protect the built-ins and reload a custom Unicode name. |
| EQ-08 | Automatically load a curve per file | Auto EQ stores a curve by file or station. | Available | Keep | Alternate two sources, disable automatic updates and confirm both curves return after re-enabling. |
| EQ-09 | Import Winamp EQF and Q1 libraries | The reader accepts one or multiple version 1.1 records. | Available | Keep | Import a multi-record file with repeated names. Reject truncation without changing playback or the old library. |
| EQ-10 | Export the current settings to EQF | One preset is exported with quantized gains. | Available | Keep | Read it back independently. Verify preamp order, flat point, endpoints and names. |
| EQ-11 | Manage a complete preset library on disk | Multiple presets can be imported. Export is single-curve only. | Partial | Later | Export selected curves as one compatible library and verify collisions and encoding. |
| EQ-12 | Toggle peak limiting | The processing chain has an always-on limiter. | Partial | Later | Document the ceiling. Test an optional bypass at a private sink while keeping master mute authoritative. |

## ReplayGain playback and analysis

Read playback adjustment separately from measuring or writing a file. ReplayGain changes playback loudness without permanently normalizing the source audio. See [Winamp’s Windows guide](https://support.winamp.com/winamp-desktop-player-for-windows) and [General Preferences](https://www.meggamusic.co.uk/winamp/docs/help/General_Preferences.htm).

| ID | Winamp behavior | LinuxWinamp 0.2.0 | Status | Plan | Acceptance check |
| --- | --- | --- | --- | --- | --- |
| GAIN-01 | Switch between off, track and album adjustment | Track and Album read existing tags. The default is Off. | Available | Keep | Use contrasting gains for two tracks on one album. Check that Album preserves their relative levels. |
| GAIN-02 | Require the selected gain type or allow fallback | The strict preference controls use of the other type. | Available | Keep | Supply only track gain while Album is selected and compare both states. |
| GAIN-03 | Set a fallback for material without tags | Untagged is independently adjustable and defaults to −6 dB. | Available | Keep | Compare tagged, untagged and missing-preferred-tag sources. |
| GAIN-04 | Apply a global ReplayGain preamp | The setting is separate from master volume and the EQ preamp. | Available | Keep | Change it while muted, unmute and check the measured level without changing master volume. |
| GAIN-05 | Apply gain with clipping protection | The setting uses a selected peak tag or a conservative default. Other amplification modes need a separate comparison. | Partial | Next | Use a gain that would clip, missing peaks and malformed values. Confirm the actual adjustment displayed. |
| GAIN-06 | Show and apply changes during playback | The player shows the adjustment and applies settings to both active decks. | Available | Keep | Change mode during an overlap. Check the two tracks retain their own tags. |
| GAIN-07 | Analyze tracks for gain and peak values | No loudness scanner is included. | Missing | Next | Analyze known reference tones with an independent reference. Preview results without altering files. |
| GAIN-08 | Analyze an album as one loudness group | Existing album gain is read only. | Missing | Next | Group the right discs and compare a quiet and loud track. Both should receive the group value and their own track values. |
| GAIN-09 | Review results before writing, by album or by batch | No ReplayGain writer. | Missing | Next | Decline a scan, then save an approved subset. Preserve other tags and report read-only or changed files. |
| GAIN-10 | Run analysis from the media selection and after ripping | No analyzer integration. | Missing | Next | Run, pause playback independently, cancel analysis and retain completed decisions. Reuse the same analyzer when ripping is available. |

## Devices and sample format

Winamp used output components such as DirectSound, WaveOut and later WASAPI. Linux tests should name the negotiated sink, channel count and rate. See [Winamp’s Windows guide](https://support.winamp.com/winamp-desktop-player-for-windows) and [5.8 beta changes](https://www.neowin.net/software/winamp-58-build-3660-beta-official/).

| ID | Winamp behavior | LinuxWinamp 0.2.0 | Status | Plan | Acceptance check |
| --- | --- | --- | --- | --- | --- |
| OUT-01 | Play through the system’s default output | autoaudiosink delegates to the available audio system. | Linux | Keep | Verify samples on a private PipeWire or PulseAudio monitor and ensure a missing backend gives a useful error. |
| OUT-02 | Choose an output device | No in-app selector. | Missing | Next | List two private sinks, switch during playback and handle removal with an explicit fallback. Preserve pause, volume and balance. |
| OUT-03 | Request high-resolution playback | There is no user-selectable 24-bit path. Internal float processing does not prove a 24-bit device stream. | Missing | Study | Measure negotiated caps through to a compatible sink and report conversion when the device differs. |
| OUT-04 | Preserve multichannel playback | Audio is explicitly converted to stereo. | Missing | Study | Use labelled 5.1 channels to verify ordering on a capable sink and documented downmix on stereo. |
| OUT-05 | Force mono | Center balance still preserves stereo separation. | Missing | Next | Mix two different channels to identical outputs, test headroom and toggle back while playing. |
| OUT-06 | Control dithering for quantization | Format negotiation handles final conversion without a user setting. | Missing | Later | Check a low-level test signal during bit-depth reduction and leave floating-point paths unchanged. |
| OUT-07 | Tune playback thread priority | GStreamer and the OS choose scheduling. | Missing | Study | Measure underruns under load. Keep default operation unprivileged and avoid a priority control without a tested benefit. |
| OUT-08 | Tune output buffer and latency | No user-facing device buffer control. | Missing | Later | Compare latency and underruns with two supported buffer sizes. Revert cleanly after an invalid choice. |

## Track boundaries, fades and timing

Gapless playback needs a continuous decoded timeline. An overlap is a different transition. The original options also depended on [output and fade settings](https://www.digit.in/news/general/winamp-1287.html). See [Winamp release history](https://winampheritage.com/version-history) and [DirectSound buffering example](https://www.neowin.net/forum/topic/302390-gapless-winamp-output-without-the-use-of-a-plugin/).

| ID | Winamp behavior | LinuxWinamp 0.2.0 | Status | Plan | Acceptance check |
| --- | --- | --- | --- | --- | --- |
| MIX-01 | Crossfade songs | Settings allows 0–12 seconds for sequential local audio with known lengths and sufficient material. Shuffle and repeat-one disable it. | Partial | Next | Measure an overlap, pause both decks, resume, seek near the end and check the handoff does not double-start. |
| MIX-02 | Handle short or unknown tracks | Short incoming clips and unknown lengths skip automatic overlap. | Partial | Next | Try an incoming clip exactly as long as the fade, a missing next file and an outgoing track twice the fade length. |
| MIX-03 | Play gapless album tracks | No explicit continuous handoff path is exposed. | Missing | Next | Split a known continuous signal across two lossless files. Capture the join with fades disabled and measure missing or repeated samples. |
| MIX-04 | Respect encoder delay and padding | Decoder behavior varies by format and plugins. | Missing | Study | Verify a tagged MP3 or AAC split separately from lossless playback. Publish the tested combinations. |
| MIX-05 | Choose different fades for start, pause, skip and stop | Fade out and stop exists. There are no independent event profiles. | Missing | Later | Set different ramps and capture transitions, including a second command during the first fade. |

### Sound checks

Use generated test signals in a private audio session. Capture a monitor of the test sink only. Measure left and right separately at center and at both pan extremes. Check mute, gain, clipping, channel order and fade envelopes on the captured samples.

A silent GStreamer test sink verifies timing and state transitions. A virtual device adds evidence about the audio chain. Physical speaker behavior, Bluetooth latency, HDMI channel mapping and headset hotplug need their own real-device runs.
