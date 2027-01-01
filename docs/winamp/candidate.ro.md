# LinxAmp 1.0.0 pe ramura `main`

[Versiunea stabilă disponibilă pentru descărcare](https://github.com/gabriel-moisa/LinxAmp/releases/latest) este 0.7.1. Pachetele 1.0.0 sunt pentru verificări locale. Pentru actualizare, copii de siguranță și revenire consultă [întreținerea](../../README.ro.md). Pentru instalarea portabilă vezi [AppImage și Flatpak](../../packaging/portable/README.md).

Folosește meniurile de redare și video pentru efecte, bucla A–B, subtitrări și imagine în imagine. Comenzile avansate din secțiunile Bibliotecă, Radio și rețea, Dispozitive și CD se rulează în terminal.

## Redare

În meniul de redare, deschide **DSP · A–B**. Secțiunea **DSP · EQ 31** include rata, formatul PCM, egalizatorul cu 31 de benzi, un filtru parametric cu frecvență, Q și câștig, viteza, înălțimea în semitonuri, lățimea stereo, reverberația, compresorul și limitatorul. Poți activa tranziția la putere constantă, reluarea fișierelor locale și alegerea presetului după gen. Activează egalizatorul principal pentru preseturi. Modificările DSP se aplică la următorul flux.

În timpul redării locale alege A, apoi B după cel puțin un sfert de secundă. Dezactivează A–B ca să reiei redarea normală. La temporizator, zero anulează oprirea. Pentru redare continuă folosește fișiere locale cu aceeași rată, fără amestecare, repetarea unei singure piese sau suprapunere. MP3, AAC, M4A, Ogg și Opus pot păstra tăcerea introdusă la codare.

Pentru afișare sincronizată salvează fișiere UTF-8 cu același nume ca piesa și extensia .lrc sau .cue. Alege LRC pentru versuri și CUE pentru salt la un capitol al fișierului curent.

**Redu întâi volumul fizic.** Pentru WAV PCM direct folosește `linxamp --direct-pcm hw:0,0 FIȘIER.wav`, cu adresa ALSA corectă și alsa-utils instalat. Redarea ocolește volumul playerului și efectele. Verifică semnalul pe echipamentul tău.

## Aspect și video

În Culori, comenzile JSON exportă și importă paletele, modul temei și aranjarea panourilor. Arhiva skinului rămâne separată. În meniul vizualizatorului Modern poți edita un preset MilkDrop și îl poți salva ca fișier nou. OpenGL desenează în fereastra detașată. Dacă ai mai multe monitoare poți alege ecranul. Componentele incompatibile și scripturile din skinuri rămân dezactivate.

În meniul video, A/V reglează sincronizarea, luminozitatea, contrastul, saturația, mărirea, decuparea verticală și rotirea. GStreamer alege implicit decodorul. Opțiunea software se aplică fluxurilor obișnuite playbin. PiP deschide o fereastră mică deasupra celorlalte. Fișierele ASS și SSA afișează dialogul sincronizat fără stiluri sau fonturi încorporate.

## Bibliotecă

```sh
linxamp --library-tools analyze *.flac
linxamp --library-tools duplicates *.flac
linxamp --library-tools dj *.flac --bpm 115 --genre rock --prefer-rated --limit 30 --output mix.m3u8
linxamp --library-tools organize *.flac --output "$HOME/Organizat"
```

Analiza estimează tempoul și tonalitatea din primele două minute. Duplicatele se grupează după amprenta Chromaprint identică pentru piese de cel puțin zece secunde. FFmpeg trebuie să includă Chromaprint. DJ ordonează după apropierea de tempoul dorit și opțional după evaluări, alternând artiștii când este posibil. Organizarea copiază piesele în directoare artist/album și păstrează originalele.

Identificarea cu `linxamp --library-tools identify FIȘIER` trimite durata și amprenta către [AcoustID](https://acoustid.org/webservice), cu cheia ACOUSTID_CLIENT. Rezultatele MusicBrainz sunt sugestii. Pentru o copertă permisă folosește `linxamp --library-tools cover UUID_LANSARE --output cover.jpg`.

Raportarea ascultărilor este opțională. Înainte de lansare setează LINXAMP_SCROBBLE la listenbrainz, lastfm sau ambele separate prin virgulă. Folosește LISTENBRAINZ_TOKEN sau LASTFM_API_KEY, LASTFM_SECRET și LASTFM_SESSION. Păstrează aceste valori private. La înregistrarea unei ascultări locale se trimit artistul, titlul, ora aproximativă și, pentru ListenBrainz, albumul disponibil. Elimină variabila și repornește pentru dezactivare.

## Radio și rețea

```sh
linxamp --network stations --country RO --language romanian --genre rock --output radio.m3u8
linxamp --network remote
linxamp --network record --source "$URL_AUTORIZAT" --seconds 600 --authorized --output clip.opus
linxamp --network timeshift --source "$URL_AUTORIZAT" --seconds 3600 --window 600 --authorized --output buffer
```

Catalogul Radio Browser afișează și adresele siglelor. Salvează o siglă permisă cu `linxamp --network logo --source URL_HTTPS --output post.png`. Pentru ultimul minut de segmente încheiate rulează `linxamp --network rewind --source buffer --seconds 60 --output replay.opus`, apoi deschide replay.opus în player. Istoricul ICY respectă opțiunea de memorare a fluxurilor și este dezactivat dacă istoricul expiră. Telecomanda ascultă numai pe 127.0.0.1. Deschide adresa afișată și introdu codul temporar. Pe telefon folosește un tunel criptat de încredere către portul local. Oprește cu Ctrl+C.

Înregistrează doar cu drept de înregistrare. Pentru programare adaugă `--at 2027-03-15T20:00:00` cu propria dată viitoare și lasă comanda pornită. Timeshift produce o listă HLS cu segmente rotative. Pentru pauză și derulare deschide lista cu un client HLS/DVR. Segmentele expirate dispar. Derularea fișierelor HLS locale în player depinde de GStreamer.

Pentru o bibliotecă autorizată folosește `linxamp --network jellyfin --source "$SERVER_HTTPS" --search TEXT` cu JELLYFIN_TOKEN. Pentru subsonic sau navidrome folosește SUBSONIC_USER și SUBSONIC_PASSWORD. În loc de căutare poți salva o piesă cu `--track ID --output FIȘIER`. Pentru o adresă media autorizată accesibilă receptorului folosește `--network cast --device NUME --source URL` cu PyChromecast sau `--network dlna --device URL_DESCRIERE --source URL` cu upnpclient.

## Dispozitive și CD

```sh
linxamp --device sync /cale/director1 /cale/director2
linxamp --device transfer *.flac --format mp3 --output /cale/dispozitiv
linxamp --device mtp FIȘIER 'mtp://DISPOZITIV/Storage/Music/FIȘIER'
linxamp --device cd-info
linxamp --device cd-play --track 1
linxamp --device rip --track 1 --format flac --output track01.flac
linxamp --device burn *.wav
```

Sync compară fișierele audio din cele două directoare, fără subdirectoare. Transfer convertește temporar. MTP folosește GIO, o cale locală și un URI de dispozitiv, în oricare ordine. Adaugă `--apply` pentru copiere. Fișierele existente sunt păstrate.

Informațiile discului cer cd-info din libcdio-utils. Redarea și extragerea cer gst-launch-1.0 și cdparanoiasrc. Pentru altă unitate setează `--drive /dev/sr1`. Burn pregătește piesele și verifică durata. **Adăugarea opțiunii --apply scrie pe disc cu wodim.** Verifică înainte capacitatea și dreptul de copiere.

## Plan propus

La commitul `9b02d38` au trecut 945 de teste unitare și șapte scenarii scurte de redare. Verificările au inclus MPRIS, PipeWire, pictograma din panou și actualizarea de la 0.7.1 cu DEB și pacman. KDE Plasma pe X11 și Wayland și Xfce au fost testate în sesiuni izolate. Testul de 24 de ore a fost oprit înainte de final. Mai rămân verificări pe dispozitive fizice și cu servicii externe autentificate.

Versiunile de mai jos sunt orientative.

| Versiune | Ce mai avem de făcut |
| --- | --- |
| 1.0.1 | Verificarea semnăturilor la actualizare, depozit Flatpak, recuperare automată, revizuirea celor 12 traduceri, teste pe mai multe desktopuri și raportarea erorilor cu acordul utilizatorului. |
| 1.1.0 | Comenzi grafice pentru identificarea pieselor, coperte, duplicate, organizare, BPM, tonalitate, Auto DJ, Last.fm, ListenBrainz și extensii. |
| 1.2.0 | Integrarea în player a catalogului radio, înregistrărilor programate, derulării înapoi, Jellyfin, Navidrome, Subsonic, Chromecast și DLNA. Asociere mai simplă cu telefonul. |
| 1.3.0 | Configurare grafică pentru ieșirea directă, DSP în timp real, normalizare LUFS, calibrare și preseturi pe dispozitiv. Îmbunătățirea redării fără pauze. |
| 1.4.0 | Detectarea dispozitivelor și interfață pentru sincronizare bidirecțională, conversie în lot, identificarea, extragerea și inscripționarea CD-urilor. |
| 1.5.0 | Previzualizare extinsă pentru skinuri, editor de teme, îmbunătățiri MilkDrop și AVS, subtitrări ASS/SSA cu stiluri și bare de instrumente configurabile. |

Pentru distribuție rămân de decis licența codului propriu și publicarea pe GitHub Releases, AUR și Flathub. Planul include și pachete RPM și automatizarea construirii pachetelor.
