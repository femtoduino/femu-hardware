# FEMU 1.1 (KiCad 10)

FEMU 1.0 with a longer ground plane for its W3008 chip antenna. Everything else is unchanged.

- **Source:** FEMU 1.0's KiCad project in this repository, `../femu/kicad/femu/` at commit `443a76b20b34ade73470333846d51f211f83de9b`. The repository's MIT `LICENSE` covers it.
- **Libraries:** the project's library tables point at FEMU 1.0's part libraries, `../femu/kicad/3rd-party`, so both boards share one copy. Changing those libraries affects both.
- **Format:** upgraded to KiCad 10.0.7 with `kicad-cli sch upgrade` / `pcb upgrade`. The pristine upgraded files are in `source/`.
- **Size:** the board now sticks out of the USB port about 18.5 mm further than FEMU 1.0.
- **How it's built:** by script, from `source/`. Re-run `scripts/build.sh` rather than hand-editing `kicad/femu.kicad_pcb`. If you do edit it by hand in KiCad, stop using the scripts from then on.

## What changed

| | FEMU 1.0 | FEMU 1.1 |
|---|---|---|
| Board | 13.0 × 9.4 mm | **31.5 × 9.4 mm**. Ground copper spans about 31 mm, a quarter wave at 2.45 GHz. |
| Antenna (ANT1, W3008) | top edge, 0.9 mm from the curved end | moved 18.5 mm with the curved end. Same orientation and same position relative to the end. |
| Antenna clearance | pour notch on F.Cu/In1/In4/B.Cu, ringed by GND vias | same notch and via ring, moved with ANT1, plus a rule area on all 6 copper layers that keeps vias and pours out |
| Slot in the clearance | at the old end | moved with ANT1 |
| Feed | 0.21 mm F.Cu line, ~1 mm long, C2 → ANT1 | the same 0.212 mm line (50 Ω over In1 GND, as FEMU 1.0), now 18.8 mm long, with GND through vias every 1.2 mm on both sides |
| Antenna tuning | none at the antenna (L1/C3/C2 sit by the ESP32) | new **C27 (shunt, DNP) – R9 (0R) – C28 (shunt, DNP)** just before the clearance, laid out like L1/C3/C2 |
| New ground area | – | GND pour on F.Cu, In1 and B.Cu, plus In4 over the extension. GND through vias on a 2 mm grid (0.5/0.2 mm, PCBWay standard). |
| +3V3 plane (In4) | 13 mm, with a notch under the antenna | **FEMU 1.0's 13 mm extent**, notch filled. An unloaded 31 mm power plane would approach a half wave at 2.4 GHz. |
| Copper-to-edge rule | 0.025 mm | 0.25 mm (PCBWay) |
| Net names | KiCad 5 style | the schematic's own names, so DRC's schematic parity works |

**What did not change:** every other part keeps its position, side and rotation (`scripts/unchanged.py`). Pad connectivity is identical except for one deliberate change: R9 now sits in series in the feed (`/RF_50R` on the chip side, `/ANT_FEED` on the antenna side). With R9 = 0R and C27/C28 not fitted, the circuit is FEMU 1.0's.

**Why the antenna-side network:**
- Espressif's ESP32 hardware design guidelines keep the chip's own CLC match near the chip, which here is L1/C3/C2.
- They recommend a second CLC "near the antenna" to tune it.
- With an 18.8 mm feed, the existing network can no longer serve as both.

## Where the antenna goes

ANT1 keeps FEMU 1.0's orientation, on the long top edge next to the curved end, which is now the far end from the USB plug. That puts it at the end of the long ground.

**Alternatives considered:**
- **Centre of a long edge:** Pulse's W3008G sheet (same chip body, different land pattern and clearance) places the antenna at the centre of the 80 mm edge of its test board. The W3008 sheet doesn't say where.
- **Not built:** leaving ANT1 where it was and extending the board beyond it.

Either is a script change if VNA results favour it.

## Why 31.5 mm (a target, not a datasheet value)

No datasheet gives a minimum ground for the W3008. Pulse says its figures depend on ground size, and its test board is 80 × 37 mm. The only small-ground data found is Ignion's NN02-101 booster, simulated in CST rather than measured, on a different part:

- 15 × 10 mm: about 14% efficiency;
- 30 mm disk: about 78%;
- 40 × 5 mm: about 77%;
- nothing published between 15 and 30 mm.

A quarter wave at 2.45 GHz (30.6 mm) of ground length is the conventional target, and the length of the ground matters more than its area. `BOARD_LEN_MM` in `scripts/build_pcb.py` is the one setting; change it and re-run `scripts/build.sh`.

**Not modelled:** how much of the board sits inside the USB-A socket, and the host's ground and shell. Both change the antenna.

## Length variants (finding the shortest board)

The owner wants the shortest board that still works, and nothing published covers 15–30 mm of ground. `scripts/build_variants.sh 18 21 24 27` builds the same design at other lengths in `variants/L*/`. Each gets the full set of checks and its own fab files (`fab/`, `fab.zip`). `scripts/build_variants.sh main` writes the fab files for the 31.5 mm board.

