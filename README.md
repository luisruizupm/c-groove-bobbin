# c-groove-bobbin: bobbins with a helical C groove

**English** | [Español](README.es.md)

Parametric generation of bobbins for inductor and transformer windings, with one or more
C-shaped helical grooves that hold the wire, slots for cable ties next to the entry and exit of
each winding, horizontal flanges and optional inner ribs. The bobbin can be **rectangular**,
**round** (circular, or elliptical as an advanced option) or **polygonal** (regular, or any
convex polygon given by its vertices as an advanced option). The same geometry is implemented in
three ways:

| Folder | What it is | Output |
|---|---|---|
| `carrete/`, `Carrete.pyw` | Python program with a graphical interface (and command line) | Watertight STL, ready to print; parameters for CATIA and Fusion |
| `catia/Carrete.catvbs` | CATIA V5 macro (tested on V5R21) | CATPart with a feature tree |
| `fusion/Carrete/` | Autodesk Fusion script | Parametric design with history |
| `ejemplos/*.json` | Example parameters (read by the Python program and the Fusion script) | |

The three share parameters and conventions and are checked against each other:
* the logic (actual turns, pitches, height chain, tie slots, flanges, ribs) gives exactly the
  same result in hundreds of random cases;
* with 1 and 2 windings, D and I hands, helical and flat ends, flanges and ribs, the exact
  volume from CATIA and Fusion matches the Python mesh within 0.02 %; the vertices of the CATIA
  STL lie within 0.003 mm of the Python mesh and those of Fusion within 0.06 mm (in both
  directions; what remains is the faceting of the STL files). Round, elliptical, hexagonal and
  irregular polygonal bobbins have been checked in CATIA in the same way (< 0.015 mm, < 0.02 %).

The Python program is available in Spanish and English. The CATIA macro, the Fusion script and
the parameter names (`ancho_int`, `vueltas`…) are in Spanish; the tables below explain them.

---

## 1. Python program (direct STL)

### Installation
Python 3.10 or later and:

```powershell
pip install numpy manifold3d pillow matplotlib
```
(The tests in `pruebas/` also need `scipy` and, for CATIA, `pywin32`.)

### Usage
* Double-click `Carrete.pyw`, or `python -m carrete [parameters.json]`.
* Edit the parameters on the left; **Update view** (or tick *Update while editing*).
* **Shape**: the tabs at the top of *Core and wall* choose the shape. *Rectangular*: inner
  width and depth. *Round*: inner diameter; tick *Elliptical (advanced)* to give a different
  diameter in Y. *Polygonal*: number of sides and inner size across flats (face 1 faces +X);
  tick *Irregular polygon (advanced)* to type the inner vertices instead (it is pre-filled with
  the current regular polygon so that you can edit it). The faces offered in the windings table
  follow the shape.
  The *3D view* tab is rotated by dragging, and the triad in the corner (X red, Y green, Z blue)
  turns with the part; *Sections* shows the x = 0 and y = 0 cuts and a top view with the start
  (green) and end (red) of each winding.
* **Computed dimension**: the total height is the sum of bottom flange + bottom margin +
  windings + gaps + top margin + top flange, so one of them follows from the others. In
  *Computed dimension* you choose which: the pitch (fills the height), the total height, the top
  margin or both margins (windings centred). That value is filled in automatically, in blue and
  read-only; with the computed pitch, the *Pitch* column of the windings shows each pitch.
  Changing the computed dimension does not change the part: the value that was shown becomes an
  input. The *Actual* column gives the actual turns and the exit face of each winding, and below
  the ribs the core used and the rib height are shown.
* **Export STL…** saves the STL and, next to it, a `.json` with the parameters. The summary says
  whether the STL is watertight and manifold (checked as stored, in float32).
* **CATIA / Fusion…** shows the current parameters ready for the CATIA macro (the whole
  `Sub Parametros()`) and for the Fusion script (the `PARAMETROS` dictionary): they can be
  copied, or saved as a complete macro / script ready to run.
