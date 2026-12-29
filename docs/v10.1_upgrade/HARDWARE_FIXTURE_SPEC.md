# V-Mimic v10.2 — Printable Hardware Fixture & Pointing Mat Specification

> **STATUS: `SIM_VERIFIED_PRINT_SPEC (NOT YET PHYSICALLY PRINTED)`**
>
> Every geometry dimension below is derived directly from the verified MuJoCo station geometry (`src/vmimic_v10/vnpt_station_env.py`, `src/vmimic_v10/kit_studio.py`, `src/vmimic_v10/station_command_routes.py`). No physical FDM print, physical slip test, or real-camera dry-fit has been executed yet.

---

## 1. 3-Slot Kitting Box (`220 × 140 × 17 mm` Inner Cavity)

### 1.1 Exact Geometry & Tolerances
| Parameter | Specification | Simulation Reference / Rationale |
|---|---|---|
| **Inner Cavity Length × Width** | `220.0 × 140.0 mm` (`±0.5 mm`) | `KIT_BOX_HALF_XY = (0.110, 0.070)` m (`vnpt_station_env.py`) |
| **Inner Wall Height** | `17.0 mm` (`±0.3 mm`) | `TRAY_WALL_H = 0.017` m; low enough for unobstructed parallel-jaw entry |
| **Perimeter Wall Thickness** | **`>= 2.5 mm`** (recommended **`3.0 mm`**) | Rigid against `38 N` hard-stop contact without flexing; `>= 6` walls @ `0.4 mm` nozzle |
| **Baseplate Thickness** | `4.0 mm` (`>= 3.0 mm` solid above foot pockets) | Matches `0.0025 m` half-thickness floor + recess margin for anti-slip pads |
| **Outer Envelope** | `226.0 × 146.0 × 21.0 mm` (at `3.0 mm` walls) | Fits standard `235×235 mm` / `250×210 mm` / `256×256 mm` FDM beds in one piece |
| **Mechanical Fit Clearance** | **`0.40 mm`** per mating edge | Printer-agnostic FDM clearance for removable dividers, foot pockets, or 2-piece split |
| **Top Inner Rim Chamfer** | `1.5 mm × 45°` inward bevel | Self-centers minor (`1–2 mm`) placement offsets; zero overhangs > `45°` |
| **Bottom Inner Fillet** | `R 2.0 mm` (optional) | Reduces stress concentration at wall-to-floor junction without lifting items |

### 1.2 Equipment Footprint & Finger-Clearance Budget (3-Item Family Kit)
Catalog footprints from `ITEM_SPECS` (`vnpt_station_env.py`):
- `vnpt_modem`: `72 × 50 × 28 mm` (fragile, `22 N` rolling ceiling)
- `power_adapter`: `52 × 40 × 32 mm` (`34 N` limit)
- `cable_pack`: `48 × 48 × 28 mm` (`30 N` limit)
- `sim_kit` (optional 4th item): `56 × 40 × 22 mm` (fragile, `20 N` rolling ceiling)

Across the `220 mm` inner length:
- Sum of 3-item lengths (`vnpt_modem` + `cable_pack` + `power_adapter`): `72 + 48 + 52 = 172 mm`.
- Remaining inter-item + wall clearance: `48 mm` (`~12 mm` per gap), providing clear vertical entry/exit for `12 mm` thick parallel-jaw fingers (`pad_left`/`pad_right` half-thickness `6 mm`) with zero forced wedging.
- Optional drop-in slot separator ribs (`2.5 mm` wide × `6.0 mm` tall, snap-fit with `0.4 mm` end clearance) may be printed flat separately and inserted only if visual-only slot borders are insufficient.

### 1.3 Anti-Slip Base Retention (`base_slip_mm <= 3.0 mm`)
To prevent tray drift during grasp/place contact (which causes unmodeled pose error):
- **4 Corner Rubber-Foot Pockets** on the underside of the baseplate:
  - Pocket diameter: `Ø16.4 mm` (`0.4 mm` clearance around standard `Ø15.6–16.0 mm × 3.0 mm` Shore 40A–50A silicone/neoprene adhesive bumper pads).
  - Pocket depth: `1.5 mm` (leaving `1.5 mm` proud elastomer contact on the counter and `2.5 mm` solid floor above the pocket).
  - Center inset: `16.0 mm` from each outer corner.
- **Optional Bench Indexing Tabs / M4 Counterbores**: Two `Ø4.4 mm` through-holes (`Ø8.4 mm × 2.5 mm` counterbore) on the outer rim tabs if bolting to a permanent test jig.
- **Acceptance Criterion**: `base_slip_mm <= 3.0 mm` after 10 lateral push cycles at `15 N` on a laminate service counter.

