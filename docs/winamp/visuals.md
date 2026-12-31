# Analyzer, oscilloscope, AVS and MilkDrop

[Inventory and delivery order](README.md) · [Shortcut map](shortcuts.md)

## Live styles

In Modern Silver, open **VIDEO/VIS** or press **Ctrl+Shift+K**. Click the style name beside **Random**, right-click the picture or open **View → Visualizations**. The player remembers your selection. **Prev**, **Next** and **Random** stay within the current group, so choose a live style from the menu to leave MilkDrop or AVS.

| Style | What to watch for |
| --- | --- |
| Pulse Ring | Bass hits expand the ring. Midrange bends the inner curves and treble lifts the outer sparks. |
| Afterglow | LED columns rise by frequency. Bright caps fall more slowly than the reflected bars. |
| Silk | Three sets of colored threads follow the lows, mids and highs. |
| Waterfall | Each new spectrum appears at the bottom. Low notes light the left edge, high notes the right. |
| Warp Drive | Bass stretches star trails. Transients brighten the center and treble lights the flares. |
| Neon Peaks | Recent spectra form the ridges of a moving wireframe valley. |
| Aurora | Bass, mids and treble shape the ripples in a field of amber and blue. |
| Spectrum | The 48 analyzer bands run from low to high. |
| Waveform | The oscilloscope traces the decoded audio samples. |

**Full screen** · Press **F11** with the drawer open or click the picture. In a separate window, double-click or press **F** or **F11** to toggle full screen. Use **←** and **→** to switch effects, **R** for random selection and **Esc** to return to a window. Click **Reattach Visualizer** to dock it. The playback position and queue stay with the same player.

**Picture quality** · Press **F11** on the monitor you want to use. To change monitors, press **Esc**, move the detached visualizer and press **F11** again. The picture follows the size and scaling of the display that hosts the visualizer. The player's skin zoom stays unchanged. At 200% scaling, a 3840 × 2160 monitor still gets a 3840 × 2160 frame.

The live graphics support native UHD, DCI 4K, 5K, ultrawide and 8K output. The renderer uses the physical pixel size reported by Qt, including on rotated screens. Spectrum and Waveform draw directly into the window. Animated effects and presets allow up to 8192 × 4320 pixels in total and 16,384 pixels along either edge. Larger surfaces scale proportionally. Soft trails in MilkDrop and AVS use a smaller buffer. Frame rate depends on the CPU, effect and resolution.

Spectrum shows falling peak markers in larger windows when analyzer peaks are enabled. Waveform connects the decoded samples directly. Pausing freezes the animation and its audio history. Resizing a paused preset fits the last frame to the window until playback resumes.

The six new styles and Aurora use the player's post-volume spectrum every 40 ms. They hold the current frame on pause and settle within five silent readings after mute. Changing the small LCD's falloff has no effect on their response. See the [rendering and playback checks](../../test_modern_vis.py).

## Modern Silver in 0.7.0

Choose **View → Visualizations**. Four new examples bring the collection to five MilkDrop presets and eight AVS presets. Each example can be saved as a local file and reopened.

| Preset | What to look for |
| --- | --- |
| MilkDrop · Glass Lanterns | Three translucent hexagons rotate and expand with the bass. |
| MilkDrop · Lissajous | Left and right samples steer a multicolored curve along different axes. |
| AVS · Tidal Grid | A rolling spectrum surface changes its striped background on the beat. |
| AVS · Fireflies | Rings of waveform particles rise through a grainy trail. |

## Modern Silver in 0.4.3

Press **Ctrl+Alt+W → Modern Silver**, play a track, then open **View → Visualizations**. Choose **MilkDrop → Northern Lights** or **AVS → Cobalt Halo**. Right-click the visualizer to change effects. The original nine examples and the additions above run locally in Qt using audio from the player.

- Use **Prev** and **Next** to browse the current group. **Random** switches immediately during playback and then every 15 seconds while the display is active.
- **Detach** opens a separate window. Press **Left** or **Right** there to change presets or **R** to toggle random playback of effects. Double-click to toggle full screen. **Escape** exits full screen. **Dock** returns to the player.
- In the MilkDrop or AVS submenu use **Save…** to export a built-in example and **Open files…** to load a local preset. The file chooser starts in your music folder. LinxAmp remembers up to twelve recent file paths across both formats. **Clear** forgets that format's paths and leaves the files on disk.
- A failed import keeps the current effect and track playing. If the last preset is missing on restart, the first built-in example takes its place.

### File support

These are native interpretations of a subset of the original formats. Timing, detail and blending can differ from Winamp. The player runs no Windows plug-ins and requires no separate rendering package.