* **Save / Load parameters…** to work with `.json` files (old files with `angulo_inicio` or
  `modo_paso` can still be loaded).
* The **🌐 Language** drop-down in the toolbar switches the interface and messages between
  Spanish and English without losing the parameters. The choice is remembered in
  `~/.carrete.json`; the first time, the system language is used. On the command line,
  `--lang es|en` (or `--idioma`).
* Without the interface (options can be combined):

  ```powershell
  python -m carrete parameters.json -o bobbin.stl --lang en
  ```
  ```powershell
  python -m carrete parameters.json --catia Bobbin_X.catvbs --fusion Bobbin_X.py
  ```
  ```powershell
  python -m carrete parameters.json --summary --png view.png --lang en
  ```
  `--png` saves a preview (two opposite isometric views and the top view).
  `--fusion Name.py` creates the folder `Name/` with `Name.py` and `Name.manifest` (Fusion
  requires the script to be in a folder with the same name). `--output` is the same as `-o`, and
  `--summary` the same as `--resumen`.

### Parameters (mm and degrees)
| Parameter | Meaning |
|---|---|
| `forma` | Shape: `rectangular`, `redondo` (round) or `poligonal` (polygonal). |
| `ancho_int`, `fondo_int` | Rectangular: free inner opening (X, Y). The inner corners have radius `radio_ext − pared` (sharp if ≤ 0); the summary gives the largest sharp-cornered core that fits. |
| `diam_int`, `diam_int_y` | Round: inner diameter (in X) and, if `diam_int_y` > 0, inner diameter in Y (elliptical; 0 = circular). The ellipse is approximated by 24 tangent arcs (error well below a hundredth of a mm for usual proportions). |
| `lados`, `entrecaras_int` | Regular polygon: number of sides and inner distance between opposite faces (inscribed diameter). Face 1 faces +X and the rest are numbered counter-clockwise. |
| `vertices` | Irregular polygon (overrides `lados` and `entrecaras_int` when not empty): `"x1 y1; x2 y2; …"`, the sharp corners of the inner face, convex. Face 1 runs from vertex 1 to vertex 2. |
| `pared` | Thickness of the wall around the core. |
| `radio_ext` | Fillet radius of the outer face of the wall (where the wire bends); rectangular and polygonal. |
| `altura` | Total height of the bobbin (flanges included). |
| `diam_cable` | Wire diameter (can be changed per winding). |
| `holgura` | Radial wire-groove clearance: groove radius = d/2 + clearance. |
| `fondo_c` | Material between the bottom of the groove and the wall. |
| `angulo_c` | Angle wrapped by the C: 180° = half-round; > 180° = the wire snaps in (clip). The resulting opening is reported. |
| `land_min` | Minimum wall between adjacent grooves. |
| `cota_calculada` | Which height dimension follows from the others: `paso` (the pitch is computed to fill the height, with the same gap between grooves in every winding), `altura` (total height), `margen_sup` (top margin) or `margenes` (both margins, equal). In the last three the pitch of each winding is an input. |
| `extremos` | `helicoidal` (helical): the band starts and ends following the helix (no material under the first turn or over the last) and the wire enters and leaves freely above/below the ramp. `plano` (flat): band with horizontal faces; the groove continues straight along the tangent until it leaves the band at the corner. |
| `margen_inf`, `margen_sup` | Free wall at the ends of the bobbin (measured from the flange, if any). |
| `sep_devanados` | Gap between windings (can be changed per winding). |
| `brida_ancho`, `brida_espesor`, `brida_holgura` | Cable ties: each slot measures (width + 2·clearance) horizontally × (thickness + 2·clearance) vertically. Default 5 × 1.5 mm, as in the original bobbins. |
| `brida_dist` | Distance from the end of the face (where the wire enters or leaves the groove) to the tie slot. |
| `pestana_inf`, `pestana_sup`, `pestana_entre` | Horizontal flanges at the bottom, at the top and in the middle of each gap between windings. |
| `pestana_vuelo`, `pestana_espesor` | How far the flange sticks out from the outer face of the wall (an offset of the wall contour: radius `radio_ext + vuelo`) and its thickness. |
| `nervios` | Inner ribs per face (0 = none), spread along each flat inner face; on round bobbins, the total number of ribs, evenly spaced around the inside starting at +X. They reach the core and hold it: the inner opening is larger than the core because of the fillet radii, and without ribs the bobbin wobbles. |
| `nervio_ancho` | Width of each rib. |
| `nucleo_ancho`, `nucleo_fondo` | Rectangular: core size in X and Y. 0 = the largest that fits with sharp corners (if only one is given, the other is the largest that fits with it). If the core does not fit past the corners, error. Polygonal: `nucleo_ancho` is the across-flats size of a core with the same shape as the inside (0 = the largest that fits with sharp corners). Round: `nucleo_ancho` is the diameter of a round core (0 = the inner diameter, which leaves no room for ribs). `nucleo_fondo` is only used by the rectangular shape. |
| `nervio_holgura` | Rib-core clearance per side (negative = interference). Rib height = (inside − core)/2 − clearance. |
| `nervio_chaflan` | 45° lead-in chamfer above and below the rib tip (at most 0.8 × height). |
| `res_angulo`, `res_circulo` | Mesh resolution (Python program only). |

