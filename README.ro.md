# LinxAmp

**Versiune de test 1.0.0 pe `main`** · [Funcții și comenzi](docs/winamp/candidate.ro.md) · [API pentru extensii Linux](docs/winamp/plugins.md) · [Pachete portabile](packaging/portable/README.md)

[Pachetele stabile](https://github.com/gabriel-moisa/LinxAmp/releases/latest) sunt încă la **0.7.1**. Dacă instalezi din ramura `main`, primești versiunea de test 1.0.0. Vezi [rezultatele testelor și planul propus](docs/winamp/candidate.ro.md#plan-propus).

**Construit cu OpenAI Codex** · [Manual complet în engleză](README.md) · [Funcțiile Winamp și planul de implementare (în engleză)](https://github.com/gabriel-moisa/LinxAmp/blob/main/docs/winamp/README.md)

LinxAmp redă muzică, video și radio online pe Linux. Poți folosi o singură fereastră sau poți așeza separat playerul, egalizatorul, playlistul și biblioteca, la fel ca în Winamp Classic.

[@gabriel-moisa](https://github.com/gabriel-moisa) a dezvoltat proiectul cu OpenAI Codex. Codex a contribuit la implementare, la scrierea și rularea testelor, la crearea pachetului Debian și la documentație. Aplicația folosește PyQt6, GStreamer și FFmpeg. Pentru redare nu ai nevoie de cont OpenAI sau de cheie API.

**[LinxAmp 0.7.1](https://github.com/gabriel-moisa/LinxAmp/releases/tag/v0.7.1)** · Poți activa verificarea versiunilor stabile la pornire și alegi când instalezi o actualizare. LinxAmp reface și pictogramele lipsă pe KDE Plasma și Xfce. [Cum funcționează actualizarea](#actualizare).

**[LinxAmp 0.7.0](https://github.com/gabriel-moisa/LinxAmp/releases/tag/v0.7.0)** · Lipește o fereastră la stânga sau la dreapta alteia. Marginile de sus se aliniază automat dacă diferența este de **cel mult 10% din înălțimea ferestrei de referință**. Ține apăsat **Ctrl** pentru a păstra decalajul.

* Apasă **Ctrl+P** pentru [redare fără pauze între piese WAV și FLAC, ieșire mono și reglarea memoriei tampon](docs/winamp/sound.md#070-playback-controls), [scurtături globale și acțiuni în managerul de fișiere](docs/winamp/desktop.md#070-desktop-controls) și [opțiuni video](docs/winamp/video.md#070-video-controls).
* În meniul bibliotecii, alege **Răsfoiește coperțile albumelor** pentru a căuta după artist, album sau codec. În **Preferințele bibliotecii** poți [previzualiza titlurile și păstra căutările](docs/winamp/library.md#070-album-browser).
* În Modern Silver, deschide meniul de redare pentru [podcasturi](docs/winamp/online.md#subscribe-and-listen-in-linxamp) și [copierea playlisturilor pe dispozitive portabile](docs/winamp/devices.md#safe-first-sync). Încearcă și [aranjamentul Bento](docs/winamp/modern-silver.md#bento-layout) și [cele patru vizualizări noi](docs/winamp/visuals.md#modern-silver-in-070).

**[LinxAmp 0.6.0](https://github.com/gabriel-moisa/LinxAmp/releases/tag/v0.6.0)** · LinuxWinamp se numește acum LinxAmp. Îl poți porni cu `linxamp`. La [actualizare](#actualizare) îți păstrezi biblioteca, playlisturile, skinurile, aranjamentul ferestrelor și asocierile de fișiere.

Pornește o piesă în [Modern Silver](#ferestre-skinuri-și-culori), apasă **Ctrl+Shift+K** și dă clic pe numele stilului de lângă **Random**. Încearcă cele șase [vizualizări noi](docs/winamp/visuals.md#live-styles) care reacționează la muzică, printre care **Pulse Ring** și **Neon Peaks**. Cu **F11** vezi imaginea la rezoluția ecranului, inclusiv 4K UHD, ultrawide și 8K. Schimbă efectul cu **←** și **→**. Apasă **Esc** ca să revii la fereastră, apoi folosește butonul de reatașare ca să readuci vizualizarea în player. Vezi și [comenzile din panou](#pictograma-din-panou) pentru KDE Plasma, Xfce și GNOME.

În Modern Silver, când treci cu mouse-ul peste o comandă, aceasta se luminează în culoarea temei. Încearcă **AUTO**, o bandă de frecvență, meniurile și playlistul. Indicatoarele egalizatorului arată în continuare ce funcții sunt active.

Pe un profil nou, playerul pornește cu Modern Silver, tema de culori **Good Ol' Winamp** și scara automată. Pentru interfața obișnuită, cu o singură fereastră, alege **Ctrl+Alt+W → LinxAmp**.

![LinxAmp 0.6.0 cu skinul Modern Silver](docs/winamp/linxamp-0.6.0.png)

<details>
<summary>Versiuni anterioare LinuxWinamp</summary>

**Noutăți în [0.5.2](https://github.com/gabriel-moisa/LinxAmp/releases/tag/v0.5.2)** · Modern Silver a devenit skinul implicit pentru profilurile noi. Profilurile existente și-au păstrat skinul, culorile și scara.

Modern Silver păstrează aspectul inițial al egalizatorului, cu glisoare mai clare și afișarea valorilor în dB. Glisoarele pentru derulare și volum preiau culorile temei alese, inclusiv în modul compact. Poți [salva cereri](#cereri-și-editarea-playlistului) și [verifica playlisturi înainte de import](#playlisturi-și-radio).

**Noutăți în [0.5.1](https://github.com/gabriel-moisa/LinxAmp/releases/tag/v0.5.1)** · Reglează o bandă a [egalizatorului](#presetările-egalizatorului) cu rotița mouse-ului sau ține apăsat **Shift** pentru pași de 0,1 dB. Modern Silver afișează valoarea în dB și presetarea activă. Când lipești panourile unul deasupra altuia, ele se centrează automat în limita unei abateri de 10%.

**Noutăți în [0.5.0](https://github.com/gabriel-moisa/LinxAmp/releases/tag/v0.5.0)** · Poți edita etichete și coperte, converti fișiere și analiza nivelul sonor cu ReplayGain pentru mai multe piese deodată. Poți schimba ieșirea audio în timpul redării. Modern Silver are butoane mai clare și un cursor portocaliu pentru derulare. Acum poți instala și [pachetul pentru Arch Linux și CachyOS](#instalare-pe-arch-linux-și-cachyos).

**Noutăți în [0.4.5](https://github.com/gabriel-moisa/LinxAmp/releases/tag/v0.4.5)** · În [Modern Silver](docs/winamp/modern-silver.md#other-checks), textul e mai clar la scară fracționară, iar marginea de jos din jurul butonului CONFIG preia culorile temei. La prima pornire, fereastra [Asocieri de fișiere](#asocieri-de-fișiere) îți propune 11 formate audio uzuale. Aplicațiile implicite se schimbă doar când apeși **Setează ca implicită**. Dacă ai văzut fereastra în 0.4.4, folosește **Ctrl+P → Asocieri de fișiere → Alege tipurile de fișiere… → Audio uzual**.

**Noutăți în 0.4.3** · Modern Silver include nouă [vizualizări MilkDrop și AVS](docs/winamp/visuals.md#modern-silver-in-043). Dă clic pe coperta din bibliotecă pentru a o mări sau clic dreapta pe analizor pentru a regla indicatoarele.

![LinuxWinamp 0.4.3 Modern Silver cu Northern Lights, egalizator și bibliotecă demonstrativă](docs/winamp/linuxwinamp-0.4.3.png)

**Noutăți în 0.4.2** · Apasă **Ctrl+Alt+W** și alege **Modern Silver**. Skinul are meniuri, egalizator și bibliotecă cu navigare laterală. Nu trebuie să descarci o arhivă separată.

**Noutăți în 0.4.1** · Poți previzualiza skinuri Classic și gestiona copiile importate. Cu **Alt+W** ascunzi doar playerul și lași celelalte ferestre deschise. Am îmbunătățit afișarea titlurilor lungi, a butoanelor și a ramelor pentru Bibliotecă și Thinger. Pentru piesele Apple Lossless fără bitrate declarat, playerul poate calcula media în kbps din datele audio.

**Noutăți în 0.4.0** · Poți [solicita piese](#cereri-și-editarea-playlistului) fără să schimbi ordinea listei. Poți edita o singură intrare, verifica duplicatele și fișierele lipsă, reîncărca metadatele și sorta după titlu, fișier sau dosar.

**Noutăți în 0.3.2** · Poți alege ordinea skinurilor Classic în meniu. Pe skinul argintiu, butoanele din bara de titlu au acum spațiu până la colțurile rotunjite. Butonul de alipire lasă titlul vizibil în playlistul compact. Playerul recunoaște mai multe variante de afișaj, glisoare și culori din skinurile vechi. Când reimporți un playlist radio, numele noi ale posturilor se actualizează și în copiile gestionate din `~/Music`.

**Noutăți în 0.3.1** · Poți alege dintre [50 de presetări pentru egalizator](#presetările-egalizatorului) în ambele interfețe. O săgeată discretă marchează locul alipirii, iar egalizatorul reapare imediat în XWayland. Pentru muzică și playlisturi, folderul implicit este `~/Music`.

**Noutăți în 0.3.0** · Poți acorda stele pieselor, poți filtra biblioteca după gen, artist și album și poți salva filtre dinamice. Egalizatorul și celelalte module pot păstra o scară proprie. Cu **Shift+↑** și **Shift+↓** extinzi sau restrângi selecția din playlist.

</details>

Pentru un profil separat, folosește `linxamp --preview` după instalare sau `./linxamp.py --preview` din surse. [Ghidul în engleză](https://github.com/gabriel-moisa/LinxAmp/blob/main/docs/winamp/window-preview.md) descrie comenzile pentru ferestre și pictograma din panou. Înainte de actualizare, închide playerul cu **Ctrl+Q** și păstrează o copie a profilului dacă vrei să revii la o versiune anterioară.

## Instalare pe Ubuntu și Xubuntu

Salvează [pachetul LinxAmp 0.7.1](https://github.com/gabriel-moisa/LinxAmp/releases/download/v0.7.1/linxamp_0.7.1_all.deb) și [suma de control SHA-256](https://github.com/gabriel-moisa/LinxAmp/releases/download/v0.7.1/linxamp_0.7.1_all.deb.sha256) în același folder. Pe Ubuntu sau Xubuntu 24.04 ori 26.04, rulează comenzile următoare în acel folder.

```sh
sha256sum -c linxamp_0.7.1_all.deb.sha256 &&
    sudo apt install ./linxamp_0.7.1_all.deb
```

Dacă preferi să generezi pachetul din surse, rulează mai întâi comenzile de mai jos, apoi verifică și instalează pachetul ca mai sus.

```sh
sudo apt install git python3 dpkg desktop-file-utils
git clone https://github.com/gabriel-moisa/LinxAmp.git
cd LinxAmp
./packaging/build-deb.sh
cd .build/release
```

Pornește **LinxAmp** din meniul de aplicații sau rulează `/usr/bin/linxamp`. În bară îl recunoști după [pictograma cu fulger](linxamp.svg). Pentru dezinstalare folosește `sudo apt remove linxamp`. Profilul tău rămâne în directorul personal.

### Asocieri de fișiere

După instalare, fereastra **Asocieri de fișiere** apare o singură dată pentru fiecare profil și arată aplicația curentă pentru fiecare format. Primele 11 rânduri audio, de la MP3 la APE, sunt bifate. Playlisturile și fișierele video rămân nebifate. Dacă ai văzut deja fereastra în 0.4.4, ea nu mai apare automat după actualizare.

* Dă clic pe căsuță sau pe numele unui format ori al unei grupe pentru a schimba selecția. Săgeata extinde sau restrânge grupa.
* Apasă **Setează ca implicită** pentru a folosi LinxAmp la deschiderea formatelor bifate. Schimbarea se aplică doar contului tău. Dacă apeși **Omite**, **Esc** sau închizi fereastra, aplicațiile implicite rămân neschimbate.
* Când revii din **Setări (Ctrl+P) → Asocieri de fișiere → Alege tipurile de fișiere…**, toate căsuțele sunt nebifate. Butonul **Audio uzual** înlocuiește selecția cu cele 11 propuneri inițiale. Debifarea unei căsuțe păstrează asocierea existentă.

Unele extensii, precum M3U și M3U8, au un tip comun în Linux. La dublu clic, fișierul se redă imediat, cu excepția cazului în care ai activat **Adaugă în coadă la dublu clic**. Pentru a reveni la alt player, schimbă aplicația implicită din managerul de fișiere. LinxAmp îți respectă alegerea la următoarele porniri.

## Instalare pe Arch Linux și CachyOS

Salvează [pachetul pentru pacman](https://github.com/gabriel-moisa/LinxAmp/releases/download/v0.7.1/linxamp-0.7.1-1-any.pkg.tar.zst) și [suma de control SHA-256](https://github.com/gabriel-moisa/LinxAmp/releases/download/v0.7.1/linxamp-0.7.1-1-any.pkg.tar.zst.sha256) în același folder. Rulează comenzile de mai jos în acel folder și verifică lista de modificări înainte să confirmi instalarea.

```sh
sha256sum -c linxamp-0.7.1-1-any.pkg.tar.zst.sha256 &&
    sudo pacman -U ./linxamp-0.7.1-1-any.pkg.tar.zst
```

## Instalare pentru utilizatorul curent

Pentru instalarea din surse ai nevoie de Git, Python 3.11 sau mai nou și Qt 6.4 sau mai nou. Scriptul identifică dependențele prin APT, DNF, Pacman și Zypper. Disponibilitatea codecurilor depinde de distribuție.

Pe **CachyOS** și Arch Linux poți folosi instalarea din surse sau poți [construi un pachet local pentru pacman](packaging/arch/README.md) cu `./packaging/arch/build.sh`. Pentru openSUSE Tumbleweed, scriptul de instalare folosește Zypper. Recunoaște direct și EndeavourOS, Manjaro, Garuda, Linux Mint, Pop!_OS, Zorin OS și KDE neon. Folosește depozitele configurate pe sistemul tău. Pe sistemele imuabile verifică întâi dependențele cu `./install.sh --check-core`.

```sh
git clone https://github.com/gabriel-moisa/LinxAmp.git
cd LinxAmp
./install.sh --dry-run
./install.sh
./install.sh --check
```

Prima rulare cu `--dry-run` afișează ce pachete lipsesc. Verifică lista înainte de instalare. Păstrează folderul proiectului, fiindcă scurtătura pornește aplicația de acolo. Dacă îl muți, rulează din nou `./install.sh`. Ambele metode de instalare folosesc același profil.

### Cum verifici versiunea care pornește

Începând cu 0.1.2, apasă **F1** ca să vezi versiunea care rulează, versiunea Qt și interfața grafică folosită. Ține cursorul peste versiune pentru calea programului. În terminal, `linxamp --version` arată copia pe care o va porni comanda. Atât `--version` cât și `--help` funcționează fără interfață grafică.

Din versiunea 0.1.3 poți rula `linxamp --status` fără să aduci fereastra în prim-plan. **Invoked** indică versiunea și calea comenzii lansate. **Running** arată playerul care deține sesiunea D-Bus. Un player mai vechi nu poate raporta versiunea exactă. Dacă ai o comandă mai veche în terminal, rulează `./install.sh --status` din sursele actualizate.

Dacă ai instalat și din surse, și din pachetul Debian, rulează comenzile de mai jos din folderul proiectului, fără `sudo`.

| Comandă | Ce face |
| --- | --- |
| `./install.sh --status` | Verifică sursele, comanda din terminal, intrarea din meniu și versiunea instalată prin APT, Pacman sau RPM. |
| `./install.sh --use-system` | Activează intrarea din meniul sistemului și redirecționează scurtăturile create de proiect către `/usr/bin/linxamp`. |
| `./install.sh --no-deps` | Revine la lansarea din surse fără să instaleze pachete. |

Trecerea la pachetul de sistem elimină doar intrarea locală de meniu generată de acest proiect. Dacă detectează o intrare personalizată sau o altă comandă principală, operația se oprește. Muzica continuă să ruleze. Când vrei să folosești copia aleasă, închide complet playerul din meniu și pornește-l din nou.

Dacă dezinstalezi pachetul și comanda nu mai pornește, rulează `./install.sh --status` din folderul surselor. Mesajul **Broken link** identifică o scurtătură rămasă fără destinație. Rulează `./install.sh --no-deps` pentru a reveni la surse sau `./install.sh` dacă lipsesc și dependențele. Ambele metode păstrează o intrare personalizată din meniu. Dacă ai mutat folderul proiectului, instalatorul recunoaște calea veche atunci când aceasta a dispărut, iar scurtătura și intrarea de meniu indicau aceeași copie.

## Actualizare

**Verificarea la pornire** este opțională. La prima întrebare poți alege **Activează verificarea** sau **Nu, mulțumesc**. Schimbă alegerea oricând din **Ctrl+P → Verifică actualizările la pornire**. După activare, LinxAmp caută în fundal cea mai recentă versiune stabilă de pe GitHub la fiecare pornire. Fără conexiune, playerul continuă normal.

Pentru instalarea din depozitul oficial Git, pe ramura `main` care urmărește `origin/main`, alege **Instalează** pentru versiunea afișată sau **Mai târziu** pentru a amâna până la următoarea pornire. Instalarea verifică dependențele și păstrează redarea în curs. Închide playerul cu **Ctrl+Q** și redeschide-l când vrei să folosești versiunea nouă. Pentru pachetele de sistem, **Deschide pagina versiunii** te duce la descărcări. Confirmă instalarea în managerul de pachete.

Verifică întâi copia folosită cu `linxamp --status`. Pentru o versiune anterioară lui 0.6.0, folosește `linuxwinamp --status`. Închide playerul vechi cu **Ctrl+Q** înainte să treci la LinxAmp.

* **Pachet de sistem** · Urmează pașii pentru [Ubuntu și Xubuntu](#instalare-pe-ubuntu-și-xubuntu) sau [Arch și CachyOS](#instalare-pe-arch-linux-și-cachyos). Pachetul `linxamp` înlocuiește `linuxwinamp`. Managerul de pachete îți poate cere să confirmi eliminarea pachetului vechi.
* **Instalare din Git** · Păstrează folderul proiectului. Verifică sursa cu `git remote -v`. Dacă `origin` indică vechea adresă publică HTTPS, rulează `git remote set-url origin https://github.com/gabriel-moisa/LinxAmp.git`. Dacă folosești un fork propriu sau SSH, păstrează configurarea ta.
* **Pachet construit din sursele versiunii 0.5.2** · Scriptul din 0.5.2 păstrează prefixul `linuxwinamp` în numele fișierelor pentru pachet și suma de control. Pachetul instalează LinxAmp. Pentru a obține direct noile nume, rulează `./update.py`, apoi `./update.py --deb` sau `./update.py --arch`.

Rulează comenzile de mai jos din folderul clonat cu Git, fără `sudo`. Dacă ai o copie mai veche fără `update.py` și nu ai modificări locale, descarcă prima actualizare cu `git pull --ff-only --no-overwrite-ignore`.

| Comandă | Ce face |
| --- | --- |
| `./update.py --check` | Verifică versiunea de pe ramura Git urmărită și afișează ultimele modificări. Fișierele de lucru rămân intacte. |
| `./update.py` | Verifică dependențele obligatorii ale noii versiuni într-un folder temporar și actualizează sursele. |
| `./update.py --deb` | Construiește și verifică pachetul din sursele Git curate, actualizează sursele și afișează comanda de instalare prin APT. |
| `./update.py --arch` | Construiește pachetul pentru CachyOS sau Arch Linux, verifică suma SHA-256 și afișează comanda de instalare prin pacman. Ramura Git urmărită trebuie să includă fișierul PKGBUILD. |

**Actualizarea instalării personale din ramura Git urmărită** · Dacă meniul deschide copia din Git, rulează în folderul ei comenzile de mai jos. A doua comandă actualizează scurtăturile și intrarea de meniu `linxamp.desktop`.

```sh
./update.py && ./install.sh --no-deps
```

Pornește LinxAmp și verifică versiunea cu `linxamp --status`. Comanda `linuxwinamp` rămâne disponibilă. Instalarea pentru utilizatorul curent adaugă și comenzile `lw` și `unda` dacă numele sunt libere. Intrarea ascunsă `linuxwinamp.desktop` păstrează asocierile de fișiere existente. Pentru formatele fără o alegere explicită, sistemul poate folosi altă aplicație.

Pentru instalarea de sistem, execută și comanda APT sau pacman afișată la final. Poți reconstrui pachetul chiar dacă ai deja cea mai recentă versiune a surselor. Pachetul și suma SHA-256 se găsesc în `.build/release/`.

Actualizarea se oprește dacă ai editat fișiere urmărite de Git, dacă istoricul a deviat sau dacă un fișier local ar fi suprascris. În caz de dependențe lipsă, verifică lista afișată înainte să reîncerci. Poți verifica separat cerințele obligatorii ale copiei curente cu `./install.sh --check-core`.

Pentru ambele formate, înainte de actualizarea surselor, scriptul pregătește fișierele pe discul de destinație și verifică numele pachetului și suma SHA-256. Dacă nu e spațiu, destinația e blocată sau suma de control nu corespunde, remediază problema și rulează din nou comanda.

Playerul și scurtăturile rămân active. Când vrei să treci la noua versiune, alege **Quit**, redeschide LinxAmp și apasă **F1** pentru verificare.

## Primii pași

1. Apasă **Play** pentru a verifica sunetul cu demonstrația inclusă de 36 de secunde.
2. Apasă **Ctrl+P** și alege **Română** în setările de limbă. La prima pornire, interfața este în engleză.
3. Trage fișiere în fereastră sau apasă **Ctrl+L** și introdu adresa HTTP sau HTTPS a unui flux radio.
4. Apasă **J**, scrie o parte din titlu și alege piesa din coada de redare. Apasă **F1** pentru lista completă de scurtături.

## Biblioteca și evaluările

Pentru fișiere audio, playlisturi, conversii și presetări EQ, ferestrele de deschidere și salvare pornesc în `~/Music`. Poți alege altă destinație. Din terminal, dacă scrii doar numele unui fișier, playerul îl caută întâi în folderul curent și apoi în `~/Music`.

1. Alege **Add → Add to library → ~/Music** pentru a scana o singură dată folderul implicit sau **Folder** pentru a adăuga piese în bibliotecă fără să schimbi coada de redare. În **Library**, filtrează după tip, gen, artist și album.
2. Selectează una sau mai multe piese și apasă **Shift+F10**. În **Rating**, tastează **1–5** pentru numărul de stele sau **0** pentru a șterge evaluarea. Stelele se păstrează în profil, separat de favorite și de etichetele fișierelor.
3. Folosește **Smart Views** pentru liste dinamice. După schimbarea unei evaluări, rezultatele se actualizează. Coada aflată deja în redare rămâne neschimbată.
4. În **Add → Watched folders**, selectează un folder și pornește prima scanare. Verificarea la pornire și scanarea periodică sunt opționale. Pentru eliminarea pieselor lipsă din bibliotecă, verifică lista și confirmă. Playerul mai face o scanare și păstrează fișierele de pe disc.

### Instrumente audio

Selectează piesele din playlist sau bibliotecă și dă clic dreapta. În Modern Silver găsești aceleași opțiuni și în meniul **Fișier**.

* **Convertește selecția…** salvează copiile în `~/Music` în mod implicit. Alege formatul și folosește butoanele pentru a compune numele, de exemplu `{album}/{track} - {title}`. Poți salva setările ca presetare. Apasă **Previzualizare** pentru a verifica destinațiile. Fișierele existente sunt omise. În coadă poți adăuga automat doar copiile finalizate. [Detalii despre conversie](docs/winamp/tags.md#convert-a-selection)
* **Analiză ReplayGain** măsoară fiecare piesă sau grupează selecția pe albume. Pentru o măsurătoare pe album selectează toate piesele lui. Verifică rezultatele și apasă **Salvează fișierele bifate** pentru a actualiza etichetele. La WAV poți doar previzualiza rezultatele. Pentru Opus se salvează câștigurile R128. [Detalii despre analiză](docs/winamp/sound.md#050)

Din meniul de redare alege **Ieșire audio** pentru a schimba imediat dispozitivul. Poți alege și salva ieșirea și din **Ctrl+P**. Pe PulseAudio și PipeWire-Pulse, LinxAmp reține alegerea și revine la ieșirea implicită a sistemului dacă deconectezi dispozitivul. Setarea implicită a desktopului rămâne neschimbată.

### Etichete și coperte

Apasă **Alt+3** pentru un fișier local sau selectează mai multe piese și alege **Editează fișierele selectate**. Bifează doar câmpurile pe care vrei să le modifici. Dacă lași un câmp bifat gol, eticheta respectivă se șterge. Poți alege o imagine JPEG sau PNG pentru coperta frontală încorporată. Apasă **Verifică modificările** înainte de **Salvează**. Dacă apar erori, poți [reîncerca doar pentru fișierele afectate](docs/winamp/tags.md#050).

## Pictograma din panou

În KDE Plasma sau în Xfce cu Status Tray, un clic stânga pe fulger ascunde sau readuce playerul. Clicul dreapta deschide meniul, iar clicul pe rotiță comută între redare și pauză. Redarea continuă când ascunzi ferestrele. La revenire regăsești panourile desprinse, textul din căutarea **J**, modificările nesalvate din **Setări** și fereastra video dacă era deschisă.

Pe KDE Plasma, pictograma folosește tava de sistem a desktopului. Am verificat clicul stânga pe Plasma 6.6.7 în X11 și pe Wayland cu KWin. Pe Wayland nativ, KWin poate repoziționa ferestrele desprinse la revenire, iar acestea se pot suprapune.

Pe Ubuntu cu GNOME, [AppIndicators](https://github.com/ubuntu/gnome-shell-extension-appindicator/blob/master/indicatorStatusIcon.js) rezervă de obicei clicul simplu pentru meniu. Pentru același comportament ca pe Xfce, poți activa extensia opțională **LinxAmp Tray Click** în contul tău. Ai nevoie de AppIndicators activ și de `gir1.2-dbusmenu-glib-0.4`. Am verificat integrarea cu GNOME Shell 46 și 50.

1. În **Setări**, bifează **Clic simplu pe pictogramă (extensie GNOME)** și apasă **Salvează**. Poți și să rulezi `linxamp --enable-tray-click` fără `sudo`.
2. Deconectează-te din GNOME și autentifică-te din nou când îți convine.
3. Verifică dacă `linxamp --status` afișează **Tray click  active**.

Extensia modifică doar clicul stânga pe pictograma LinxAmp. GNOME o încarcă printr-o legătură către folderul `gnome` din instalarea aleasă. Actualizările ei se încarcă la următoarea autentificare. Pentru a reveni la comportamentul inițial sau înainte să muți ori să dezinstalezi acea copie, debifează opțiunea și salvează sau rulează `linxamp --disable-tray-click` din aceeași instalare.

## Ferestre, skinuri și culori

**0.5.0** · În Modern Silver, playerul și bara compactă folosesc aceleași pictograme de redare. Conturul butonului lasă spațiu în jurul pictogramei și când treci cu mouse-ul peste ea sau o apeși. Ceasul, meniurile, playlistul și etichetele egalizatorului țin cont atât de scara skinului, cât și de cea a desktopului. Poți [verifica aspectul](docs/winamp/modern-silver.md#other-checks) la 130% cu tema **Good Ol' Winamp**.

Ca să încerci aspectul implicit pe un profil existent, alege **Ctrl+Alt+W → Modern Silver**. În panoul **CONFIG**, deschide fila **Color Themes** și dă dublu clic pe **Good Ol' Winamp**. Alege **Opțiuni → Scară → Automat** pentru a adapta dimensiunea playerului la ecran.

Cu **Ctrl+Alt+W → LinxAmp** revii la interfața obișnuită. Playerul păstrează paleta activă când schimbi skinul. Alege **Culori → Culori originale** pentru a folosi tema luminoasă sau întunecată a interfeței obișnuite.

La **100%**, playerul pornește de la **354 × 164**. Trage de marginea din dreapta ca să lărgești afișajul fără să mărești butoanele. În meniul **Opțiuni**, deschide submeniul pentru aranjarea ferestrelor și alege **Modern Silver**. Poți pune biblioteca sub player și playlist, poți afișa egalizatorul sau poți deschide vizualizarea lată cu egalizatorul centrat și biblioteca dedesubt. Ultima variantă ascunde playlistul. Salvează mai întâi aranjamentul curent dacă vrei să revii la el.

* **CONFIG** și săgeata de sub el afișează sau ascund panoul de jos. Săgeata din partea de jos îl închide. **Alt+G** deschide fila **Equalizer** sau o ascunde dacă e deja selectată. Ascunderea panoului păstrează reglajele audio.
* **EQ** de pe afișajul principal și **ON** activează sau dezactivează procesarea sunetului. Apasă **PRESETS** și deschide lista de presetări. Dă dublu clic pe nume sau apasă **Încarcă**. Toate cele 50 de presetări incluse fixează preamplificarea la **0,0 dB**. Cele salvate sau importate păstrează valoarea proprie.
* În **Options** poți regla alipirea, meniurile și modul compact. În **Color Themes** alege o temă și apasă **Switch** sau dă dublu clic pe ea. Ai la dispoziție 66 de variante Winamp Modern, pe lângă paletele LinxAmp și cele proprii. **Default** restabilește afișajele albastre originale din Modern Silver.
* Dă clic pe analizorul din dreapta afișajului principal pentru a trece de la spectru la osciloscop, apoi la vumetru și la afișaj oprit. Cu clic dreapta reglezi viteza barelor și a vârfurilor, netezirea vumetrului și stilul osciloscopului. Ține apăsat **Ctrl+Alt+Shift** și dă clic pentru a oglindi afișajul în sesiunea curentă. Vumetrul urmărește separat cele două canale după reglarea volumului și a balansului. De la 530 de pixeli lățime la 100% apare și **BEAT**. Dă clic pe el pentru a opri sau a reporni indicatoarele.
* **VIDEO/VIS** deschide panoul superior. **Ctrl+Shift+K** afișează sau ascunde vizualizarea. Alege unul dintre cele [nouă stiluri](docs/winamp/visuals.md#live-styles) din meniul de vizualizări sau dă clic pe numele stilului de lângă **Random**. Apasă **F11** pentru ecran complet, **←** și **→** pentru a schimba stilul și **Esc** pentru a reveni la fereastră. În meniul de vizualizări, alege **MilkDrop** sau **AVS** pentru a încărca presetări incluse sau fișiere locale compatibile. Presetările cu shadere, scripturi AVS sau module externe nu sunt acceptate. **Alt+V** deschide pagina video chiar înainte să alegi un film. În timpul redării video, comanda afișează sau ascunde fereastra video separată. Butonul TV deschide dialogul pentru adresa unui flux. **PL** și **ML** deschid playlistul și biblioteca. Dă dublu clic pe bara de titlu a playerului sau a playlistului pentru modul compact.
* În bibliotecă alege **Audio** pentru a filtra după artist și album. **Alt+A** deschide coperta piesei selectate din biblioteca locală sau a celei redate. Dă clic pe miniatură pentru a urmări selecția într-o fereastră redimensionabilă. Imaginile provin din fișierele audio sau din folderul lor. În timpul redării unui post de radio, meniul **Vizualizare** îți permite să deschizi informațiile despre post și să copiezi adresa. **Ctrl+P** deschide preferințele.

LinxAmp folosește grafica și paletele [Winamp Modern++](https://github.com/WACUP/Winamp-Modern-Skin/tree/14771ed2fa4960055a478f924d0a22d74dd966a8). Vezi [autorii și licența](modern_art/README.md). Poți importa [skinuri statice `.wal`](docs/winamp/modern-silver.md#static-modern-skins). Playerul respinge pachetele care necesită scripturi înainte de activare.

Apasă **Ctrl+Alt+W** și alege un skin Winamp Classic în format `.wsz`. Poți trage și arhiva direct peste player. [Manualul listează skinurile testate](README.md#winamp-classic-skins-and-windows). Arhivele se obțin separat.

Cu **Ctrl+Alt+W → Gestionează skinurile** alegi dosarul, previzualizezi fiecare skin și vezi autorul și descrierea, dacă există. **Importă o copie** păstrează originalul. Poți redenumi și elimina doar copiile importate care au rămas neschimbate. Dacă elimini copia activă, playerul revine la interfața obișnuită și redarea continuă.

Cu **Alt+W** readuci playerul din orice modul Classic deschis. Poți folosi și **Fereastra principală** din meniul modulului sau pictograma din bara de sistem. Dacă închizi ultimul modul, playerul reapare automat.

Ca să vezi mai întâi skinurile preferate, creează opțional `order.txt` în dosarul ales, implicit `~/.local/share/linxamp/skins/`. Scrie pe fiecare rând numele exact al unei arhive, inclusiv extensia `.wsz`. Când redeschizi meniul, celelalte skinuri apar în ordine alfabetică sub linia de separare.

| Acțiune | Comandă |
| --- | --- |
| Afișează sau ascunde egalizatorul | **Alt+G** |
| Afișează sau ascunde playlistul | **Alt+E** |
| Extinde sau restrânge selecția de piese | Ține apăsat **Shift** și folosește **↑** sau **↓**. Lista derulează automat la margine. |
| Afișează sau ascunde biblioteca | **Alt+L** |
| Desprinde un panou | Trage de o zonă liberă din bara lui de titlu. |
| Lipește panoul la loc | Trage-l spre alt panou și eliberează când săgeata colorată indică marginea dorită. |
| Mută tot grupul | Trage de bara de titlu a playerului principal. |
| Revino la dimensiunea implicită a unui panou | Dublu clic pe colțul de redimensionare din dreapta jos. |

**0.5.1** · Când lipești un panou deasupra sau dedesubtul altuia, acesta se centrează automat dacă distanța pe orizontală dintre centre este de cel mult 10% din lățimea panoului fix. Pentru un panou de 500 de pixeli, marja este de 50 de pixeli spre stânga sau spre dreapta, inclusiv. La alipirea în stânga sau în dreapta, marginile de sus se aliniază dacă diferența pe verticală nu depășește 10% din înălțimea panoului fix. Regula se aplică și când alegi să păstrezi dimensiunile. Ține apăsat **Ctrl** pentru poziționare manuală sau **Shift** pentru deplasare liberă.

La alipirea lângă playlist sau bibliotecă, egalizatorul și Thinger își păstrează scara proprie. La prima deschidere a unui aranjament vechi, playerul corectează automat o mărire accidentală de peste 400% când dimensiunea corespunde exact unei laturi a listei.

Cu clic dreapta pe bara de titlu poți salva aranjamentul în **Layouts → Save layout**. Din **Colors → Custom…** poți schimba rama, fundalul, textul și accentul. **Transparency** reglează transparența între 0% și 70%.

În modul Classic, **Scale → Module scale** permite o scară separată pentru egalizator, playlist, bibliotecă și Thinger. **Layouts → Keep size when docking** păstrează dimensiunile listelor la alipire. Pe X11 și XWayland poți alege distanța de alipire, poți anula tragerea cu **Esc** și poți ține ferestrele deasupra celorlalte. În **Classic controls** găsești opțiuni pentru indicii, bara de comenzi, numărul piesei și meniurile playlistului.

În X11 și XWayland, când redeschizi egalizatorul desprins, acesta revine în față. Dacă alte panouri îi acoperă complet poziția salvată, playerul caută un loc liber pe același ecran.

Pe Wayland nativ, mediul desktop controlează poziționarea ferestrelor. Pentru alipire, modul clasic preferă XWayland când este disponibil. În Xfce pe X11, dacă ai dezactivat compoziția în Xfwm, panourile rămân opace până o reactivezi. [Detalii despre compatibilitate](README.md#xubuntu-and-other-desktops).

### Presetările egalizatorului

**0.5.1** · În Classic și Modern Silver, treci cu mouse-ul peste un glisor, peste frecvența lui sau peste **PREAMP** ca să vezi valoarea în dB. Rotița reglează câte **0,5 dB** la fiecare pas. Cu **Shift** apăsat, pasul scade la **0,1 dB**. **Ctrl + rotița** schimbă în continuare scara panoului. Un dublu clic pe glisor îl readuce la zero.

În Modern Silver, un marcaj colorat indică banda pe care o reglezi. Deasupra butonului **ON** vezi valoarea în dB în timpul reglajului, apoi numele presetării active sau **Personalizat**. Apasă pe nume sau pe **PRESETS** ca să deschizi meniul. Treci cu mouse-ul peste oricare dintre ele ca să vezi numele complet. Dacă două presetări au aceleași valori, playerul ține minte ce nume ai ales și după repornire.

Deschide egalizatorul cu **Alt+G**. În fereastra obișnuită, apasă butonul cu filtru de lângă lista de presetări. În modul Classic, apasă **PRESETS** pe egalizator. Cele 50 de presetări includ **Flat** și șapte grupe. Presetarea activă apare bifată. Sunetul se schimbă la alegerea unei presetări.

Încearcă **Deep House** pentru bas, **Clear Vocals** pentru voci sau **Late Night** pentru mai puțin bas și mai puține înalte. **Flat** readuce toate glisoarele la 0 dB. Toate cele 50 de presetări incluse setează **Preamp** la **0,0 dB**. Presetările salvate și cele importate păstrează valoarea aleasă la salvare. La schimbarea între Classic și ISO, glisoarele își păstrează pozițiile, iar frecvențele se schimbă.

În **Presetările mele** găsești curbele salvate sau importate. Dacă o presetare proprie are același nume ca una nouă, primește primul număr disponibil, de exemplu **Deep House (2)**. Cu **Auto EQ** activ, alegerea se salvează și pentru piesa sau postul curent.

### Căutare în modul clasic

Apasă **J** sau **F3** pentru a căuta fără să muți panourile. Poți scrie cuvintele în orice ordine, cu sau fără diacritice. De exemplu, `actualitati romania` găsește „Radio România Actualități”. Pentru o poziție exactă scrie `#123`.

Folosește săgețile pentru câte un rând sau **Page Up** și **Page Down** pentru câte o pagină. **Enter** pornește redarea, iar **Ctrl+Enter** mută selecția imediat după piesa curentă. Dacă apeși combinația înainte să apară primul rezultat, playerul îl așteaptă. Modifică textul sau apasă **Esc** pentru a anula comanda.

Rezultatele din **J** se actualizează când apar piese noi sau se încarcă titlurile. La adăugarea pieselor, selecția rămâne pe aceeași poziție din coadă, inclusiv pentru duplicate. Dacă se schimbă coada în timp ce playerul așteaptă primul rezultat, comanda în așteptare se anulează.

## Cereri și editarea playlistului

În ambele interfețe, apasă **Ctrl+Shift+J**, scrie câteva cuvinte sau o poziție precum `#857` și alege **Arată în lista de redare**. Playerul selectează exact acel rând și continuă să redea piesa curentă.

În coadă sau în rezultatele căutării, alege **Solicită piesa** sau folosește **Alt+clic**. Dacă asculți A din lista A, B, C și soliciți C, vei auzi A, C, B. Lista rămâne în ordinea inițială. Numărul din paranteze drepte arată poziția cererii. În **Cereri** poți schimba ordinea, elimina o cerere sau goli lista de cereri. În modul aleatoriu, după cereri se reia ordinea stabilită anterior.

Pe Xfce, Alt+clic poate muta fereastra. Poți folosi butonul din căutare sau meniul contextual. Din **Cereri** poți activa clicul cu butonul din mijloc sau tasta **Q**. Implicit, **Q** mută selecția după piesa curentă. Cererile nesalvate se șterg la închidere. Dacă activezi păstrarea lor la înlocuirea listei, o piesă trebuie să apară de același număr de ori în ambele liste pentru ca playerul să regăsească exemplarul cerut.

**0.5.2**

* În **Cereri**, alege **Salvează ca…** pentru a păstra o copie independentă. Bifează **Favorită** ca să apară la începutul listei. **Încarcă** înlocuiește cererile curente cu cele regăsite în playlist și arată câte au fost omise. Dacă nu se potrivește nimic, cererile curente se păstrează.
* **Încarcă la pornire** este dezactivată implicit. Dacă alegi o listă, playerul îi încarcă cererile compatibile fără să pornească redarea.
* În bibliotecă sau într-un playlist, apasă clic dreapta pe selecție și deschide **Cereri**. Poți pune piesele la început sau la final ori le poți reda imediat. Pentru toate rezultatele unei vizualizări inteligente, alege **Solicită piesele găsite**. Playerul adaugă în coadă doar exemplarele care lipsesc și păstrează vizualizarea deschisă.
* Cât timp fereastra **Cereri** este deschisă, playerul verifică în fundal fișierele locale. Pentru un rând marcat **Lipsă**, alege **Localizează fișierul**. Noua cale se aplică și cererilor salvate. Posturile radio și unitățile indisponibile rămân nemarcate.

Deschide meniul unui rând cu clic dreapta sau **Shift+F10**. În modul clasic ai și meniul **Misc**. Editorul clasic lucrează pe coada curentă, inclusiv când biblioteca afișează alt playlist.

* **Editează intrarea** schimbă titlul sau calea unui singur rând. Lasă titlul gol pentru a folosi din nou etichetele. O cale relativă pornește din `~/Music`. Schimbarea căii piesei curente oprește redarea.
* **Reîncarcă metadatele** recitește etichetele și durata fișierelor selectate în fundal. Titlurile introduse manual se păstrează.
* **Verifică duplicatele** compară căile și adresele identice din întreaga listă. Prima apariție se păstrează, iar piesa curentă este inițial debifată. **Verifică fișierele lipsă** omite posturile radio și dosarele pe care nu le poate verifica. După confirmare dispar doar rândurile bifate. Fișierele rămân pe disc.
* **Sortează după** permite sortarea după titlul afișat, numele fișierului sau dosar și nume. Într-un tabel filtrat se reordonează doar pozițiile vizibile.

## Playlisturi și radio

**0.5.2** · Alege **Importă dosarul cu liste de redare** pentru a căuta și în subdosare. Verifică numărul de piese și calea fiecărui playlist, apoi lasă bifate doar listele dorite și apasă **Importă liste de redare**. Poți anula fără să salvezi nimic. Playerul omite legăturile simbolice și listele goale sau imposibil de citit. Coada și redarea rămân neschimbate.

Când creezi, imporți sau modifici o listă cu nume, profilul principal scrie o copie M3U8 în `~/Music`. Pentru listele vechi, copia apare la următoarea modificare. Dacă există deja un alt fișier cu acel nume sau ai modificat copia în alt program, playerul alege un nume liber, de exemplu `Seară (2).m3u8`. Redenumirea sau ștergerea listei în player păstrează fișierele anterioare pe disc. Copiile pot conține adrese radio private. Verifică-le înainte de a le distribui.

Folosește **Add → Import playlists** pentru a salva o listă fără să întrerupi redarea. Din terminal poți importa un fișier propriu cu `linxamp --import-playlist RADIO.m3u8`. Pachetul nu include liste personale sau un catalog de posturi.

LinxAmp preia numele posturilor din M3U, M3U8, PLS, XSPF, ASX, B4S și WPL. Când o piesă din XSPF sau ASX are mai multe surse, în listă apare o singură dată. Playerul alege primul fișier existent sau prima adresă HTTP(S) cu format valid. Importul nu contactează posturile.

Pentru a muta muzica, salvează lista în folderul care conține albumele, apoi mută tot folderul. La export, fișierele din acest folder și din subfoldere primesc căi relative. Dacă numele fișierelor conțin sfârșituri de linie sau spații la final, alege XSPF pentru compatibilitate cu alte playere.

La o întrerupere temporară, playerul poate reîncerca de trei ori, după una, două și patru secunde. Pentru posturi ICY și fluxuri HLS live cu interval de redare mobil, 12 secunde fără progres declanșează reconectarea. Pauza suspendă reconectarea, iar Stop o anulează. Poți dezactiva opțiunea **Reconnect to interrupted streams** din setări. GStreamer poate reîncerca separat descărcarea unor fragmente.

Cu clic dreapta pe antetul listei alegi coloanele vizibile. Implicit, câmpurile fără valori în rezultatele afișate sunt ascunse. Pentru a salva doar posturile filtrate, deschide meniul de lângă căutare și alege **Save results as playlist**. **Ctrl+S** exportă întreaga colecție.

## Copii de siguranță și diagnostic

La prima pornire după actualizare, LinxAmp mută profilul din `~/.config/linuxwinamp/` în `~/.config/linxamp/`, iar datele din `~/.local/share/linuxwinamp/` în `~/.local/share/linxamp/`, inclusiv folderul implicit `skins/`. Căile vechi rămân accesibile prin legături simbolice. Dacă un folder LinxAmp există deja, aplicația îl folosește și păstrează separat folderul vechi. Verifică-le pe amândouă înainte de a face o copie de siguranță. Dacă sistemul de fișiere împiedică mutarea, playerul poate citi în continuare folderul vechi.

Închide aplicația și copiază folderele `~/.config/linxamp/` și `~/.local/share/linxamp/`. Dacă ai configurat `XDG_CONFIG_HOME` sau `XDG_DATA_HOME`, caută folderul `linxamp` în locațiile respective. Pentru colecții mari, fișierele `catalog-*.json` conțin o parte din date. Păstrează separat fișierele audio. Profilul poate conține căi locale și adrese radio private.

Pe Debian sau Ubuntu, rulează `./verify.py` din folderul proiectului, fără `sudo`, pentru toate [verificările standard](README.md#verify). Ai nevoie și de dependențele pentru testarea pictogramei din bară și a pachetului Debian, descrise în ghid. Cu `./verify.py --skin /cale/skin.wsz` incluzi și o probă separată cu ferestre clasice. Probele de redare rulează în paralel și durează aproximativ zece minute.

Cu `./verify.py --quick`, fiecare probă de redare durează două minute. Testele pentru interfață, instalare și actualizare se păstrează.

Pentru Xfce, rulează `./verify.py --xfce` sau separat `./test-xfce.sh`. Ai nevoie de `xfwm4`, `xfconf`, `xfce4-panel`, `xdotool`, `xvfb` și `xauth`. Testul folosește un ecran X11 virtual și un profil temporar. Verifică lansarea, tema, transparența, clicurile pe pictogramă și revenirea playerului după dispariția panoului de test. Cu `./verify.py --xfce --skin /cale/skin.wsz` verifici și ferestrele desprinse.

În `.build/verify-*/` găsești câte un jurnal pentru fiecare probă și pachetul verificat într-un mediu izolat. Comanda semnalează și testele unitare omise, depășirea timpului alocat și rapoartele incomplete. Verifică dacă playerul a redat toate cele nouă formate și dacă redarea radio a continuat după întreruperile simulate.

Poți verifica redarea cu un profil temporar și sunetul oprit. Din folderul proiectului, rulează `dbus-run-session -- ./soak.py --mixed --cycle-ui 20 --seconds 600`. Testul folosește FFmpeg și piesa demonstrativă. Timp de zece minute schimbă formatul, mută poziția și comută între modurile de afișare. Adaugă `--skin /cale/skin.wsz` pentru ferestrele clasice. Pentru măsurători cu playerul ascuns, înlocuiește `--cycle-ui 20` cu `--background`. Raportul include consumul CPU ca procent dintr-un nucleu, memoria și cea mai mare întârziere a temporizatorului din fiecare interval.

Dacă întâmpini probleme, verifică [instrucțiunile de testare](README.md#verify). Într-o [sesizare pe GitHub](https://github.com/gabriel-moisa/LinxAmp/issues), include distribuția, versiunea, mediul desktop, tipul sesiunii X11 sau Wayland și pașii de reproducere. Elimină adresele private din exemple și capturi.

### Întreținere în versiunea de dezvoltare

În Setări, „Verifică actualizările acum” funcționează și când verificarea la pornire e dezactivată. Deschide detaliile pentru notele versiunii. Instalarea cere confirmare separată. Pentru o clonă Git actualizată cu acest utilitar, închide playerul și rulează `./update.py --rollback` din clonă. Versiunea anterioară se deschide pe o ramură de recuperare. Revii cu `git switch -`.

Închide playerul înainte de salvare sau restaurare. Arhiva include configurația și datele LinxAmp din directoarele XDG, inclusiv căi și adrese private. Fișierele media externe nu sunt incluse. Păstrează arhiva în siguranță și restaurează numai copii proprii de încredere. Profilul vechi rămâne lângă cel restaurat, cu sufixul `.before-…`.

```sh
linxamp --diagnostics
linxamp --backup-profile "$HOME/LinxAmp.zip"
linxamp --restore-profile "$HOME/LinxAmp.zip"
```
