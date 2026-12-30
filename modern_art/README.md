# Winamp Modern graphics

The PNG sheets here come from [Winamp Modern++ by WACUP](https://github.com/WACUP/Winamp-Modern-Skin/tree/14771ed2fa4960055a478f924d0a22d74dd966a8). The skin credits Sven Kistner, Eris Lund and mirzi. See the [upstream MIT license](LICENSE).

The directory structure matches the upstream artwork. Filenames are lowercase for consistent lookups on Linux. LinuxWinamp draws the controls with Qt. It does not execute external skin scripts.

[Modern controls](../modern_controls.py), Classic smoothing and the standard player share [text and icon rendering](../ui_graphics.py) and the [SVG icon set](../icons/), including the bundled [Lucide icons](../icons/LICENSE). Qt paints the button rims, symbols and seven-segment clock at the effective display scale. The button colors use the preset groups `ButtonsHover`, `ButtonsHover2`, `ButtonGlow` and `ButtonsActive`. The slider grips, filled rails and EQ adjustment marks use the preset’s `ProgressBar` group or the selected custom accent. The two background slices in `shade/buttons2.png` use `Backgrounds` so they match the housing.

The 93 PNG files retain their upstream image data. The `sheets` and `profiles` entries in `colors.json` contain the drawing groups and 66 non-default gamma sets from [the color presets](https://github.com/WACUP/Winamp-Modern-Skin/blob/14771ed2fa4960055a478f924d0a22d74dd966a8/xml/color-presets.xml). Each adjustment stores the grayscale mode, boost mode and the three channel offsets in upstream order. Neutral adjustments are omitted. The name **Copper (Modern)** distinguishes the upstream preset from the existing LinuxWinamp **Copper** palette.

[modern_art.py](../modern_art.py) selects the group for each source rectangle, including overlays that share a sheet with a background. The Qt drawing code uses the default images directly when no adjustments are active. The Debian package installs the source license with the sheets and includes it in the package copyright notice.