Per winding (bottom to top):
* `vueltas` (turns, a real number), `sentido` (hand: D = right-handed, counter-clockwise seen
  from above while rising; I = left-handed).
* `cara_inicio` (`+X`, `+Y`, `-X`, `-Y`; on polygonal bobbins `1`, `2`…, and `+X`… are also
  accepted and mean the face whose normal is closest to that direction; on round bobbins the
  "faces" are the points whose normal points to +X, +Y, -X or -Y): face where the wire enters. The winding starts at
  the **end** of that face, right where the corner finishes: the wire comes in straight, tangent
  to the face, and does not have to be bent to get into the groove.
* `cara_fin` (`auto`, `+X`, `+Y`, `-X`, `-Y`): face where it leaves. The winding ends at the end
  of that face (just before the corner) and the wire leaves straight along the tangent. Of all
  possible ends on that face, the one closest to the requested number of turns is taken; with
  `auto` the four faces are tried. The summary gives the actual turns and the exit face.
  Example: 10 turns entering at `-Y` with `auto` give 9.98 turns leaving at the end of the
  previous face (the same corner where it entered, one pitch higher); with 10.5 turns it leaves
  on the opposite side. On round bobbins `auto` gives exactly the requested turns and the
  summary gives the direction of the exit (for example `90°`).
* Optional: `diam_cable`, `paso` (pitch; an input except with `cota_calculada = paso`; empty =
  2·r + max(`land_min`, 1)), `sep_siguiente` (gap to the next winding), `bridas_inicio`,
  `bridas_fin` (tie slots at the start / end).

---

## 2. CATIA V5 macro (`catia/Carrete.catvbs`)

1. *Tools > Macro > Macros…* > *Macro libraries…*: type *Directories*, add the `catia` folder
   (or the folder where you saved a macro exported from the Python program).
2. Select `Carrete.catvbs` > *Edit* and change the values in `Sub Parametros()` (same names as
   above, in capitals; `PESTANA_ESP` is the flange thickness and `SEP_DEV` the gap between
   windings). The easiest way is to generate it with the **CATIA / Fusion…** button of the
   Python program and paste it, or to save the complete macro directly. One `Dev` per winding
   and `NDEV` = number of windings:
   `Dev index, turns, hand, entry face, exit face, wire diam., pitch, gap to next, ties at start, ties at end`,
   for example `Dev 0, 11, "D", "-Y", "auto", 0, 0, -1, True, True`.