### 1.4 Printer-Agnostic FDM Slicing Parameters
| Setting | Value | Notes |
|---|---|---|
| **Supports** | **OFF** | Pure flat base + vertical walls + `45°` top chamfer — zero support scarring |
| **Nozzle** | `0.4 mm` (or `0.6 mm` draft) | Adjust perimeters so wall thickness remains `>= 2.5 mm` |
| **Layer Height** | `0.20 mm` (`0.28 mm` max for `0.6 mm` nozzle) | Clean top chamfer and rubber-foot pocket floor |
| **Perimeters / Walls** | `>= 6` (`0.4 mm` nozzle) / `>= 4` (`0.6 mm` nozzle) | Solid `2.5–3.0 mm` walls without hollow air gap |
| **Top / Bottom Solid Layers** | `5` top / `5` bottom (`>= 1.0 mm` skin) | Prevents infill telegraphing and pocket punch-through |
| **Infill** | `20%–25%` Gyroid or Cubic | Isotropic stiffness for baseplate |
| **Material & Color** | **Matte PETG** (preferred) or **Matte PLA+** | **Matte Red** (`tray_red`, HSV `H∈[0..10,170..179]`) or **Matte Blue** (`tray_blue`, HSV `H∈[100..128]`). Avoid glossy silk filaments that trigger overhead RGB specular glare. |
| **Brim** | `5 mm` outer brim (optional for PETG) | Prevents corner warping on `226 mm` long edge; deburr cleanly before use |
| **Small-Bed Split (< `230 mm` bed)** | Center dovetail split (`0.4 mm` clearance) | Bond with cyanoacrylate/epoxy on flat glass before applying rubber feet |

---

## 2. A3 Calibrated Pointing Mat (`GET /api/v10/point/mat`)

Matches `src/vmimic_v10/pointing.py` (`MAT_X`, `MAT_Y`) and `src/vmimic_v10/station_command_routes.py`:
- **Sheet Size**: **ISO A3 Landscape (`420.0 × 297.0 mm`)**.
- **Calibrated Active Grid**: `390.0 × 267.0 mm` centered with `15.0 mm` margin all around.
- **Corner Fiducials**: 4 numbered right-angle L-marks (`1, 2, 3, 4`) at the corners of the `390 × 267 mm` rectangle used by `POST /api/v10/point/corners` to compute the 4-point planar homography.
- **Print Settings**:
  - Export directly from `GET /api/v10/point/mat` via browser Print -> A3 Landscape -> **Scale: `100%` (Actual Size)**, Margins: `None`, Background Graphics: `ON`.
  - **MUST use matte paper (`>= 160 gsm`) or matte anti-glare lamination** (glossy lamination causes overhead RGB specular clipping).
  - Tape all 4 corners flat (or mount to `3 mm` matte foamcore) so surface warp stays `<= 1.5 mm`.

---

## 3. Dry-Fit Tolerance Coupon & Pre-Deployment Checklist

Before committing to the full 4–6 hour `226 × 146 × 21 mm` kitting-box print, print a **~20-minute dry-fit coupon** (`60 × 40 × 17 mm` L-corner section with `3.0 mm` wall, one `Ø16.4 × 1.5 mm` rubber-foot pocket, and three test clearance slots at `0.30 / 0.40 / 0.50 mm`):

- [ ] **Coupon Wall Thickness**: Digital caliper reads `>= 2.5 mm` (target `3.0 ± 0.15 mm`).
- [ ] **Coupon Clearance Fit**: `0.40 mm` slot slides smoothly without binding; `0.30 mm` slot is snug.
- [ ] **Rubber-Foot Seating**: `Ø15.6–16.0 mm` silicone pad drops into the `Ø16.4 mm` pocket with `~1.5 mm` proud grip height.
- [ ] **Full Box Inner Cavity**: Caliper checks `220.0 ± 0.5 mm × 140.0 ± 0.5 mm × 17.0 ± 0.3 mm`; bottom flatness warpage `< 0.5 mm`.
- [ ] **3-Item Physical Dry-Fit**: VNPT ONT modem, 12V power brick, and cable pack sit flat inside the box with `>= 8 mm` finger clearance around each item (and optional 4th SIM kit if used).
- [ ] **Anti-Slip Verification**: Push loaded box laterally `10×` at `15 N` with a spring scale; verify `base_slip_mm <= 3.0 mm`.
- [ ] **A3 Mat Scale Verification**: Measure corner `1 -> 2` = `390.0 ± 1.0 mm` and `2 -> 3` = `267.0 ± 1.0 mm`.
- [ ] **Overhead Camera Perception Check**: Verify `tray_red` / `tray_blue` HSV detection and zero specular saturation across dim (`0.60x`), nominal (`1.0x`), and bright (`1.25x`) counter lighting.