| Length | Where | Checks |
|---|---|---|
| 13.0 mm | FEMU 1.0 (`source/`, or existing boards) | baseline |
| 18 / 21 / 24 / 27 mm | `variants/L18` … `variants/L27` | same as 31.5 mm: DRC 301 (the same categories), 0 unconnected, 0 connectivity differences, only ANT1 moved |
| 31.5 mm | `kicad/` | as above |

- **15 mm is not buildable with this layout.** A 2 mm shift puts ANT1's via ring into the FT231X's breakout vias, and C27 lands on C2. 18 mm is the shortest variant.
- **Length label:** each board carries `L<length>` on the bottom silkscreen, in the free ground below the antenna notch. It is 0.8 mm high with a 0.15 mm stroke, which is PCBWay's minimum (help centre, 2019). KiCad's default 1.0 mm text is too big here, and FEMU 1.0's references are all hidden. The project's minimum text rule is now 0.8 mm / 0.15 mm, so DRC enforces it.
- **The plan:** order a few lengths together, then measure each with a NanoVNA. Use a Wheeler cap (efficiency ≈ 1 − R_cap / R_free near resonance) and check RSSI at a fixed distance, alone and plugged in. Keep the shortest length that meets the range needed. A simulator sweep with a proxy antenna (kicad-em-fdtd) can show the trend first, but its efficiency numbers aren't trusted yet.

**The deciding step:** with a VNA, measure S11 at the antenna side of R9 (fit a coax pigtail in place of R9), in each way the board is used: alone, in a laptop, in a hub or extension. Then set C27, R9 and C28 from those measurements.

## Checks (`scripts/check.sh`)

Each check runs on a copy in `reports/work/`. The FEMU 1.0 baseline (the upgraded original, checked the same way) is in `reports/baseline/`.

| Check | FEMU 1.0 | FEMU 1.1 | Notes |
|---|---|---|---|
| ERC | 130 | 132 | +5 `lib_symbol_mismatch` warnings (the new symbols come from the same rescue library as the old ones); −3 `footprint_link_issues` (fixed) |
| DRC unconnected | 0 | 0 | |
| DRC violations | 214 | 301 | +88 `copper_edge_clearance`, all from FEMU 1.0's own parts and vias, which sit 0.025–0.25 mm from the edge (USB pads, edge caps, the via ring). The 0.25 mm rule flags them; none involves new copper. −1 `courtyards_overlap`. Every other category is unchanged. |
| DRC schematic parity | 121 | 37 | all 37 are `footprint_symbol_field_mismatch` warnings (symbol MP/MPN fields not copied onto footprints) |
| Connectivity (`parity.py`, name-independent) | 0 differences | 0 differences | |
| Tracks and vias (`tracks.py`) | – | 620 unchanged, 46 moved with ANT1 (via ring and G1/G2 ground ties), 1 segment redrawn at the new feed pad, 70 added (66 GND vias, 4 feed segments), 0 nets changed | |
| Planted fault (R9 pin 1 moved to GND) | – | caught by both `parity.py` and DRC parity | |

**Pre-existing FEMU 1.0 DRC errors, left as they were:**
- 52 → 51 courtyard overlaps;
- 50 clearance violations;
- 32 holes of 0.127 mm, below the 0.2 mm minimum;
- 32 via diameters under the minimum;
- 2 hole-to-hole;
- 2 silkscreen over copper.

They need the re-spin decisions below.

## Open (not done here)

- **Edge clearance:** 88 FEMU 1.0 items are closer than 0.25 mm to the edge. Ask PCBWay whether the 2021 build was accepted as drawn, or move them.
- **Via build:**
  - FEMU 1.0 uses odd-span blind/buried vias and 0.127 mm holes. These were kept as they are.
  - A 1+4+1 re-spin (laser L1-L2 and L6-L5, through, optional buried L2-L5) is the recommendation, pending PCBWay's stackup and pad sizes.
  - The 56 stitching vias added here (31.5 mm board) are through vias. The 10 FEMU 1.0 microvias on the clearance's inner side are also copied in place, because they flank the feed and anchor a ground track.
- **Before ordering, the feed width:** the stackup in the file is KiCad's placeholder (FR4, εr 4.5, 0.114 mm dielectrics), and the 0.212 mm width is FEMU 1.0's.
  - At 18.8 mm (31.5 mm board) the feed is about a quarter wavelength in the board, so an impedance error now changes what the chip sees.
  - Recompute the width (microstrip over In1, with coplanar ground 0.2 mm away) from PCBWay's quoted stackup.
- **Silkscreen line widths:** FEMU 1.0's footprint artwork uses 0.06–0.127 mm silk lines, under PCBWay's 0.15 mm minimum. PCBWay may thicken or drop them; ask, or widen them.
- **Clearance size:** the notch is 3.94 mm wide, slightly narrower than the datasheet's 4.00 mm. Kept as FEMU 1.0 drew it.
- **Carried over from FEMU 1.0:**
  - the C12 value;
  - the Y1 TCXO to XTAL_P question;
  - the ERC pin warnings.
