# RoadCraft Save Editor

Desktop save editor for **RoadCraft** (Windows / PyQt6). Edits `CompleteSave` and per-map binary save files with automatic pre-save backups, built-in restore, and automatic game-data syncing when RoadCraft updates or installs new DLCs.

- **Releases:** [github.com/RifaiV/roadcraft-save-editor/releases](https://github.com/RifaiV/roadcraft-save-editor/releases)
- **Repository:** [github.com/RifaiV/roadcraft-save-editor](https://github.com/RifaiV/roadcraft-save-editor)
- **Companion Tool:** [RoadCraft Pak Editor](https://github.com/RifaiV/roadcraft-pak-editor) *(Textures, PAK Files, Audio & Paint Studio)*

---

## Screenshots

| Home | Trucks |
|---|---|
| ![Home](screenshot/Home.png) | ![Trucks](screenshot/Trucks.png) |

| Maps | Profile |
|---|---|
| ![Maps](screenshot/Maps.png) | ![Profile](screenshot/Profile.png) |

| Difficulty | Settings |
|---|---|
| ![Difficulty](screenshot/Difficulty.png) | ![Settings](screenshot/Settings.png) |

---

## What It Edits

### Home & Save Detection
- Automatically detects **Steam** and **Epic** save slots (`SLOT_0`, `SLOT_1`, ...) and reads company name, last-played map, and save totals without modifying files.
- Microsoft Store / Xbox app installs are supported via **Open Save File** if stored in plain `Main\save\SLOT_n` folders (encrypted `wgs` containers are not supported).
- Unified top navigation bar with live active-slot badge and quick **Save Changes** (`Ctrl+S`) from any tab.

### Trucks & Garage
- Visual vehicle gallery with in-game thumbnails, stat bars, drivetrain/capability indicators, and category/condition filters.
- Lock or unlock individual trucks, bulk **Unlock All** / **Lock All**, manage garage copy counts (`+ Garage All` / `- Garage All`), and clear in-game "new" badge flags.

### Maps, Objectives & Buildings
- Supports all base game maps, **Reclaim DLC** maps, and future DLC maps automatically extracted from your install.
- Edit unlock state, completion state, progress percentage, service tokens, Fog of War progress, and FOB resources (**Logs**, **Steel Beams**, **Concrete Slabs**, **Steel Pipes**) individually or in bulk.
- **Objectives Editor**: Read and toggle per-map objectives and infrastructure routes directly inside each map's binary `SMBH` blocks (`objective_system` / `infrastructure_request_system`).
- **Buildings**: Toggle per-map building completion states in both `CompleteSave` and per-map `ACTORS` blocks.

### Profile & Career Stats
- Edit company name, cash, XP, and **Skip Tutorial** (`skipTutorial`).
- Edit career statistics: play time (`gameTime`), total distance, asphalt paved, sand mounded, routes completed, vehicles recovered, resources recycled/purchased, bridges built, side objectives, built roads, total earned, and sunken trucks.
- Customize company logo icon, logo background frame, tint colors, and default truck livery with live preview.

### Difficulty & Hardmode
- One-click presets (**Normal**, **Trivial**, **Easy**, **Tough**, **Hard**, **Impossible**) plus individual controls for all 10 hardmode options: fuel consumption, realistic convoys, convoy terrain deformation, fuel cost, vehicle cost, objective rewards, recovery rules, bridge costs, quarry zone size, and concrete consumption.

### Backups & Safety
- Checks whether RoadCraft is currently running before writing or restoring.
- Creates a timestamped `.bak` copy of `CompleteSave` plus a matching `_maps/` folder for every modified per-map file before saving.
- Writes atomically (`flush` → `fsync` → `os.replace`) while preserving the 53-byte `SSF1` header, recalculating the MD5 digest, and keeping RoadCraft's 1 MiB zlib block chunking.
- Built-in **Backup Manager** in Settings to list, restore, delete, create manual backups, or configure retention count and custom backup folder.

---

## Automatic Patch & DLC Sync

When RoadCraft receives a patch or new DLC, you do not need to wait for a new editor release for new trucks, maps, buildings, objectives, logos, or liveries.

On launch, the editor compares the latest `.pak` timestamp under `paks/client/` against `last_pak_mtime`:
- If the data it already has is current, the editor opens immediately.
- The Windows download has no game pictures or game data, so the first start reads them from your installed game. This takes several minutes, once.
- If a newer game patch or DLC is detected, a live updater dialog extracts fresh JSON catalogs and icons automatically (saved to `%APPDATA%\RoadCraftSaveEditor\game_data\` when running the `.exe`, or `game_data/` when running from source) and reloads.

You can also run the extractors manually:

```bash
python scripts/extract_data.py      # JSON catalogs -> game_data/
python scripts/extract_images.py    # PNGs & SVGs   -> game_data/images/
```

Game path resolution order: CLI argument → `ROADCRAFT_ROOT` env var → Steam/Epic auto-detect → folder picker.

---

## Installation

### Windows Executable (Recommended)
1. Download the latest build from [Releases](https://github.com/RifaiV/roadcraft-save-editor/releases/latest).
2. Extract the whole zip, open the `RoadCraft SaveEditor` folder and run `RoadCraft SaveEditor.exe`. Keep the `_internal` folder next to it.

### Run from Source
Requires **Python 3.12+** and PyQt6:

```bash
git clone https://github.com/RifaiV/roadcraft-save-editor.git
cd roadcraft-save-editor
pip install -r requirements.txt
python main.py
```

### Build the Executable Yourself

```bash
pip install -r requirements.txt
python scripts/build_exe.py
```

Outputs the app folder `dist/RoadCraft SaveEditor/` and `dist/RoadCraft SaveEditor.zip` to share, with the zip's SHA-256 checksum (writes the PyInstaller `.spec` into `build/`).

---

## Default Save Location

```text
%LOCALAPPDATA%\Saber\RoadCraftGame\storage\steam\user\<SteamID>\Main\save\SLOT_0\CompleteSave
```

Close RoadCraft before saving changes so the game does not overwrite your edits.

---

## Project Layout

```text
Roadcraft Save Editor/
├── main.py                  # Entry point, window shell, auto-updater, save/load wiring
├── config.py                # User settings (~/.roadcraft_editor/config.json)
├── constants.py             # Labels, difficulty presets, lazy-loaded game catalogs, save detection
├── trucks.py                # Vehicle catalog, categories, rarity, thumbnail rendering
├── style.py                 # Dark theme palette, QSS, typography
├── utils.py                 # AppData / _MEIPASS resource resolution, JSON loader
├── assets/
│   └── ui/                  # Static app graphics (background, logo, icon, arrows)
├── panels/
│   ├── common.py            # Shared widgets (toggles, icons, scroll panels, progress)
│   ├── home.py              # Home dashboard & detected save slots
│   ├── trucks.py            # Trucks list, filters, stat bars & garage controls
│   ├── maps.py              # Maps tab, minimap preview, resources & building strip
│   ├── objectives.py        # Per-map Objectives Editor dialog
│   ├── customization.py     # Profile, career stats, Skip Tutorial, logo & livery pickers
│   ├── customization_art.py # Logo/livery tinting and preview composition
│   └── settings.py          # Difficulty, Settings & Backup Manager
├── lib/
│   ├── save_codec.py        # SSF1 / zlib / LZ4 codec, MD5 verification, atomic writes & backups
│   ├── save_stats.py        # Career stats, fog of war, building actors & SSL helpers
│   ├── map_objectives.py    # Per-map SMBH block parser & writer
│   ├── objective_names.py   # Objective title/category resolver
│   ├── background.py        # Worker thread helper for non-blocking I/O
│   └── game_process.py      # Running RoadCraft process check (Windows)
├── game_data/               # Extracted JSON catalogs + game_data/images/
└── scripts/
    ├── extract_data.py      # Extract JSON catalogs from game PAKs
    ├── extract_images.py    # Extract PNGs & SVGs from game PAKs
    ├── build_exe.py         # PyInstaller release builder
    └── lib/                 # PAK/PCT/BSVG extraction helpers
```

---

## License & Disclaimer

Licensed under the [MIT License](LICENSE) (see `LICENSE` for third-party notices).

This is an independent open-source community tool and is not affiliated with RoadCraft, Saber Interactive, or Focus Entertainment. Automatic backups are created before saving, but keeping your own copy of important saves is always recommended.
