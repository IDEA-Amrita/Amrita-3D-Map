# Amrita Vishwa Vidyapeetham, Coimbatore (Ettimadai) — AI Agent Building Context Knowledge Base

> **Purpose:** Drop-in context document for the Amrita 3D Campus Map AI agent (`amrita-3dmap`). Runtime subset is compiled into `web/src/data/campusContext.ts`.
>
> **Coordinate Convention (`campus_meta.json`, Three.js world meters):** Origin `(0E, 0S)` ≈ `(10.9027°N, 76.9006°E)` near central campus (between Gargi Bhavanam and Ashram Office). `+X` = East, `-X` = West, `+Z` = South, `-Z` = North.
>
> **Dietary & Ground-Truth Note:** All canteens and hostel messes on the Ettimadai campus serve **pure vegetarian food**. Hostel messes primarily serve resident students, whereas public canteens (**Sopanam**, **Samudra**, **Prasada**, and the **Night Canteen**) serve all students, staff, and visitors.

---

## Quick Agent Routing Guide: Food Detours & Multi-Stop Logic

| User's Destination | From **South / Main Gate / Maitheyi / East Hostels** | From **North-West / AB-2 / AB-3 / Adithi / West Hostels** | From **North-East / ASB / CIR / AB-4 / Bhrigu** |
| :--- | :--- | :--- | :--- |
| **AB-1 (`way/380925364`)** | **Main Canteen / Sopanam** (`115 m` SE) | **IT Canteen / Samudra** or **Sopanam** on arrival | **MBA Canteen / Prasada** or **Sopanam** |
| **AB-2 (`way/380702789`)** | **Sopanam** or **Prasada**; **Samudra** (`111 m` NW via footbridge) | **IT Canteen / Samudra** (`111 m` NW via footbridge) | **MBA Canteen / Prasada** (`423 m` E) |
| **AB-3 (`way/380829415`)** | **Prasada** or **Samudra** (`145 m` S) | **IT Canteen / Samudra** (`145 m` S) | **Prasada** early or **Samudra** near AB-3 |
| **AB-4 (`custom/academic-block-4`)** | **Sopanam** or **Prasada** (`218 m` W) | **MBA Canteen / Prasada** (`218 m` W) | **MBA Canteen / Prasada** (`218 m` W) |
| **ASB (`way/380829759`)** | **MBA Canteen / Prasada** (`50 m` E) | **Samudra** or **Prasada** on arrival | **MBA Canteen / Prasada** (`50 m` E) |
| **Aerospace / Lab 2 / South Lab** | **Sopanam** (`279–311 m` SW) | **Prasada** (`299–328 m` NW) | **Prasada** (`299 m` NW) |
| **Late-Night (West Hostels)** | **Night Canteen** (SE corner of Agasthya / S of Gauthama) | **Night Canteen** | Check hostel mess/kiosk hours |

---

## Core Entities & Disambiguation Summary

- **Academic Blocks:**
  - `way/380925364` — **AB-1 (School of Engineering)**: 4F (`14.4 m`), SE `(244E, 238S)`. Mech, Aero, Civil, Chem, Student Affairs & Admissions. **Ignore stale OSM tag `"Amrita School of Business"`.**
  - `way/380702789` — **AB-2**: 4F (`14.4 m`), NW `(-238E, -168S)`. ECE, EEE, Physical Sciences, Sandeepani Hall. Skybridge to Central Library (`77 m E`); covered footbridge to IT Canteen / Samudra (`111 m NW`).
  - `way/380829415` — **AB-3**: 4F (`14.4 m`), far NW `(-336E, -398S)`. School of Computing (CSE/IT) & International School of Law. `125 m W` of Swimming Pool; `145 m N` of IT Canteen / Samudra.
  - `custom/academic-block-4` — **AB-4 (School of AI)**: 5F (`17.8 m`), NE `(400E, -212S)`. `218 m E` of MBA Canteen / Prasada; `221 m NE` of Main Sports Ground; `186 m W` of Bhrigu Bhavanam.
  - `way/380829759` — **ASB (Amrita School of Business / MBA Block)**: 4F (`14.4 m`), N-central `(135E, -198S)`. `50 m W` of MBA Canteen / Prasada; `111 m S` of CIR.
  - `way/380829757` — **CIR (Corporate and Industry Relations)**: 3F (`10.8 m`), `(148E, -309S)`. Placements & corporate recruitment.
  - `way/380925379` — **Aerospace Hangar** (`MiG-23`, `Kamov Ka-25` helicopter), `way/380925380` — **Lab 2 (Robotics/Mechatronics)**, `custom/aerospace-labs-south` — **Aerospace South Block**.
  - `way/380926299` — **Chemical Labs & Foundry / No. 5 SAE Shed (Amrita Racing)**, `way/380926300` — **Lathe & Mechanical Workshops**.
  - `way/380829419` — **Amrita Automotive Research & Testing Centre** (OSM typo `"Automative"`), `way/380829418` — **Fabrication Workshop**.