3. *Run*. It creates a new part; when finished it shows a summary (height and margins, actual
   turns, entry and exit faces, pitch, wall between grooves, ribs, warnings). Optional:
   `EXPORTAR_STL = "C:\path\bobbin.stl"`.

The file is saved in ANSI (Windows-1252), which is what the CATIA macro editor expects; if you
edit it elsewhere, keep that encoding (macros exported from Python already use it).

Tree it builds:
* `PartBody`: `Pared` (wall, Pad), `Add.n` of each winding, `Pestana1…n` (flanges, Pads),
  `Nervio1…n` (ribs, symmetric Pads of a vertical profile with the chamfers) and `Brida1…n`
  (tie slots, symmetric Pockets through band and wall).
* `DevanadoN` (winding, Body): `BandaN` (band, Pad of the annular prism), `RanuraN` (groove,
  circular Slot with pulling direction Z) and `CunaInf/Sup` (rectangular Slots that give the
  helical ends).
* `Construccion` (geometrical set, hidden): Z axis, corner axes, the guide of each winding
  (lines + helix arcs joined with Join, with the straight entry and exit segments) and the
  profiles.

Differences from the manual method: the guide is not obtained by intersecting a cylindrical
helix with the wall face but built directly (lines on the faces and exact helices at the
corners), with a constant slope and an exact pitch per turn, without adjusting anything by eye;
and the filling between turns does not need *Thick Surface*: the band is a solid prism from
which the groove is removed.

---

## 3. Autodesk Fusion script (`fusion/Carrete/`)

1. *Utilities > Add-Ins > Scripts and Add-Ins* > **+** > *Script from my computer* > select
   the `fusion/Carrete` folder (or the folder of a script exported from Python).
2. Edit `PARAMETROS` at the beginning of `Carrete.py` (same names as the `.json`; it can be
   generated with **CATIA / Fusion…**), or set `ARCHIVO_JSON` to the path of a `.json` saved
   with the Python program.
3. *Run*. It creates a new design (nothing is saved) with history: extrusion of the wall; per
   winding, extrusion of the band, cutting sweep of the groove, 4 cutting sweeps of the wedges
   (with a rail so that the profile does not twist) and *Combine*; extrusion and *Combine* of
   each flange; symmetric extrusion (join) of each rib; symmetric cutting extrusions of the tie
   slots.

Fusion requires tangent-continuous sweep paths, so each sweep uses a single C1 cubic NURBS curve
that represents the guide (exact lines and helices with error < 0.001 mm). Long sweeps are slow
in Fusion: a bobbin with many turns can take minutes (1 to 2 minutes for two windings of 6 and
2.5 turns).

---

## 4. Geometry (common to the three versions)

* Core axis = Z (z = 0 at the bottom), X = width, Y = depth. The outer face of the wall is a
  closed convex chain of circular arcs joined by tangent lines: a rounded rectangle or polygon
  (one arc per corner; the outer polygon is the inner one offset by `pared`), a circle (4 arcs)
  or an ellipse (24 tangent arcs). The inner face is that contour offset by −`pared` (a corner
  becomes sharp when `radio_ext` ≤ `pared`). `s` is the arc length along the outer face
  (counter-clockwise, s = 0 in the middle of face 1, at +X).
* **Guide** = wire axis, at `fondo_c + groove radius` from the wall. Its slope is constant
  along itself: lines on the flat faces and helix arcs at the corners, tangent-continuous, and
  each turn rises exactly one pitch. The wire length per turn is √(L² + p²), with L the
  perimeter of the guide.
* **Start and end**: the guide starts at the end of the entry face (in the direction of travel,
  where the corner ends) and finishes at the end of the exit face (where the corner begins).
  Before and after, it continues straight along the tangent: that is where the wire comes in
  and goes out.
