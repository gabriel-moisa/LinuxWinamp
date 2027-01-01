# Local portable builds

Run `packaging/portable/build.sh` from an Ubuntu 26.04 x86-64 checkout with apt, curl and squashfs-tools. Use a fresh output directory for each release. The script downloads the dependency closure from the public Ubuntu repositories, checks the AppImage runtime digest, keeps the packages' copyright notices and writes an image and SHA-256 file under `.build/portable/dist`. A changed upstream runtime needs a reviewed digest update. These builds are for local testing pending distribution and signing review.

Use `packaging/portable/flatpak.sh` with the same output directory to export the portable payload using the Flatpak metadata in this folder. Install the Freedesktop 26.08 runtime and use `flatpak --user install .build/portable/dist/*.flatpak` in a clean test account. Run `flatpak run io.github.gabriel_moisa.LinxAmp`. The app uses a private profile. Use the offline backup and restore commands with an archive in Downloads to migrate a trusted profile. Music, Videos and removable media are read-only by default. Grant individual write access in desktop settings for transfers. The exported local bundle does not register a remote for updates.

For the AppImage, keep a stable filename ending in .AppImage. A published matching asset with a GitHub SHA-256 digest enables the install prompt. The previous binary remains beside it. Close the player and rename the retained copy to recover. The digest checks file integrity and does not provide an independent publisher signature.

## Testare locală

Pe Ubuntu 26.04 x86-64 rulează `packaging/portable/build.sh`, apoi `packaging/portable/flatpak.sh`. Rezultatele și sumele SHA-256 apar în `.build/portable/dist`. Pentru Flatpak ai nevoie de Freedesktop 26.08. Profilul e separat. Transferă-l printr-o copie de încredere din Descărcări, cu playerul închis. Muzica, videoclipurile și mediile amovibile sunt accesibile implicit doar pentru citire. Acordă acces de scriere doar directoarelor folosite la transfer.

Pentru AppImage păstrează extensia .AppImage. Actualizarea cere acordul tău și verifică suma SHA-256 din metadatele GitHub. Pentru revenire, închide playerul și redenumește copia anterioară păstrată alături. Pachetele sunt pentru teste locale, fără semnătură de publicare.
