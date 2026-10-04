# TASER1 — 3D Model Project

## Concept

A handheld sparking device (non-harmful taser / igniter) designed to be 3D printed.
The enclosure houses three electrical components in a pistol-grip-style handle.
All geometry is generated programmatically via `script3D.py` (Blender Python API).

## Components

| # | Component | Dimensions (mm) | Notes |
|---|-----------|-----------------|-------|
| 1 | 4× AAA battery box | 47 × 62 × 11 | Two output pins |
| 2 | Step-up transformer | 62 × 20 × 20 | 2-wire input, 2-wire output |
| 3 | Button | — | Soldered in series between battery box and transformer |

Circuit: batteries → button → transformer → spark output pins.

## Physical Layout

Assembly (glued + soldered before inserting):
- Battery box and transformer are glued together: transformer sits on the 47×62mm face of the battery box, 62mm sides aligned.
- Combined footprint: 62mm (height) × 47mm (width) × 31mm (depth stack). Minimum depth with wires: 36mm.
- Button (circular rocker, https://www.laskakit.cz/prepinac-kolebkovy-3a-250vac-kruhovy/) is soldered in series and mounts on the **back face** (thumb side).
- Output electrodes protrude from the **top** of the device.
- Finger grooves are on the **front face**.

Handle axis convention (as in script):
- X = width (side to side)
- Y = depth (front to back; front = fingers, back = thumb/button)
- Z = height (bottom = grip base, top = electrodes)

> **Note (kept for history):** The sections from here down to "Files" describe the
> ORIGINAL project-start plan. They are intentionally left unchanged as a record of
> where we started. For what the model actually looks like now and why it changed,
> see **Change Log & Decision History** at the bottom.

## 3D Model Requirements

- Shell split along the largest face (the 53mm × 130mm XZ face) → left/right halves screwed together for assembly access.
- Internal cavities matching component dimensions + clearance tolerance (~0.3 mm per side).
- Finger grooves on the front face (+Y) for grip.
- Rounded outer edges (bevel) for comfortable hold and print quality.
- Circular hole on the back face (−Y) for the rocker button.
- Two output pin holes at the top (+Z) for the spark electrodes.

## Handle Dimensions

| Parameter | Value | Reason |
|-----------|-------|--------|
| Width (X) | 53 mm | 47mm battery box + 3mm walls each side |
| Depth (Y) | 42 mm | 36mm min component depth + 3mm walls each side |
| Height (Z) | 130 mm | 62mm components + grip + electrode area |
| Wall thickness | 3 mm | Minimum for FDM print strength |

## Scripting Approach

File: `script3D.py` — runs inside Blender (Scripting workspace or via `blender --python`).

### Current state (as of project start)
- Generates a rounded handle block (50 mm × 100 mm × 150 mm approx).
- Four horizontal finger grooves cut into the front face via Boolean difference.
- Edge Split modifier for smooth shading without SubSurf artifacts.
- No internal cavities, no component slots, no button hole, no output pins yet.

### Planned steps
1. Add internal cavity for battery box (47 × 62 × 11 mm + clearance).
2. Add internal cavity for transformer (62 × 20 × 20 mm + clearance).
3. Cut button hole into the shell surface.
4. Cut two output pin holes at the top.
5. Optionally split into printable top/bottom halves with snap-fit or screw posts.

## Decisions

- **Python scripting over manual modeling** — fully parametric, easy to tweak dimensions.
- **Bevel before Boolean** — bevel applied first to avoid distortion at groove cuts.
- **No SubSurf** — causes pinching artifacts on Boolean-cut geometry; dropped.
- **Edge Split for shading** — works across Blender versions (auto-smooth removed in 4.1+).
- **EXACT Boolean solver** — more reliable than FAST for curved cutters.

## Files

| File | Purpose |
|------|---------|
| `script3D.py` | Blender Python script — all geometry lives here |
| `untitled.blend` | Blender save file (manual reference / viewport preview) |
| `CLAUDE.md` | This file — project documentation |

---

# Change Log & Decision History

A running record of what we changed, **why**, and **what it was meant to achieve**.
Newest entries at the bottom. Nothing above is deleted — this section is the
source of truth for the *current* state.

## 2026-06 — Electronics changed

- **Changed:** battery from a 4×AAA box → a single **9V battery**.
  **Why:** simpler, smaller, one part instead of a box + cells.
  **Achieves:** smaller component stack, less internal volume needed.
- **Button wiring decided:** the rocker button is a 2-pin SPST, wired **in series
  on the + line** between battery and transformer. It has no polarity (the 2 pins
  are interchangeable). The 240V AC / 10A·6A·1A rating on the buttons is irrelevant
  to a 9V DC circuit — so we pick the **smallest button that physically fits**.
  **Achieves:** button choice driven by size, not electrical rating.
- Circuit unchanged in principle: battery → button → transformer → spark electrodes.

## 2026-06 — Handle geometry evolved well beyond the original plan

- **Open +X face instead of a left/right split.** The largest face (the YZ side)
  is left fully open and will be closed by a **screwed cover plate**.
  **Why:** the largest opening = easiest insertion of the glued component stack.
  **Achieves:** assembly access without splitting the whole shell in two.
- **Corner screw bosses added (STEP 7).** Four blocks in the interior corners, flush
  with the open +X face, running full-depth in X.
  **Why:** the cover plate needs something to screw into.
- **Front wall thickened to 20 mm (`wall_front`), other walls 3 mm (`wall`).**
  **Why:** the finger grooves cut ~10 mm deep into the front face and need solid
  material behind them. `wall_front` must always stay **> `groove_cut_depth`**.
  (Note: the `wall` comment still says "2mm" but the value is now 3 mm.)

## 2026-06 — Electrode horns (the big design effort)

- **Evolved:** straight cylinder pins → bezier arcs → **curved tapering "horn"
  tubes** that grow out of the top face and lean toward each other, leaving a spark
  gap between the tips (STEP 6).
  **Why:** wanted a futuristic look where the prongs appear to grow organically out
  of the body rather than being stuck-on cylinders.
  **How:** each horn is a bezier curve with `bevel_depth` (round cross-section),
  a radius taper (wide base → fine tip), and an X-stretch into an ellipse to fill
  the width. A second bezier tube is subtracted as the **internal wire bore**,
  routing the electrode wire from the cavity up to each tip.
- **Lesson learned / gotcha (important for future tweaks):** a *fat* swept tube on a
  *curved* path **self-intersects** when the tube radius exceeds the path's bend
  radius. An EXACT boolean union with a self-intersecting cutter **deletes the whole
  mesh** (we hit this — "everything disappeared except the screw bosses").
  **Rule:** keep the horn fat only where it is nearly straight, and slim where it
  curves. The current single-tube horn (mild taper, `horn_base_radius ≈ 0.0195`)
  is in the safe regime.

## 2026-06 — STL export looked faceted (polygons instead of circles)

- **Realization:** the smooth look in the Blender viewport is *fake* — it comes from
  `shade_smooth` + the Edge Split modifier, which only change shading normals, not
  geometry. **STL stores raw triangles only**, so the export shows the true polygon
  count. No export setting can add roundness that isn't in the mesh.
  **Fix:** increase the *actual* geometry resolution — `bevel_segments` (raised to
  16), cylinder `vertices=32`, and the tube `bevel_resolution`.
  **Achieves:** round-looking curves in the printed part, not just in the viewport.

## 2026-06 — Global uniform scale (current sizing method)

- **Changed:** instead of editing every dimension to shrink the model, we now
  **build the whole model at full size (150 mm tall) and scale the FINISHED single
  mesh by one coefficient** (`STEP 7.5`).
  `MODEL_SCALE = target_height / handle_height` → currently `0.090 / 0.15 = 0.6`.
  **Why:** the horns/bores have **hardcoded bezier handle offsets** (0.005, 0.007,
  0.012 …). Multiplying only the *parameter variables* would leave those offsets at
  full size and **desync the tubes**. Scaling the merged mesh scales *everything*
  (walls, grooves, horns, bores, bevels) by the exact same ratio.
  **Achieves:** re-target the entire model from **one knob** — `target_height` on
  **line 305** — with no risk of proportions drifting.
- **Side effects to watch:** at 0.6×, walls become ~1.8 mm and the wire bores shrink
  too. Components do **not** scale — so always re-check that the (now smaller)
  cavity still fits the 9V battery + transformer before printing.

## Current dimensions (authored → printed)

| Parameter | Authored (full size) | Printed (×0.6) |
|-----------|----------------------|----------------|
| Width (X) | 45 mm | 27 mm |
| Depth (Y) | 90 mm | 54 mm |
| Base block height (Z) | 150 mm | **90 mm** (target) |
| Wall (general) | 3 mm | 1.8 mm |
| Front wall | 20 mm | 12 mm |
| Groove radius | 19 mm (`groove_radius = 0.019`) | 11.4 mm |

*(All groove/horn/wall numbers in the PARAMETERS block are at full size; the global
scale multiplies them by `MODEL_SCALE` in the final part.)*

## Status: done vs. still planned

- **Done:** rounded shell, finger grooves, hollow interior, open +X face, corner
  screw bosses, curved electrode horns + wire bores, global scale, smooth shading.
- **Still planned:** button hole in the back (−Y) face, actual electrode pin holes /
  fitment at the tips, the screwed **cover plate** model, and a final
  component-fit check against the scaled cavity.