**[MilkDrop](https://www.geisswerks.com/hosted/milkdrop2/milkdrop_preset_authoring.html)** · One `[preset00]` section, waveform modes 0–7, feedback, warp, video echo, borders and a bounded set of numeric `per_frame_init`, `per_frame` and `per_pixel` equations. See the [parameter map and functions](../../modern_milk.py). The file limit is 256 KiB.

- Up to four [custom shape and wave](https://www.geisswerks.com/hosted/milkdrop2/milkdrop_preset_authoring.html) slots of each kind are available. An active polygon needs an explicit side count from 3 to 100. It may have up to four instances with center and edge colors, transparency and outlines. Textures and pixel shaders are unsupported.
- An active custom wave needs a declared sample count from 2 to 512. Waveforms use stereo audio or the player's shared spectrum. The renderer supports scaling, smoothing, dots, lines, additive blending and per-point color and position.
- Custom layers have their own numeric init and per-frame assignments. Wave points also support bounded per-point assignments. The renderer limits expression length, nesting and total operations per block. It never executes Python, shader source or loops from a file. The `progress` variable follows rendered playback time during timed random browsing.

**[AVS 0.1 and 0.2](https://github.com/visbot/vis_avs/tree/main/avs/vis_avs)** · Flat chains of 23 [built-in components](../../modern_avs.py) plus comments. Effects include Simple, Oscilloscope Star, Fadeout, Blitter Feedback, On Beat Clear, Blur, Bass Spin, Rotating Blitter, Rotating Stars, Oscilloscope Rings, Dot Grid, Clear Screen, Mirror, Starfield, Mosaic, Invert, Timescope, Set Render Mode and Fast Brightness. The additional numeric records are [Dot Plane](https://github.com/visbot/vis_avs/blob/main/avs/vis_avs/r_dotpln.cpp), [Dot Fountain](https://github.com/visbot/vis_avs/blob/main/avs/vis_avs/r_dotfnt.cpp), [Interleave](https://github.com/visbot/vis_avs/blob/main/avs/vis_avs/r_interleave.cpp) and [Grain](https://github.com/visbot/vis_avs/blob/main/avs/vis_avs/r_grain.cpp). The parser limits files to 1 MiB and 32 records. Scripts, SuperScope, nested lists and external components are unsupported.

Use the [round-trip tests](../../test_modern_presets.py), [AVS fixtures](../../test_modern_avs.py) and [custom layer checks](../../test_preset_layers.py) to check compatibility. The inventory tables below retain the original **0.2.0** baseline.

Check the Linux side in [`widgets.py`](../../widgets.py), [`classic_panels.py`](../../classic_panels.py), [`media.py`](../../media.py), [`linxamp.py`](../../linxamp.py), [`skin_render.py`](../../skin_render.py).

## Built-in visualization

Use a steady test tone, silence, a level step and a frequency sweep. Verify the input data and visible response independently. See [Winamp’s Windows guide](https://support.winamp.com/winamp-desktop-player-for-windows) and [Winamp 5 key reference](https://www.mywinamp.com/winamp-5-shortcuts-hotkeys/).

| ID | Winamp behavior | LinuxWinamp 0.2.0 | Status | Plan | Acceptance check |
| --- | --- | --- | --- | --- | --- |
| VIS-01 | Show a spectrum analyzer | The player analyzes post-master signal, with 48 display bins and a compact Classic rendering. | Available | Keep | Check a known dominant frequency and silence after mute. Repeat at a second sample rate. |
| VIS-02 | Show an oscilloscope | Click toggles between spectrum and a waveform. | Available | Keep | Compare the rendered waveform to a calibration signal. Check that long buffers do not accumulate. |
| VIS-03 | Turn visualization off | Analysis stops when hidden or shaded. There is no manual Off option while visible. | Partial | Next | Select Off, verify the analysis work stops and restore the old choice after restart. |
| VIS-04 | Change visualization refresh rate | The processing interval is fixed at 40 ms. | Partial | Later | Change rate without changing pitch or playback position and measure CPU when minimized. |
| VIS-05 | Choose normal, fire or line colors | The current style depends on the theme or skin palette. | Partial | Later | Preview each mode with an identical input and restore the chosen style. |
| VIS-06 | Show analyzer peaks | No independent peak markers. | Missing | Later | Apply a sudden drop and check that peaks linger independently of the bars. |
| VIS-07 | Choose narrow or wide bands | The number of bars depends on the renderer. | Partial | Later | Change width at both 100% and 200% without losing a frequency range. |
| VIS-08 | Adjust bar descent and peak descent independently | A fixed decay is used for bars. | Partial | Later | Compare the time needed to return to baseline at two frame rates and two decay settings. |
| VIS-09 | Draw the scope as dots, lines or solid fill | A line display is implemented. | Partial | Later | Switch styles without losing the source or showing an old waveform. |

## Visualization host

Prefer a native renderer for initial full-screen mode. Plugin management is covered under [extensions](extensions.md). See [Winamp’s Windows guide](https://support.winamp.com/winamp-desktop-player-for-windows) and [Winamp 5 key reference](https://www.mywinamp.com/winamp-5-shortcuts-hotkeys/).

| ID | Winamp behavior | LinuxWinamp 0.2.0 | Status | Plan | Acceptance check |
| --- | --- | --- | --- | --- | --- |
| VIZ-01 | Start or stop a separate visualization | Only the embedded display exists. | Missing | Next | Open a resizable view, close it while audio plays and verify that no extra decoder starts. |
| VIZ-02 | Switch a visualization to fullscreen | The current fullscreen action applies to video. | Missing | Next | Enter from the visualization, restore on Escape, and leave the video window state unchanged. |
| VIZ-03 | Choose and configure a visualization module | There is no module selector. | Missing | Later | Show installed capabilities, select a module and return to the built-in display after a renderer failure. |
| VIZ-04 | Switch visual presets manually or at random | No external preset browser. | Missing | Later | Load two permitted local examples, step back and forward, randomize and recover from an invalid preset. |
| VIZ-05 | Start with playback and suppress redundant built-in work | Hidden windows already reduce visualization work. No external host exists. | Missing | Later | Enable automatic start and verify exactly one active analyzer when the replacement is visible. |
| VIZ-06 | Configure renderer priority and quality | No per-module performance settings. | Missing | Study | Measure frame drops, memory and audio continuity on software and GPU paths before exposing controls. |

## Advanced Visualization Studio

AVS is an effect editor as well as a renderer. Windows-specific add-ons require separate evaluation. See [AVS editor overview](https://acko.net/blog/avs/) and [AVS documentation](https://1014.org/code/nullsoft/avs/).

| ID | Winamp behavior | LinuxWinamp 0.2.0 | Status | Plan | Acceptance check |
| --- | --- | --- | --- | --- | --- |
| AVS-01 | Load and render AVS presets | No AVS engine is included. | Missing | Study | Identify supported effects before playback. Report unavailable components without executing external binaries. |
| AVS-02 | Compose and reorder a chain of effects | No component editor. | Missing | Study | Create a simple original chain, reorder two effects, toggle one and verify the live preview. |
| AVS-03 | Use scripted and beat-responsive components | Audio samples exist. A preset expression runtime does not. | Missing | Study | Test deterministic responses to signal pulses and bound processing time and memory. |
| AVS-04 | Edit, save and replay a preset in real time | No AVS authoring interface. | Missing | Study | Round-trip an original sample preset and verify the previous working version survives a failed save. |
| AVS-05 | Use third-party AVS effect plugins | The player has no Windows plugin loader. | Missing | Archive | Explain missing effects by name and keep the player usable. |

## MilkDrop 2

The original manual describes preset navigation, editing, graphics and live input. Compatibility should specify a preset version and renderer. Distribution of any presets requires separately cleared material. See [MilkDrop 2 manual](https://www.geisswerks.com/hosted/milkdrop2/milkdrop.html) and [MilkDrop preset authoring](https://milkdrop.org/resources/preset-authoring).

| ID | Winamp behavior | LinuxWinamp 0.2.0 | Status | Plan | Acceptance check |
| --- | --- | --- | --- | --- | --- |
| MILK-01 | Load local MilkDrop presets | No .milk loader or shader runtime. | Missing | Study | Evaluate an existing Linux renderer against small, permitted test presets. Publish supported and missing constructs. |
| MILK-02 | Navigate, blend and hard-cut between presets | No transitions between external presets. | Missing | Study | Test previous, next, direct selection, sequential and random modes, with timing independent of song position. |
| MILK-03 | Rate or lock a preset | No visualization-specific rating state. | Missing | Study | Confirm a locked preset persists across track changes and ratings affect preset choice only. |
| MILK-04 | Edit per-frame and per-vertex expressions | No preset authoring runtime. | Missing | Study | Use bounded, deterministic expressions and report unsupported variables without freezing audio. |
| MILK-05 | Edit shapes, waves and pixel shaders | No graphics editor for these elements. | Missing | Study | Preview one original shape and wave. Handle shader compilation failure without closing the player. |
| MILK-06 | Combine presets and lock individual shaders | No composite preset support. | Missing | Study | Preserve a chosen layer while changing others. Save a distinct local copy. |
| MILK-07 | Display title, time, playlist, preset details and frame rate | The player supplies some metadata outside the visualizer. | Missing | Study | Toggle each overlay and confirm keyboard commands reach only the focused surface. |
| MILK-08 | Display custom text or sprites | No visualization overlay resources. | Missing | Study | Render a small local example, bound image sizes and escape text as content. |
| MILK-09 | Configure window, fullscreen and desktop rendering | No desktop visualization mode. | Missing | Study | Verify monitor selection, resolution changes, pause, power use and safe restoration on exit. |
| MILK-10 | Drive effects from line input | No capture path is active. | Missing | Study | Only activate on explicit input selection. Verify device release when stopped. |

### Proposed delivery sequence

1. Reuse the current spectrum and waveform data in an explicitly opened second view. Keep the existing guarantee that normal playback never spawns a visualization window by itself.
2. Add fullscreen, Escape, focus handling and a visible Off option. Test hide, suspend, device change, video playback and a detached Classic EQ.
3. Evaluate AVS and MilkDrop independently with original fixtures. Record formats, supported effects, GPU requirements, failure containment and licensing before committing to a compatibility label.
