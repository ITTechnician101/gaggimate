# fionn-custom

Eigener Branch auf Basis von [jniebuhr/gaggimate](https://github.com/jniebuhr/gaggimate).

## Hardware

| Teil | Modell | PlatformIO-Env |
|---|---|---|
| Controller | GaggiMate Pro Kit (Pro-PCB) | `controller` |
| Display | LilyGo T-RGB 2.1" rund | `display` |
| Maschine | Gaggia Classic Coffee (2001) | – |
| Waage | Bookoo Themis Ultra (BLE) | – (Treiber `scales/bookoo.h` aus `esp-arduino-ble-scales`) |
| Smart Home | Home Assistant über MQTT | – |

Die Controller-Firmware erkennt die PCB-Revision (Pro Rev 1.0 / 1.1 / Lego) beim Start selbst über den Detect-Pin
(`GaggiMateController::detectBoard()`), es gibt also kein eigenes Env für das Pro-PCB.

## Git

```powershell
git remote -v                     # origin = eigener Fork, upstream = jniebuhr/gaggimate
git fetch upstream
git merge upstream/master         # auf fionn-custom
```

Eigene Funktionen möglichst als eigenes Plugin unter `src/display/plugins/` (siehe unten), damit Merges aus `upstream`
konfliktarm bleiben. Änderungen an Upstream-Dateien auf die Registrierung in `Controller.cpp` beschränken.

## Build

Voraussetzung: PlatformIO Core (liegt unter `%USERPROFILE%\.platformio\penv\Scripts\pio.exe`, alternativ VS Code + PlatformIO).

```powershell
pio run -e controller -e display
```

Ergebnisse:

- `.pio/build/controller/firmware.bin`
- `.pio/build/display/firmware.bin`, `.pio/build/display/littlefs.bin` (nach `buildfs`)

Der erste Build lädt Toolchain und Libraries und dauert ca. 8 Minuten.

### Web-UI

Die Web-Oberfläche (`web/`, Preact/Vite) wird in die Display-Firmware eingebettet. Fehlt sie, schreibt
`scripts/embed_webui_pre.py` einen leeren Stub – die Firmware baut, aber die Weboberfläche ist leer.
Für eine vollständige Firmware vorher einmal (Node.js + npm nötig, in Git Bash):

```bash
bash scripts/build_webui.sh
```

Das erzeugt `src/display/webassets/` (gitignored). Danach `pio run -e display` erneut.

## Flashen

### 1. Erstinstallation per USB

Controller (Pro-PCB per USB-C am PC, Maschine vom Netz):

```powershell
pio run -e controller -t upload --upload-port COM5
```

Display (T-RGB per USB-C):

```powershell
pio run -e display -t upload --upload-port COM6
pio run -e display -t uploadfs --upload-port COM6
```

`uploadfs` schreibt das LittleFS-Image mit den Seed-Profilen aus `data/p/`. Das nur bei der Erstinstallation
ausführen – es überschreibt eigene Profile und die Shot-History.

COM-Ports mit `pio device list` ermitteln. Wird das Board nicht erkannt: BOOT-Taste halten, RST kurz drücken,
BOOT loslassen, dann erneut flashen.

Serieller Log: `pio device monitor -e display` bzw. `-e controller`.

### 2. Updates per OTA

Danach laufen Updates über die Web-UI des Displays (Einstellungen → Update). Das Display lädt die Firmware aus
GitHub-Releases und flasht den Controller anschließend selbst über die BLE-Verbindung.

Die Quelle steht in `src/display/plugins/WebUIPlugin.h` als `RELEASE_URL`. Auf diesem Branch zeigt sie auf den
eigenen Fork (`ITTechnician101/gaggimate`), upstream auf `jniebuhr/gaggimate`. Erst eine per USB geflashte Firmware
aus diesem Branch zieht Updates aus dem Fork; eine offizielle Firmware holt weiter die offiziellen Releases.

Kanäle (Web-UI → Update-Kanal):

- `nightly` → Release mit Tag `nightly`; die Version kommt aus dessen `version.txt`.
  Ohne `--release-flags` baut das Skript mit `NIGHTLY_BUILD`: ohne Waage stoppt der Shot dann nach geschätztem Gewicht (virtuelle Waage).
- `latest` → das als „Latest“ markierte Release (Tag muss Semver sein, z. B. `v1.9.0`).

Eigenen Build als OTA-Update veröffentlichen (Git Bash, nutzt `gh`; Node für die Web-UI nötig, sonst `--skip-web`
nach manuellem `build_webui.sh`):

```bash
bash scripts/release.sh --release-flags nightly   # baut alles, pusht Tag nightly auf origin, erstellt/ersetzt das Release
```

Assets heißen wie upstream: `display-firmware.bin`, `display-filesystem.bin`, `board-firmware.bin`, `version.txt`.
Ein Update wird nur angeboten, wenn die Release-Version höher ist als die installierte – also vorher committen
(die Version stammt aus `git describe`).

Beim Merge von upstream auf Konflikte in dieser Zeile achten und den Fork-Wert behalten.

## Wo liegt was

| Bereich | Ort |
|---|---|
| Profile (Verwaltung, Speicherung) | `src/display/core/ProfileManager.cpp`, `src/display/core/static_profiles.h`, `system_profiles.h` |
| Seed-Profile (JSON, Dateisystem) | `data/p/*.json` |
| Maschinenprofile (Boiler, Pumpe) | `src/display/core/MachineProfiles.cpp`, `MachineProfileStore.cpp` |
| Brüh-/Dampf-/Mahlablauf | `src/display/core/process/` |
| Druckregelung | `lib/NayrodPID/src/PressureController/`, PID + Autotune in `lib/NayrodPID/src/SimplePID`, `Autotune` |
| Pumpe/Heizung (Controller-Seite) | `lib/GaggiMateController/src/peripherals/` (`DimmedPump`, `Heater`) |
| PCB-Varianten, Pins | `lib/GaggiMateController/src/ControllerConfig.h` |
| Controller ↔ Display (BLE, Protobuf) | `lib/NanoPbComm/` (`proto/gaggimate.proto`) |
| BLE-Waage | `src/display/plugins/BLEScalePlugin.cpp` |
| MQTT / Home Assistant | `src/display/plugins/MQTTPlugin.cpp` |
| UI (Display) | `src/display/ui/` (`default/DefaultUI.cpp`, generierte EEZ-Screens in `default/eez/`) |
| UI-Designprojekt | `eez-ui/gaggimate.eez-project` (EEZ Studio, erzeugt `src/display/ui/default/eez/`) |
| Web-UI | `web/` |
| OTA | `lib/OTA/`, `src/display/plugins/WebUIPlugin.cpp` |
| Plugin-Registrierung | `src/display/core/Controller.cpp` |

## Design „Espresso noir“

Display und Web-UI teilen eine Palette: warmes Schwarz, Elfenbein, Champagner als Akzent, Terrakotta für
Temperatur, Stahlblau für Druck, Salbei für Fluss. Schrift überall Manrope.

| Teil | Ort | Eingriff in Upstream-Dateien |
|---|---|---|
| Display-Palette, feinere Skalenstriche | `src/display/ui/fionn/FionnStyle.cpp` | 3 Aufrufe in `DefaultUI.cpp` (mit `// fionn-custom` markiert) |
| Display-Schrift Manrope | `src/display/ui/fionn/fonts/`, erzeugt mit `scripts/fionn_fonts.py` | `lv_conf.h`: `FIONN_FONTS` (auf 0 = Original-Montserrat) |
| Web-Themes (dunkel „Noir“, hell „Ivory“), Schrift | `web/src/fionn.css` | 1 Import in `web/src/index.jsx` |
| Icons Display (Game Icons, WLAN/Bluetooth Phosphor Light) | `src/display/ui/fionn/icons/`, erzeugt mit `scripts/fionn_icons.py` | 1 Include in `eez/images.h` (`FIONN_ICONS` 0 = Original-Icons) |
| Icons Web | `web/src/fionn/icons.js`, `web/src/fionn/vite-icons.js` (ersetzt einzelne Font-Awesome-Module beim Build) | `web/vite.config.js`, `iconRotation` in `web/src/pages/Home/utils.js` |
| Diagrammfarben Web | `web/src/fionn/palette.js` | `OverviewChart.jsx`, `ExtendedProfileChart.jsx` (Farbwerte ersetzt) |

Icons: [game-icons.net](https://game-icons.net) (CC BY 3.0, Namensnennung Pflicht) und Phosphor (MIT), siehe
`src/display/ui/fionn/icons/NOTICE.md`. Anderes Motiv: Zuordnung oben in `scripts/fionn_icons.py` ändern, Skript und Builds
neu laufen lassen. Schreibt EEZ Studio oder Upstream `images.h` neu, die Include-Zeile wieder einfügen.

Die Themes „Coffee“ und „Nord“ der Web-UI bleiben wie upstream. Display-Schriften neu erzeugen (Node nötig):

```powershell
npm i --prefix C:\dev\_tools\fontgen lv_font_conv@1.5.2 @fontsource/manrope@5
python scripts/fionn_fonts.py
```

## Vorschau im Browser

Das runde Display läuft als echte Firmware (WebAssembly) im Browser, daneben die Web-UI mit simulierten
Messwerten. Beide Simulationen laufen unabhängig voneinander.

Einmalig: Emscripten-SDK (`C:\dev\_tools\emsdk`), `pio run -e display` und `bash scripts/build_webui.sh`.

```powershell
python sim/wasm/build.py
npm install --prefix sim/wasm
node sim/wasm/preview_server.mjs
```

Dann <http://localhost:8085/preview/> öffnen. Klick = Touch, Tasten 1/2 = Bezug-/Dampftaste,
3–6/t/0 = Waage. Die Web-UI allein liegt unter <http://localhost:8085/>.

## Eigenes Plugin

Plugins implementieren `Plugin` aus `src/display/core/Plugin.h`:

```cpp
// src/display/plugins/FionnPlugin.h
#pragma once
#include "../core/Plugin.h"

class FionnPlugin : public Plugin {
  public:
    void setup(Controller *controller, PluginManager *pluginManager) override;
    void loop() override;
};
```

Registrierung in `src/display/core/Controller.cpp` neben den anderen:

```cpp
pluginManager->registerPlugin(new FionnPlugin());
```

Events anderer Komponenten kommen über `pluginManager->on("…", callback)`; Beispiele für genutzte Events in
`MQTTPlugin.cpp` und `BLEScalePlugin.cpp`. Device-only-Plugins (Netzwerk/BLE) in den `#ifndef GAGGIMATE_SIM`-Block
setzen und in `[env:display-sim]` per `build_src_filter` ausschließen, damit der Simulator weiter baut.