- **Dining (Pure Veg):**
  - `way/546394562` — **Main Canteen (`Sopanam`)** (`348E, 286S`) — primary SE canteen.
  - `way/1080744354` — **IT Canteen (`Samudra`)** (`-303E, -257S`) — NW canteen near AB-2/AB-3/Library.
  - `way/380829760` — **MBA Canteen (`Prasada` / `ASB Canteen`)** (`182E, -217S`) — NE canteen (`50 m E` of ASB).
  - **Night Canteen** (hero landmark, SE corner of Agasthya / S of Gauthama — not a `BLDG_*` ID yet).
  - Resident messes: **Ganga Mess / Staff Mess** (GF of Amriteshwari Hall `way/380925370`), **KB Mess / Yagnavalkya Mess** (`way/380925373`), **Agastya/Gautama Mess** (`way/380829422`).
  - **DO NOT route hungry users to:** `way/380702809` / `way/380702810` (**Central Kitchen**) or `overture/5d5587c9-1c1` (**Ashram Annex & Coconut Store**).

- **Services, Libraries, Halls & Sports:**
  - `way/380702790` — **Central Library** (`-164E, -192S`, 3F + basement, glass pyramid atrium, skybridge to AB-2).
  - `way/380925370` — **Amriteshwari Hall** (auditorium + Ganga Mess GF).
  - `way/380829758` — **Amrita Pandal** (convocation/events).
  - `way/380926301` — **Anokha Hub** (festival hall / parcel pickup).
  - `way/380702842` — **Amenity Complex, General Store & Amrita Clinic** (24h pharmacy, doctor, stationery; Ambulance Yard `overture/92ed51bd-ee0` behind it).
  - `way/531088187` — **Office Building, Dhanlaxmi Bank & Post Office** (inside Main Gate; separate **SBI ATM kiosk** at AB-1 north courtyard).
  - `hero/main-gate`, `hero/security-office`, `hero/students-parking`, `hero/visitor-parking` — Main entrance precinct.
  - `way/531394576` — **Amrita Ashram (Campus Temple)**.
  - `place/main-ground` (**Main Sports Ground**), `place/tennis-courts` (**Tennis Courts**), `place/swimming-pool` (**Olympic Swimming Pool**), `place/yagnavalkya-courts` (**Yagnavalkya Courts**), `way/531088134` (**Amrita Boys Gym / PE**), `way/380829426` (**Arogya Sadhanam** — OSM typo `"Aroyga"` — gym + indoor badminton).

- **Hostels:**
  - **Boys:** `Kashyapa Bhavanam` (`600E, -52S`, hero GLB), `Bhrigu` (`custom/bhrigu-bhavanam-*`), `Yagnavalkya` (`way/380925366` — ignore stale Mass Comm tag), `Nachiketas` (`way/380925368`), `Vyasa Maharishi` (`way/380925375`), `Agasthya` (`way/380829421`), `Gauthama` (`way/380829420` — ignore stale Mass Comm tag), `Vasishta` (`way/380829425`).
  - **Girls:** `Gargi` (`way/380702791`), `Maitheyi`/`Maitreyi`/`Mythreyi` (`way/380702807`), `Adithi`/`Aditi` (`way/1256941484`).
  - **Unconfirmed:** `custom/hostel-south-of-nataraja` (*New Hostel*), `way/380829429` (*Hostel* between Library & ASB).
  - **Guest / Staff:** `way/380829427` (*Amrita Guest House*), `way/380702798`/`799` (*Staff Quarters*).

- **Spelling Variants:** `Arogya`/`Aroyga`, `Automotive`/`Automative`, `Maitheyi`/`Mythreyi`/`Maitreyi`, `Agasthya`/`Agastya`, `Gauthama`/`Gautama`, `Kashyapa`/`Kasyapa`, `Adithi`/`Aditi`, `Yagnavalkya`/`Yagnavalkiya`.
- **Never Fabricate:** Exact room numbers, exam hall seating, hostel curfews/fees, or live canteen opening hours — direct users to AUMS or the campus dining portal.
