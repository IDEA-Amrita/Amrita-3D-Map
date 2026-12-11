# East sector v3 - offline reference generator

Standalone Python generator (no Blender) used to prototype the east residential/lab sector
(Kashyapa side, Bhrigu, cycle shed + labs, Yagnavalkya + mess, Vyasa, pond, roads, trees).
It writes a textured `.glb` with its own local frame, so it is NOT wired into the site build:
the production export drops UVs/textures and has a 240k-triangle / 1.5 MB budget.

What actually ships in the pipeline from this work: `pipeline/heroes/east_sector.py`
(pond + palm grove), the road changes in `pipeline/overrides.json`, and the Kashyapa
position/scale in `pipeline/hero_models/kashyapa_complex.json`.
Use this folder as a reference for facade detail, colours and layout when upgrading
Bhrigu, Vyasa or Yagnavalkya as hero modules. Positions in the repo frame were derived
from Google Earth screenshots (0.394 m/px) tied to OSM building centres (~5-10 m accuracy).
The `c_*.png` files are renders of the current in-pipeline result.
