# Amrita Campus 3D Map

An interactive 3D map of **Amrita Vishwa Vidyapeetham, Coimbatore (Ettimadai)**, built for students, staff and visitors. Search for a building, get walking directions across the hillside campus, take a guided tour and see the campus lit for any time of day, all in the browser.

**[Open the live map](https://amrita-3dmap.vercel.app)** · [Quick start](#quick-start) · [Rebuilding the 3D model](#rebuilding-the-3d-model) · [Contributing](#contributing)

![Aerial render of the campus: AB-2, the Central Library and the surrounding hostels against the Western Ghats](docs/images/hero.jpg)

---

## Contents

- [Features](#features)
- [Using the map](#using-the-map)
- [Architecture](#architecture)
- [Quick start](#quick-start)
- [Rebuilding the 3D model](#rebuilding-the-3d-model)
- [Project structure](#project-structure)
- [Extending the map](#extending-the-map)
- [Quality standards](#quality-standards)
- [Contributing](#contributing)
- [Deployment](#deployment)
- [Troubleshooting](#troubleshooting)
- [Data sources and attribution](#data-sources-and-attribution)
- [License](#license)

## Features

| | |
| --- | --- |
| **Search and building details.** Find academic blocks, hostels, canteens and sports facilities. Building cards show what is inside, floor counts, floor guides and the walk from the Main Gate. | **Walking directions.** Routes follow campus paths, account for the terrain and report time, distance, climb and step-by-step instructions. |
| ![Building card for Academic Block 2](docs/images/building-card.jpg) | ![Walking directions from the Main Gate to Academic Block 3](docs/images/directions.jpg) |
| **Guided tours.** Narrated stops for freshers' orientation, parents' visits, sports and fitness, and a food trail, with autoplay. | **Time of day.** The sun follows Indian Standard Time, with presets for sunrise, midday, golden hour and night. Windows and streetlamps light up after dark. |
| ![Freshers' orientation tour at Academic Block 3](docs/images/tour.jpg) | ![The Main Canteen at night](docs/images/night.jpg) |
| **Real landmarks.** Buildings, gardens, courts and gates are modelled from site photographs and satellite imagery. | **Living scenery.** Palms, shade trees and bushes, flowing water, and a sky with clouds, stars and moon. |
| ![The Main Canteen and Amriteshwari Hall](docs/images/canteen.jpg) | ![The Nataraja fountain and gardens in front of Academic Block 2](docs/images/ab2-gardens.jpg) |

Also included:

- **Shareable links** to any building, route or tour stop.
- **Locate me**, to show your position on campus and start a route from it.
- **Campus directory**, plus saved and recently viewed places.
- **Phone and desktop layouts**, with touch controls and a large-text option.
- **Adaptive graphics** that step down on slower devices and calm motion when the system asks for reduced motion.
- **Privacy:** your location, saved places and recent places stay on your device.
- **Meet the Makers** (`/makers`), crediting the student team and iDEA club behind the map.

## Using the map

### Voice guide

Tap the waveform button beside search, allow microphone access and say “Take me to AB three” or “Guide me to the library”. Confirm the place by tapping its name. Choose **My location** for live walking cues or **Main Gate** for a preview. The guide defaults to Main Gate until it has a campus GPS fix. In preview mode use the back arrow, **Repeat** and **Next** to review each step. Any walking route also has a voice control for typed destinations.

Keep the map open and allow location access for live guidance. The guide uses the nearest mapped path and announces upcoming turns. Follow campus signs and check crossings yourself. GPS can be inaccurate near buildings.

Use HTTPS or localhost. Browser speech recognition may process audio online. The guide uses Indian English, campus aliases and, when already available, the browser’s on-device language model. No API key is required. Type if microphone access is unavailable. Spoken output depends on browser speech synthesis.

**Try the canteen demo** by opening the waveform button and choosing **I’m hungry**. The app compares routes to mapped canteens from your active GPS position or previews the walk from Main Gate. Tap the mic again and say “Yeah, let’s go”, type your reply and press Enter, or tap the confirmation button. This example uses local rules and browser speech. It works without a paid voice session.

### Optional Gemini Live pilot

To enable multi-turn speech, set both server variables in `web/.env.local` for local development or the hosting provider’s secret settings for a deployment.

- `GEMINI_API_KEY` is a server-side key for an API project with access to `gemini-3.1-flash-live-preview`. Check your Google AI Studio quota and billing settings. Google may use free-tier audio and place results to improve its products. Avoid sharing personal details.
- `VOICE_ACCESS_CODE` is a separate long, random pilot passcode. Generate one with `openssl rand -hex 24`. Only give this code to trusted testers. Never enter an API key in the browser.

Restart `npm run dev` in `web/` or rebuild with both values present at build and runtime. With both set, the app requires a Next.js server (`npm run build && npm start` or a Next.js deployment on Vercel). Without them the build exports static files under `out/` and omits the live chat control.

Tap the waveform button, choose **Main Gate** or enable on-campus GPS, expand **Talk to Gemini Live**, enter the pilot code and start talking. The Next.js API exchanges the key for a single-use Gemini Live token. The browser sends audio directly to Google over a secure WebSocket. The browser answers model requests with campus place names, identifiers and route estimates. The guide uses the starting point at connection time for suggestions. When a route starts, the session closes and browser speech handles walking cues. Mute and unmute with the central microphone. The countdown continues while muted. Chat ends when dismissed or after 90 seconds.

This shared code is for a private pilot. Before public access, replace it with user authentication, enforce server-side rate and usage limits, and monitor API spending. Run `node --test tests/*.test.mjs` in `web/` with Node 24 for the voice tests.

### Controls

| Action | Mouse and keyboard | Touch |
| --- | --- | --- |
| Move | Drag, `W` `A` `S` `D` or arrow keys | Drag with one finger |
| Zoom | Scroll, `+` or `-` | Pinch |
| Rotate and tilt | Right-drag or `Shift` + drag; `Q` / `E` to rotate | Twist or drag with two fingers |
| Search | `/` or `Ctrl` + `K` | Tap the search bar |
| Step through a tour | `←` `→`, `Space` for autoplay | Tour buttons |
| Close a panel | `Esc` | Close button |

**Settings** holds the time of day, fog, shadows, Performance mode, text size and a controls reminder.
Performance mode temporarily selects Low graphics, turns off dynamic shadows and effects, and remembers your choice on this device. Turning it off restores your graphics and shadow preferences.

The viewer reduces 3D resolution during movement and restores it when the camera settles. It pauses drawing at rest unless a route or location indicator is animating. Reduced motion and Performance mode keep those indicators static.

### Shareable links

| Link | Opens |
| --- | --- |
| `?b=central-library` | A building's details |
| `?from=main-gate&to=ab-3` | Walking directions (`from=me` starts from your location) |
| `?tour=food&stop=2` | A tour at a given stop, counted from 1 |

For example: <https://amrita-3dmap.vercel.app/?from=main-gate&to=ab-3>

### Inspector mode (`?debug=1`)

Add `?debug=1` to the address to turn on the toolkit used to check and correct the map:

- **Inspect** a building, bridge or sports area to see its OpenStreetMap or Overture ID, floors and dimensions, and copy a ready-made `pipeline/overrides.json` snippet.
- **Compare with satellite imagery** using an adjustable overlay, a top-down camera and see-through buildings.
- **Trace a missing building** by clicking its corners on the imagery, then copy the `custom_buildings` entry.

## Architecture

The project has two halves. A Python and Blender **pipeline** turns map data and hand-written landmark code into a compact 3D model. A Next.js **viewer** displays it. The generated files are committed to Git, so **working on the viewer needs neither Python nor Blender**.

```mermaid
flowchart LR
    subgraph Sources
        OSM[OpenStreetMap]
        OV[Overture Maps]
        DEM[Elevation grid]
        REF[Site photos and satellite references]
    end
    subgraph Pipeline["pipeline/ (Python + headless Blender)"]
        BUILD[build_scene.py]
        HEROES[heroes/ and hero_models/]
        GRAPH[build_graph.py]
    end
    subgraph Assets["web/public/"]
        GLB[models/campus.glb]
        JSON[data/*.json]
    end
    VIEWER["web/ (Next.js + React Three Fiber)"]

    OSM --> BUILD
    OV --> BUILD
    DEM --> BUILD
    REF -.guides.-> HEROES
    HEROES --> BUILD
    BUILD --> GLB
    BUILD --> JSON
    OSM --> GRAPH --> JSON
    GLB --> VIEWER
    JSON --> VIEWER
```

| Layer | Technology |
| --- | --- |
| Viewer | Next.js 16 (App Router), React 19, TypeScript |
| 3D rendering | Three.js with React Three Fiber and Drei |
| Styling and icons | Tailwind CSS 4, Lucide |
| Sun position | SunCalc |
| Model build | Blender 5.3 (headless), Python 3.13 |
| Geometry and data | Shapely, NumPy, Requests, DuckDB, Pillow |

### Generated files

| File | Contents |
| --- | --- |
| `models/campus.glb` | Draco-compressed model: terrain, roads, buildings and landscaping |
| `data/campus_meta.json` | Building names, categories, floors, positions and bounds |
| `data/walk_graph.json` | Terrain-aware walking network used for directions |
| `data/trees.json` | Palms, trees and bushes, drawn by the viewer as instances |
| `data/streetlamps.json` | Streetlamp positions along the roads |

## Quick start

You need [Node.js](https://nodejs.org/) 20.9 or newer and Git.

```bash
git clone https://github.com/IDEA-Amrita/Amrita-3D-Map.git
cd Amrita-3D-Map/web
npm install
npm run dev
```

Open <http://localhost:3000>.

| Command (run in `web/`) | Purpose |
| --- | --- |
| `npm run dev` | Development server with hot reload |
| `npm run lint` | ESLint checks |
| `node --test tests/rendering.test.mjs` | Check adaptive quality and static mesh batching with Node 22.18+ |
| `npm run build` | Production build |

## Rebuilding the 3D model

This is only needed after changing anything in `pipeline/`. The commands below are for Windows PowerShell, run from the repository root.

### Prerequisites

- [Blender 5.3](https://www.blender.org/download/)
- Python 3.13, the same version Blender 5.3 bundles, so that compiled packages load inside Blender

### One-time setup

```powershell
python -m venv pipeline\.venv
```

```powershell
pipeline\.venv\Scripts\pip.exe install -r pipeline\requirements.txt
```

### Build

Let Blender see the packages in the virtual environment:

```powershell
$env:PYTHONPATH = "$PWD\pipeline\.venv\Lib\site-packages"
```

Build the model and its data files:

```powershell
& "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe" --background --python-use-system-env --python-exit-code 1 --python pipeline\build_scene.py
```

Check the size budgets:

```powershell
pipeline\.venv\Scripts\python.exe pipeline\verify_budget.py
```

Rebuild the walking network:

```powershell
pipeline\.venv\Scripts\python.exe pipeline\build_graph.py
```

`build_scene.py` runs the budget check itself and exits with code 1 if it fails, even though the model has been written.

### Refreshing source data (optional)

The downloaded data is committed, so a normal build works from it. Refresh it only when you want newer map data, and review the differences before committing.

```powershell
pipeline\.venv\Scripts\python.exe pipeline\fetch_osm.py
```

```powershell
pipeline\.venv\Scripts\python.exe pipeline\fetch_overture.py
```

```powershell
pipeline\.venv\Scripts\python.exe pipeline\fetch_elevation.py
```

### Visual checks

Fetch a satellite reference for a building:

```powershell
pipeline\.venv\Scripts\python.exe pipeline\fetch_ref_sat.py --target ab2
```

Render it from the model, to compare:

```powershell
& "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe" --background --python-use-system-env --python pipeline\render_check.py -- --target ab2
```

Use `--target overview` for the whole campus. Renders are written to `pipeline\renders\`.

## Project structure

```text
.
├── pipeline/                 # Model and data build (Python + Blender)
│   ├── build_scene.py        # Main build: terrain, roads, buildings, export
│   ├── build_graph.py        # Walking network
│   ├── merge_roads.py        # Road surfaces, kerbs and streetlamps
│   ├── verify_budget.py      # Triangle and file-size limits
│   ├── render_check.py       # Headless verification renders
│   ├── config.py             # Coordinates, paths and limits
│   ├── overrides.json        # Hand-curated corrections to map data
│   ├── heroes/               # One module per landmark or area
│   ├── hero_models/          # Shared geometry kits and detailed buildings
│   ├── data/                 # Cached map and elevation data
│   └── refs/                 # Reference imagery and source notes
├── web/                      # Viewer (Next.js)
│   ├── public/               # Generated model and data, images, decoders
│   └── src/
│       ├── app/              # Page, layout and app manifest
│       ├── components/       # 3D scene and interface
│       ├── data/             # Tour stops, building details, outdoor places
│       ├── lib/              # Routing, search, lighting, links
│       └── types/            # Shared TypeScript types
├── docs/images/              # Screenshots used in this README
├── CLAUDE.md, GEMINI.md      # Rules for AI coding assistants
└── .agents/                  # Visual QA workflow
```

## Extending the map

### Add a landmark

Create `pipeline/heroes/<landmark>.py` with a `build_hero(context)` function. The build discovers it automatically:

```python
def build_hero(context: dict) -> None:
    terrain = context["terrain"]            # ground heights
    material = context["mat_hero_accents"]  # shared vertex-colour material
    # create the landmark's geometry here
```

Modules run in alphabetical order, and files starting with `_` are skipped. Use an existing module such as `heroes/ab2_front_garden.py` as a pattern, and take water colours from `water_colours.py` so that ponds and fountains ripple in the viewer.

### Correct map data

Edit `pipeline/overrides.json` instead of hard-coding fixes:

| Key | Use |
| --- | --- |
| `rename_or_retag` | Names, categories and floor counts |
| `exclude_ids` | Footprints to leave out |
| `shift_footprints` | Buildings that sit in the wrong place |
| `custom_buildings` | Buildings missing from the source data |
| `custom_roads` | Roads and paths missing from the source data |
| `bridges`, `footbridges` | Skybridges and footbridges |
| `compound_walls` | Boundary walls |
| `building_entrances` | Front doors that walking routes should use; run `pipeline/build_graph.py` afterwards |

### Add a tour stop

Edit `web/src/data/tourStops.ts`. This needs no model rebuild.

## Quality standards

### Performance budgets

The map must stay usable on phones.

| Measure | Limit |
| --- | --- |
| Triangles | 320,000 |
| `campus.glb`, Draco-compressed | 2,560 KB |
| Interactive `BLDG_*` objects | 90 |

Run `verify_budget.py` after any change to geometry, terrain, roads or materials.

> **Current status (December 2026):** the committed model is within the file-size limit but above the triangle limit, at about 348,000. New work should not add to the gap.

### Faithfulness to the campus

- Warm cream stucco, weathered-concrete flat roofs with solar panels, and terracotta trim, with pitched roofs only where the real building has them.
- Real floor counts, open inner courtyards and tropical planting against the Western Ghats.
- References must show the **Ettimadai** campus, not another Amrita campus.
- Check the satellite image before modelling, and a render after it.

The full rules are in [GEMINI.md](GEMINI.md).

## Contributing

Never push directly to `main`. Branch from it and open a pull request.

```bash
git checkout main
git pull origin main
git checkout -b feat/your-task-name      # prefixes: feat/, data/, 3d/, fix/, docs/
git add <your-files>
git commit -m "feat: concise summary of your change"
git push -u origin feat/your-task-name
```

Before opening the pull request:

- Run `npm run lint` and `npm run build` in `web/`.
- For model changes, run the budget check and include before and after renders.
- Say where positions or details were estimated.

### Code ownership

Splitting ownership keeps parallel branches from colliding.

| Role | Owns | Notes |
| --- | --- | --- |
| 3D pipeline lead | `pipeline/build_scene.py`, `pipeline/hero_models/`, `merge_roads.py`, `terrain_utils.py`, `verify_budget.py`, `web/public/models/campus.glb` | Only the pipeline lead rebuilds and commits `campus.glb` |
| Frontend | `web/src/**`, except `data/tourStops.ts` | Scene, panels, search, directions and inspector |
| Campus data and routing | `pipeline/overrides.json`, `pipeline/build_graph.py`, `web/src/data/tourStops.ts`, `walk_graph.json` | Metadata, floors, bridges, tours and routing |

> `campus.glb` is a binary file and cannot be merged by hand. If two branches both change the model, merge one, update the other from `main`, and rebuild.

## Deployment

The viewer is hosted on Vercel at <https://amrita-3dmap.vercel.app>. Pull requests receive their own preview deployment, linked from the pull request page. The committed model and data are served as static files, so deployment runs no Python or Blender.

## Troubleshooting

| Problem | Fix |
| --- | --- |
| `ModuleNotFoundError: No module named 'shapely'` during a Blender build | Set `PYTHONPATH` as shown above and pass `--python-use-system-env` |
| Build exits with code 1 after writing the model | Read the budget summary at the end of the log. A traceback means a real error |
| Merge conflict in `campus.glb` or `web/public/data/` | Take one side, then rebuild from the merged `pipeline/` sources |
| Model changes not visible in the browser | Rebuild, then hard-refresh the page |

## Data sources and attribution

- Map data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), available under the ODbL.
- Additional buildings and places from [Overture Maps](https://docs.overturemaps.org/attribution/).
- Elevation from [Open-Meteo](https://open-meteo.com/).
- Satellite imagery from Esri World Imagery, used as a modelling reference and in inspector mode.
- Landmark details from photographs and videos taken on campus.

The Amrita name and emblem belong to Amrita Vishwa Vidyapeetham.

## License

This repository does not yet include a license file. Please ask the maintainers before reusing its code or assets.