* **Band** of each winding: annular prism from the wall to the outer face of the C, minus the
  groove (circle of radius d/2 + clearance swept while kept vertical) and, with helical ends,
  minus two half-turn wedges at the bottom and two at the top.
* **Height chain**: a winding of N turns takes (N + 1)·p, and
  height = bottom flange + bottom margin + Σ(N+1)·p + Σ gaps + top margin + top flange.
  With the computed pitch, the gap between grooves is the same in every winding:
  (height − flanges − margins − gaps − Σ(N+1)·2·r) / Σ(N+1).
* **Tie slots** (as in the original bobbins): on the flat face next to the point where the
  wire enters the groove (or leaves it), at `brida_dist` from the end of the face, two
  horizontal through slots, one above and one below the wire. Their inner edge is 0.4·d from
  the wire axis, so the tie goes in through one, wraps the wire and comes back through the
  other passing inside the bobbin, between the wall and the core; if the pitch is tight they
  move closer to the wire to leave at least 0.3 mm to the groove of the adjacent turn. If one of
  the two would fall outside the bobbin (or hit a flange) it is left out and only one remains:
  the tie then goes around the end of the bobbin. They are symmetric about the mid-plane of the
  wall and stick out Fm + 1 mm on each side (Fm = thickness of the thickest band), so they also
  cut whatever is in front of them on the inside (a rib).
* **Flanges**: annular prisms of thickness `pestana_espesor` whose outer contour is the wall
  contour offset by `pestana_vuelo`.
* **Ribs**: vertical prisms of width `nervio_ancho` on the flat inner faces, top to bottom,
  sticking out (inside − core)/2 − `nervio_holgura` and going half a wall into the wall so that
  they are joined to it; the tip has a 45° chamfer at the top and bottom so that the core slides
  in easily. With n ribs per face, their centres are at (k + ½)/n of the straight part of the
  inner face. If the core already touches the wall in one direction (gap < 0.05 mm), those faces
  get no ribs. On round bobbins the ribs are spread evenly along the inner face, each one as
  high as needed to reach the round core (they differ on an ellipse), and they must fit around
  the core.

## 5. Limitations and open points
* The tie passes inside, between the wall and the core: if that gap is smaller than the tie
  thickness, or if a rib falls in front of a tie slot, the program warns (the slots cut the rib,
  but the tie does not get through).
* If the entry or exit face is shorter than `brida_dist` + slot length, the slot runs into the
  corner (the program warns).
* If the slots of two windings fall together, they merge into a larger opening (the program
  warns).
* The Fusion script and the CATIA macro do not warn about everything the Python program does
  (for example, overlapping slots); it is best to check in the interface first.
* The round and polygonal shapes have been checked in CATIA; in Fusion only their calculations
  have been checked (identical to Python), not yet a build inside Fusion.
* On an elliptical bobbin the CATIA guide uses one helix per arc and turn (24 per turn), so long
  windings take longer to build.

## 6. Tests (`pruebas/`)
They check that the three versions give the same result (details, in Spanish, in
`docs/claude/validacion.md`):

* `python pruebas/test_plantillas.py`: the default parameters of the macro and the script match
  those of the program.
* `python pruebas/test_logica.py`: the calculations (pitches, margins, tie slots, flanges, ribs)
  of Fusion and CATIA give exactly the same as Python in hundreds of random cases. The CATIA
  part uses `cscript` and does not need CATIA to be open.
* `python pruebas/test_robustez.py`: hundreds of random bobbins give watertight, clean STLs.
* `python pruebas/test_gui.py`: quick test of the interface (including the language switch).
* `python pruebas/validar_cad.py catia|fusion parameters.json`: builds the part in CATIA or in
  Fusion (new part, not saved) and measures the difference from the Python one.
* `python pruebas/cad.py catia|fusion parameters.json`: only builds it.

## License
[MIT](LICENSE) © 2026 Luis Ruiz Chamorro
