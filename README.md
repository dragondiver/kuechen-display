# kuechen-display

[Deutsche Fassung](README.de.md)

**Project page:** <https://dragondiver.github.io/kuechen-display/projekt/>, with 3D model, designs, Elektra and costs, in German and English.

**Blog posts:** <https://fhuber.com/#p-kuechen-display> (German), <https://fhuber.com/en/#p-kuechen-display> (English).

The kitchen display: an 8-inch touchscreen (Waveshare 8inch DSI LCD (C)) with a Raspberry Pi 5,
a reSpeaker XVF3800 Flex and a camera, in a housing in the style of Braun (after the RT 20).
It stands on the peninsula in the open kitchen. On its idle screen it shows appointments and
weather, it starts apps, and it is a voice device like Elektra.

Overview and all decisions: [#1](https://github.com/dragondiver/kuechen-display/issues/1)
and its sub-issues. Until 19 October 2026 the issues were in `rundfunk`.

How it came about: [development history](docs/geschichte.md).

The designs as a website (GitHub Pages, folder `docs/`): <https://dragondiver.github.io/kuechen-display/>. In the repo, GitHub shows HTML files only as source.

## For readers outside this household

This is a personal project. Some parts need services that are not in this repo.

- Voice: Elektra is the household's voice assistant, a separate ESP32 device (firmware: [elektra](https://github.com/dragondiver/elektra)). Talking to Elektra on the display goes through the voice bridge in the private repo [rundfunk](https://github.com/dragondiver/rundfunk). The kitchen service in `pi/dienst/` connects to it. Without the bridge there is no voice conversation.
- Home Assistant: the idle screen shows weather, weather warnings and calendar appointments from Home Assistant. The "Haus" app opens a Home Assistant dashboard. Without `HA_TOKEN` the service keeps running, but it shows no weather and no appointments.
- mise-en-place: the "Rezepte" (recipes) app and the "Einkauf" (shopping) tab open pages of [mise-en-place](https://github.com/dragondiver/mise-en-place). The addresses are in `pi/kiosk/index.html`.
- Language: the user interface is German. The wake words "Elektra" (with or without "Hey") and "Weiter" / "Zurück" (next / back) are German, and the voice speaks German. The code, the comments and most of the docs are German too. The [glossary](#glossary) at the end explains the German names in folders and files.

Issues and pull requests in English or German are welcome.

## What is where

The folder names and the linked docs are German.

| Folder | Content |
|---|---|
| `gehaeuse/blender/` | The housing as Blender scripts. `entwurf_o.py` is the current state. The older letters are the design history |
| `gehaeuse/aufbau/` | `teile.py` builds the parts for the 3D assembly animation in `docs/entwuerfe/aufbau/` and checks the assembly paths for collisions. A proposal, not print files. Instructions: [docs/aufbau-animation.md](docs/aufbau-animation.md) |
| `gehaeuse/referenz/` | Local only, not in Git: the dimension drawing of the display ([Waveshare 8inch DSI LCD (C)](https://www.waveshare.com/wiki/8inch_DSI_LCD_(C))) and photos of the Braun RT 20 as the design reference |
| `docs/entwuerfe/` | Design pages: gallery, design history, assembly animation, hardware choice, idle screen, Camille (practising French while cooking and on her own page) |
| `pi/` | Everything that runs on the Pi 5: `kiosk/` (idle screen for the Chromium kiosk, 1280 × 800, #10, #15), `dienst/` (kitchen service: page, voice path to the rundfunk bridge, sound), `gesten/` (camera service, #2), `ups/` (battery watcher, #9), `kiosk-rueckweg/` (bar that leads back to the apps on opened pages, #10; with a recipe open it also has a button for music that fits the dish, #208, and Camille, who speaks French with you while you cook, [docs/kiosk-und-gesten.md](docs/kiosk-und-gesten.md#camille-french-in-the-kitchen)), `schlafen/` (display off after inactivity, #48, [docs/schlafen.md](docs/schlafen.md)). Roll out with `pi/push.sh`, instructions: [docs/deploy.md](docs/deploy.md). Spotify web player on the display: [docs/spotify.md](docs/spotify.md) |
| `werkzeuge/` | Helper scripts, for example `figur_bilder.py`: make Elektra's figure in four states with the OpenAI image API from one template (#15); `wetter_bilder.py`: background images for six weather conditions, with the TV tower in the gap of the map (#15). Instructions: [docs/bilder-erzeugen.md](docs/bilder-erzeugen.md); `stimme_proben.py`: voice samples with Elektra's voice Marin for the project page, instructions: [docs/stimme-erzeugen.md](docs/stimme-erzeugen.md); `modell_exportieren.py`: 3D model as `docs/projekt/modell.js` ([docs/projektseite.md](docs/projektseite.md)) |

Render the housing (Blender in the background, the images go to `gehaeuse/renders/`, not in Git):

```bash
blender -b -P gehaeuse/blender/entwurf_o.py -- w75 acht mantel skala
```

## Boundary to rundfunk

The voice brain (GPT-Live, tools, Home Assistant, news) lives in
[rundfunk](https://github.com/dragondiver/rundfunk). The display connects to the rundfunk bridge as the network device `kueche`
([rundfunk#128](https://github.com/dragondiver/rundfunk/issues/128), [docs/stimme-und-geste.md](docs/stimme-und-geste.md)). rundfunk#134 (mood) and rundfunk#135 (conversation moves between devices)
also stay in rundfunk.

## Old numbers

When the issues moved from rundfunk, they got new numbers. Old links redirect.

| rundfunk | here | | rundfunk | here |
|---|---|---|---|---|
| #108 | #1 Overview | | #129 | #11 |
| #109 | #2 | | #130 | #12 |
| #120 | #3 | | #131 | #13 |
| #121 | #4 | | #132 | #14 |
| #122 | #5 | | #133 | #15 Idle screen |
| #123 | #6 | | #144 | #16 |
| #124 | #7 | | #174 | #17 |
| #125 | #8 | | #175 | #18 Table test |
| #126 | #9 | | #182 | #19 |
| #127 | #10 Apps pages | | | |

## Licence

MIT, see `LICENSE`.

## Glossary

German words that appear as folder names, file names or identifiers in this repo.

| Term | Meaning | Where |
|---|---|---|
| `gehaeuse` | housing | `gehaeuse/` |
| `entwurf` | design, draft | `gehaeuse/blender/entwurf_o.py`, `docs/entwuerfe/` |
| `zielentwurf` | target design | `gehaeuse/zielentwurf/` |
| `aufbau` | assembly, set-up | `gehaeuse/aufbau/`, `docs/entwuerfe/aufbau/` |
| `tischstaender` | table stand | `gehaeuse/blender/tischstaender.py` |
| `druckpruefung` | print check | `gehaeuse/druckpruefung.sh` |
| `werkzeuge` | tools | `werkzeuge/` |
| `dienst` | service (the kitchen service on the Pi) | `pi/dienst/` |
| `kiosk` | kiosk (idle screen and app pages in Chromium) | `pi/kiosk/` |
| `rueckweg` | way back (bar that leads back to the apps) | `pi/kiosk-rueckweg/` |
| `schlafen` | sleep | `pi/schlafen/` |
| `gesten` | gestures | `pi/gesten/` |
| `weckwort` | wake word ("Weiter" / "Zurück") | `pi/dienst/weckwort.py` |
| `aktivierung` | activation (wake word "Elektra", with or without "Hey") | `pi/dienst/aktivierung.py` |
| `diktat` | dictation | `pi/dienst/diktat.py` |
| `wecker` | alarm clock (sound for the timer alarm) | `pi/ton/wecker.wav` |
| `gruss` | greeting | `pi/dienst/gruss.py` |
| `sperre` | lock (long press on the appointments card hides all appointment details on the display until you unlock it from your phone) | `pi/dienst/sperre.py` |
| `lautstaerke` | volume | `pi/dienst/lautstaerke.py` |
| `waechter` | watcher (battery watcher) | `pi/ups/ups_waechter.py` |
| `bruecke` | bridge (settings for the rundfunk bridge) | `pi/bruecke/` |
