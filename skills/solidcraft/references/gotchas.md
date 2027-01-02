# Gotchas (SolidCraft 0.81.0)

## Silent failures

- **`parameters.change {name, expression}` with a misspelled name exits 0.** It creates a
  new parameter (`thikness = 6 mm`) and leaves the model as it was. Use the `changes`
  form, `parameters.change {"changes": {"thickness": "6 mm"}}`, which refuses an unknown
  name (``unknown parameter `thikness` ``) and applies all the changes or none.
  `sc_params.py` does this, then checks that no parameter was added. The `--param
  NAME=EXPR` flag of `run` and `eval` (0.47.0) also refuses an unknown name.
- **Plain `run` ignores unknown parameter keys.** `solid.extrude {"bodyname": "X"}` gives
  a body called `Body1`. Run scripts through `sc_run.py` instead: its MCP session uses
  `--param-check strict`, which refuses the key and names the right one.
- **A cut, hole or fillet that misses can still report success.** Only a volume that
  matches your own calculation proves it worked. Work the expected volume out before
  building, then compare (`--expect-volume`). Volume says nothing about position: check hole
  centres with `inspect.holes {body}`.
- **Extrude takes every closed region by default.** A loop inside another becomes a hole,
  which is how the plate's Ø4 holes work, and a loop inside that hole is solid again. An
  unintended region changes the volume, not the exit code.
- **Write numbers without a thousands separator.** Since 0.72.0 it refuses `2 500 mm` in
  feature fields, `timeline.edit`, sketch points, counterbore sizes and imported parameter
  tables. 0.71.0 still read it as 2 × 500 = 1000 mm in the last four, with exit 0, and
  0.70.0 everywhere, so check a design built there. A comma is a
  decimal sign: `2,500 mm` is 2.5 mm. Write `2500 mm`.
- **Two sizes that disagree are refused since 0.72.0:** `radius` with a different `diameter`
  on a cylinder, sphere or cone (0.71.0 dropped the diameter), or an arc whose `end`
  and `sweep` differ. Since 0.73.0 a sketch circle or polygon is refused too; 0.72.1 kept the
  radius and dropped the diameter, with exit 0. Give one of them.
- **Known wrong parts without a warning in 0.81.0** (from the vendor's release notes, not
  reproduced here unless it says so). Measure the volume and take a section after these:
  - a fillet or chamfer along the foot of a wall with a hole, pin, tube, boss, slot or groove in its
    way, or with a radius larger than the floor, the wall or the strip beside it: keep the radius
    within the flat part, make the fillet first, then the hole, boss or slot;
  - upright edges rounded after the top and bottom rims, with a smaller radius than one of the rims
    (reproduced: a 40×40×20 box with rims r5 and r2 and uprights r2 measures 30972.9 mm³ with the uprights
    last and 30995.0 with them first). The vendor knows no sure way round it: avoid that combination, or
    round the uprights first and check the corners;
  - a fillet on a wall's top edge and on the foot of its other side in one step, with a radius larger than
    the wall is thick, or one on the edge above a rib whose side edges are already rounded;
  - a chamfer wider than the gap to a wall along the whole edge, which cuts under the wall (reproduced: 4 mm
    beside a wall 2 mm in, on a 40 mm edge: 17680 mm³; `overflow: "keep_edges"` stops at the wall: 17840);
  - a top edge and the opposite bottom edge in one fillet or chamfer when a boss stands over both, or two
    edges that meet at about 10° chamfered one after the other: use one feature for each, check the volume;
  - a fillet or chamfer larger than the height of a step with an arm in front of it that ends level with the
    step's top: keep the size within the step's height;
  - a fillet or chamfer on both the curved edge of a window with leaning walls and another edge of a round
    bar: use one feature for each edge;
  - a curvature (G2) fillet on an edge that ends between two sloped faces;
  - two edges close together in one chamfer, such as both rims of a tube with a slanted top: use one
    chamfer for each;
  - a fillet or chamfer that runs into a separate small piece of the same body, which counts the
    shared volume twice: round first, then join the piece;
  - a fillet at the foot of a low step whose top slopes or whose top edge is already rounded, or one
    on both the top edge and the foot with a radius over half the step's height;
  - a fillet on the edge of a slanted face that meets its neighbour at less than about 10°, or on a
    funnel with a square outlet when the upright and the sloping edge are rounded in two fillets: pick
    both in one;
  - a fillet in the inside corner of an L with a radius larger than both legs, or in an inside corner
    over two chamfers when a slot or pocket cuts into it (up to 3 % small): make the opening afterwards;
  - a variable fillet round a circular edge: the radius between the points can be slightly off;
  - moving a face that already has a fillet or chamfer on its edge: `solid.offset_face` can resize or
    drop the chamfer, and `solid.transform_face` also leaves the fillet behind. Move the face first, then
    make the fillet or chamfer;
  - `solid.offset_face` on a wall beside an inside corner, or on a plate's side when a hole
    reaches the rounded corner beside it: make the hole after the move;
  - a chamfer between a cylinder and a flat that leans to its axis, on the slanted end of a shaft, on
    the feet of two pins on a round bar in one step (use one chamfer each), with two sizes on
    a leaning hole, or in two steps on the foot of a leaning blade (pick both edges at once);
  - an equal-distance chamfer between a flat and a round side that reaches the middle of the flat, which
    can cut almost nothing: give the same distance twice as two distances;
  - editing a hole, even only its diameter, when its component was moved or its face touches another
    part: the hole can jump, so check `inspect.holes`;
  - deleting one corner round of a pocket whose rim is rounded, or of a boss whose foot is;
  - a shell of one body made of several solids, such as two blocks from a STEP file: touching
    solids can stay full (`inside`), solids up to two wall thicknesses apart can get a wrong wall
    (`outside`, `both`), and the wall round a closed hollow can be missing;
  - a shell `outside` that opens a rounded end running smoothly into the sides, which leaves metal
    past the opening;
  - a shell of a block with slots or holes running into each other or close to the open face,
    which can stay partly solid, or of a round bar with a cross hole near or through an open end;
  - a slot cut right across a turned block, which can lose one of the pieces, or a disc cut along
    a screw-shaped groove as wide as the disc, which can remove nothing;
  - `surface.sweep` of an open profile along a closed path with an arc, which can lose half its walls;
  - `surface.stitch` of all the faces of two overlapping solids at once, and `surface.extend` or
    `surface.trim` with extending on: check the area;
  - a shell of a pin open at its domed end when a hole, notch or flat reaches the hollow (6 to 22 % off);
  - a draft on a wall whose top or floor folds at its corner (mostly under 0.1 %);
  - a rib whose line starts inside an upright wall, which can leave a thin crack of air: pass `extend: true`;
  - a ball joined with or cut by a swept tube of the same radius whose circle is not square to the path;
  - one fillet weld on the foot of two crossing ribs (make one for each rib), or a flat one round the foot
    of a dome;
  - sheet metal cut at a corner or an end after its flanges were added: cut the sheet first;
  - a flange or hem on the shorter of two lines in a row, which can land on the longer one: make it first;
  - `surface.thicken` to one side when a free end of the sheet lies inside another wall's thickness;
  - `sheet.unfold` when the sheet got narrower and the bend reached the picked panel point: pick the panel
    far from the flange;
  - `frame.member` with butt corners where a tube crosses close to another's end: use the automatic
    corner;
  - a size without a unit in an inch design (`1/4`, a sketch fillet's `0.25`), which some commands read as
    millimetres: write `0.25 in`;
  - joins and cuts where two faces all but touch, or between pieces of one ball: let the
    parts overlap clearly. A join of several bodies at once now also fills gaps up to about 0.01 mm;
  - a STEP import whose solids share a wall, which can come in with material missing;
  - a chamfer on a long edge of a flat on a tapered shaft, which can take off many times too much, even at
    small sizes, or one with an angle close to the largest the edge allows;
  - a fillet or chamfer whose edge ends in a valley between two sloped faces: make it before the slopes;
  - a loft through three sketches with an angle, strength or G1 to G3 at an end, which can run past an end
    sketch, or one whose guide rail bulges out and runs on past the sections: end the rail on them;
  - `solid.transform_face` on a wall, top or bottom of a closed hollow, which can fill the whole hollow;
  - `face.delete` on several chamfered bosses or pockets at once without their chamfers: pick the chamfers
    too, or use one step for each;
  - a perforation without its cut into the solid (off by default): the STL or STEP has no holes;
  - a hole that runs to an object in a component that was moved: measure its depth;
  - after a parameter change: a two-distance chamfer whose distances swap sides, two tangent circles that
    end up one inside the other (give the centre distance instead), and a fillet, chamfer, face move or shell
    on a thickened flat sheet that moves to another side.

  Measured distances can be wrong too: between two round faces `inspect.measure` can read too
  large (vendor notes: by up to 10 mm for two cylinders at an angle). Give one part as a whole body.

  Fixed in 0.81.0, so check parts built in 0.80.0 or earlier: a patterned or mirrored copy of a hole that starts
  above the part, which was as deep as if it started on the face (reproduced: a 60×20×10 block, Ø4, from 5 mm
  above, depth 10, three in a row: 11685.8 instead of 11811.5 mm³, with exit 0), `face.delete` on the walls and
  top of a chamfered boss, which left part of it (reproduced, a fault of 0.80.0 alone: 16972 instead of
  16000 mm³), a variable fillet on a whole round rim, which ignored `start` (reproduced: same volume, but the
  radii sat elsewhere on the rim) and, by the vendor's notes, a shell of a tank that widens upwards, which came
  out almost solid (now refused), a cut through a hole touching a sheet-metal bend line, a loft
  through three sketches with the middle one close to an end, a steep chamfer on a leaning flat, a thread
  beside a counterbore, and a rib lost at one exact distance of `solid.offset_face` (now refused). A design saved
  with one of these opens as it was saved, with a message.
  Fixed in 0.80.0, so check parts built in 0.79.0 or earlier: a chamfer wider than the gap to a pin or
  round boss, which cut under it (reproduced: a 40×40×10 plate, Ø6 pin 2 mm from the edge, 4 mm chamfer:
  15962.7 instead of 15969.6 mm³, with exit 0; two distances, or a distance and an angle, are now refused
  there) and, by the vendor's notes, a fillet too large for a leaning wall, one that closed a hole through a
  rib or took a pin away, a shell of a block with two overlapping turned slots, a solid sweep round a closed
  path with sharp corners, a loft on two rails that come level, a pocket wall moved past two rounds that
  touch, a cut of a frame with a slot inside it in sheet metal, and a mirrored part that lost its mass override.
  Fixed in 0.79.0, so check parts built in 0.78.0 or earlier: upright edges rounded after two rims of
  different radii, when the upright radius is not the smaller one (reproduced: the box above with uprights r5:
  30647.6 instead of 30668.5 mm³, with exit 0) and, by the vendor's notes, a chamfer between a flat wall and a short
  round that runs smoothly into the next side, `solid.offset_face` that cut the crest off a turned
  spline wall (now mostly refused), a midsurface wall that came out short past a flush plate, a cut that left a
  torus whole, a feature that moved to another piece of a split face, an extrude that missed new copies
  of a sketch pattern, and a STEP void lying outside its solid that was taken off the volume. A design saved
  with one of these opens as it was saved, with a message.
  Fixed in 0.78.0, so check parts built in 0.77.0 or earlier: a shell `outside` over a blind hole
  narrower than twice the wall, which left the hole open without a wall (reproduced: a 20 mm cube with a
  Ø3×10 hole, 2 mm wall, open below: 4657.9 instead of 4742.7 mm³, with exit 0) and, by the vendor's notes, a
  chamfer by distance and angle beside a curved face that was built at another size (now refused with the
  largest one that fits), the rounds of a funnel's square outlet, a sweep whose profile is too wide for a
  sharp corner and a loft whose two rails pass each other (both now refused), an extrude of a spline that crosses
  itself, and a STEP in inches that came in at the wrong size. A design saved with one of these opens
  as it was saved, with a message.
  Fixed in 0.77.0, so check parts built in 0.76.0 or earlier: `solid.scale` with different factors on
  a part with a half sphere on its +X face (reproduced: a 20×24×24 block with an r10 half ball, factors
  2, 1, 1.5: 65853.8 instead of 40843.2 mm³, with exit 0) and, by the vendor's notes, a fillet at a
  wall's foot that filled the hole in a low boss (now refused: make the hole afterwards) or a slot
  that opens at a rounded end wall, `surface.trim` and `surface.extend` that cut off another part of
  the sheet, a second corner cut off sheet metal with tear reliefs, a loft between turned
  sections, and a STEP hollow stored as a second closed shell that came in as material.
  Fixed in 0.76.0, so check parts built in 0.75.0 or earlier: a shell `outside` or `both` that opens a
  face ending at an inside corner (reproduced: an L of two 20 mm deep blocks, 2 mm wall, 11704 instead of
  11904 mm³) and, by the vendor's notes, a small boss over a pocket's edge that stayed solid in
  a shell, a chamfer whose two faces meet at a changing angle, a fillet as wide as the flat round
  a boss, a sketch line that jumped to the other side of a projected edge, a STEP part given both
  exactly and as a mesh that came in twice (double mass), and a sweep short at the corner between a
  straight side and an arc.
  Fixed in 0.75.0 (vendor notes), so check parts built in 0.74.0 or earlier: a `surface.thicken`
  of a stitched sheet that lost a wall, an `Outside` or `Both` shell of touching solids, a chamfer
  on several edges beside a round face, a plate that lost the piece between holes that touch all
  the way round, an intersect of two crossing cylinders of almost the same radius, and a loft
  that folds through itself (now refused when a wall crosses itself).
  Fixed in 0.74.0 (vendor notes), so check parts built in 0.73.0 or earlier: a hole moved over a
  plate's edge that was filled in instead of leaving a notch, a hole ending on a slanted far face
  that left a wedge, chamfered hole rims in a slanted face, a mirrored or patterned fillet or
  chamfer that rounded the wrong edge (now refused when the edge is unclear), a piece touching the
  one that `solid.offset_face` moves, which could get lost, and some lofts and plates with a lying
  hole that a shell left partly solid. Fixed in 0.73.0 (vendor notes), so check parts built in 0.72.x: an extrude with a deep inward
  taper on a slot whose ends are several arcs, a pattern or mirror of a hole in a body moved
  earlier, a slanted sheet-metal cut from the corner of a bend relief, and a chamfer set by
  distance and angle that runs on to a slanted wall. Fixed in 0.72.0, so check parts built in
  0.70.0 or 0.71.0: tapered extrudes whose sides ran through each other, `surface.thicken` on
  patches with round ends, and overlapping holes through a sheet-metal bend.

## Picks and geometry

- **Edges are picked by a point on the edge, and that point should be the midpoint.** A
  point where edges meet is refused (`[0, 0, 0] is where 3 edges meet`). After a
  fillet, the old corner point no longer lies on any edge. A pick farther than 5 % of the
  body's size from every edge is refused, but on a large body that limit is wide, so a
  sloppy pick can snap to the wrong edge. Picks must be plain numbers, not expressions.
- **One pick takes the whole tangent chain.** A rounded rim needs one point, not eight.
- **The vertical corner edges of a box from (0,0,0) to (L,W,H)** are at `[0,0,H/2]`,
  `[L,0,H/2]`, `[L,W,H/2]` and `[0,W,H/2]`. On a part centred on the origin they are at
  `[±L/2, ±W/2, H/2]`.
- **Sketch plane axes:** on `XZ` the sketch y axis is world **−Z**. A feature at height
  z is drawn at sketch y = −z. See `sc_commands.py --doc solidcraft-modeling/reference.md`.
- **Fillet before shell**, except an edge of the face the shell removes: round that one
  after the shell.
- **A big fillet keeps the far edge since 0.62.0.** A round wider than the face beside its edge
  stops on that face's far edge by default (`overflow: keep_edges`) instead of rolling past it,
  so the volume differs from older releases (r4 on a 2 mm thick plate: 1519.4 against 1476.5 mm³).
  Pass `overflow: "roll_past"` for the old shape; a fillet in a design saved before 0.62.0 keeps
  rolling past when it rebuilds.
- **A fillet that would swallow a hole or boss is refused since 0.70.0**, and the message
  says where that hole or boss is; 0.69 could drop it without a word. Use a smaller radius
  or move the feature. A `Reduce` fillet can now come out larger than before; if a later
  `solid.offset_face` or `solid.shell` then fails, try a smaller radius.
- **Fillets on opposite edges that run into each other are refused since 0.72.0**, and the
  message names a radius that builds (r4 on both top edges of a 6 mm wide block: "it builds
  at a radius of 3 mm").
- **`solid.offset_face` past the round beside the face is refused since 0.72.0** (vendor notes):
  remove the round, move the face, then round it again. 0.71.0 could leave part of the round
  standing.
- **Moving a wall beside a fillet that is wider than the ledge at its foot is refused since 0.76.0**
  (`the fillet beside this face rests on an edge`). 0.75.0 left the fillet behind with exit 0 (an r5 fillet on
  a 3 mm ledge, wall moved 2 mm: 24120 instead of 23815 mm³), so check such parts. Move the face
  first, then make the fillet.
- **A primitive cut against curved faces** (`solid.box`/`solid.cylinder` with
  `operation: cut`) can fail with `planar faces only`, according to the vendor's
  modeling reference. In 0.72.0 and later a box through a cylinder, a cylinder through a sphere
  and a slot through a fillet all cut correctly, so try the primitive first; if that
  error appears, use a sketch profile and an extrude cut instead.
- **A plain number in a sketch doesn't follow parameters.** Drive positions with
  `sketch.dimension {value: "expr"}` or expression fields (`base: ["w/2-6", 0, 0]`).
- **A slot's `width` given as a number (or `"10 mm"`) is not a dimension.** The sketch solves
  with `dof: 1`, and when a parameter moves the slot's ends the width changes too: a 10 mm
  slot from −L/2 to L/2 came out 22 mm wide after L went from 40 to 60, with exit 0. Give a
  parameter (`"width": "W"`), or add `sketch.dimension {"entities": ["a1"], "type": "radius",
  "value": 5}` on its end arc; then `eval` shows `dof: 0` and the width holds. A polygon's
  `radius` drifts the same way, and `sketch.polygon.inscribed` takes only a number there.

- **A round across the fold of a drafted wall was refused only by 0.77.0** (vendor notes); 0.78.0
  builds it again.
- **Changing an angle dimension turns only its second line since 0.74.0**; the first stays where
  it is. 0.73.0 could turn both: two free lines set from 45° to 20° came out at 8.4° and 28.4°.
  Name the line that must not move first, or fix it.

## Files and runs

- **A failing feature makes `run` and `sc_run.py` exit 1 and write nothing.** Read the
  step number in the error, fix that one step and rerun the whole script. A `batch` is
  checked before its first step, so a key error means nothing ran.
- **Keep a copy of a design before saving it in 0.72.0 or later.** The vendor says 0.71.0 warns when it
  opens the newer file and may miss something. A few shapes it can no longer rebuild
  (some shells, variable fillets, sketches on a converted mesh whose parts run through each other) open as saved but
  stop following edits; don't save over such a file. Since 0.71.0 a join that would lose part of a body, and a
  cut that would leave the body whole with the tool inside it, are refused.
- **A design from an older release can hold a body that 0.81.0 builds differently, and the routes
  disagree on it.** `eval` and `run` (also `run --in … --out`) use the rebuilt body and only warn on
  stderr. An MCP session and the app keep the saved body as a base feature that no longer follows
  earlier features or parameters: the chamfer plate above, saved by 0.79.0, opened in 0.80.0 and its length set from 40 to
  60, stayed 40 mm long with exit 0, and the CLI's `run --param` gave 60. `sc_params.py --set`
  now refuses such a design, `sc_run.py` warns and lists it under `kept_as_saved`, and `--use-rebuilt`
  runs `timeline.use_rebuilt` first (23809.6 mm³ at 60 mm, as calculated). Tell the user when the
  volume changes, because the shape does. `sc_inspect.py` measures the rebuilt body.
- **Boundary Surface with curves past their crossings** (over about 0.5 mm) was refused only by
  0.72.0. In 0.72.1 such a design follows edits again. One changed and saved in 0.72.0 keeps
  its old size until the user picks *Use Rebuilt Body* in the app (vendor notes, not
  reproduced).
- **Older designs that 0.73.0 and later rebuild differently** (vendor notes, not reproduced): text along a
  closed curve in a turned sketch group, a path pattern along a 3D arc or spline, and a repaired
  missing flat side. They open as saved with a message; compare `eval` before and after an edit.
  A shell opened beside a small step is refused when the wall is too thick for the step, with the
  largest wall that fits; before, the wall could come out too thin at one corner.
- **`surface.stitch` refuses solids that overlap since 0.75.0** and says to use Combine with Join.
  0.74.0 made one body that counted the shared part twice (two 10 mm cubes overlapping by half:
  2000 instead of 1500 mm³, with exit 0), so check such designs.
- **An export can't replace a design since 0.79.0.** `file.export` with `format: "step"` to an existing
  `part.sc` is refused; 0.78.0 wrote the STEP over the design with exit 0.
- **`surface.thicken` with `faces` leaves the copied face behind as a hidden sheet** (`Body1`, no volume).
  `eval` shows it under `open_bodies_skipped` and STEP reads back right, but an STL of the whole design comes out
  open, with no volume, so `sc_run.py --out part.stl` fails its check. Remove the sheet with a last step
  `solid.remove {"bodies": ["Body1"]}`, or export with `visible_only: true` (both: 8800 mm³, closed).
- **`--save` must not be the input file.** Write `NAME-v2.solidcraft`. `file.save {}` in a
  session also overwrites the opened file.
- **Saving over an existing design leaves `NAME.sc.bak` beside it** (the previous file),
  from `run --save` and from `sc_run.py --overwrite` alike. Mention or remove it
  when the output folder should hold only the outputs.
- **`run --results` floods the terminal** with every step's reply. Use `--quiet` and then
  `eval --json-out`.
- **STEP has no history.** An imported STEP opens as one `BaseFeature`, with no
  parameters or features to edit. Changes go on top: cut, fillet, or `solid.offset_face`.
- **A mesh can't become a STEP.** An STL, 3MF or OBJ opens as a mesh body: `run --in
  part.stl --out part.step` (or `.igs`) exits 1 with ``STEP export writes solids and surfaces, and `part` is a mesh: convert it to a solid with Convert Mesh first…``,
  and a fillet on it fails with `mesh bodies have no edges`. Mesh to mesh converts.
- **An STL or OBJ exported with `units` other than mm reads back at the wrong size**, because those
  files carry no unit and `eval` takes them as mm (a 12903.2 mm³ box written as an OBJ in inches measures
  0.79). STEP states its unit and reads back right. The scripts always export in mm.
- **Mesh volumes differ by about 0.01–0.1 %** from the B-rep (tessellation). Compare an
  STL/3MF export with a tolerance of about 1 %, and a STEP export with 0.1 %.
- **OBJ exports from 0.30.0 read back open** in `eval`: that OBJ wrote one vertex per face
  normal, so its seams weren't welded and `eval` reported `closed: false` with no volume.
  0.30.1 writes shared vertices, and `eval` reads its own OBJ closed with the same volume
  as the STL. For an older OBJ the scripts still measure it themselves (`sclib.obj_volume`,
  welded at 0.001 mm, and marked `volume_source`); by hand, verify the 3MF or STL instead.
- **Mass uses a density of 1.29 g/cm³** until `material.assign` sets a material or `body.mass` a
  mass. 0.74.0 opens a design with a `body.mass` value but ignores it, with a warning. Report
  mass only together with its material.
- **The ground grid lies on Z 0.** A part below Z 0 is cut by it in snapshots; use
  `--no-grid`.
- **`exec` never reaches the running app.** It runs on an empty headless design, or on
  `--in`, and refuses `--connect` (`exec doesn't take --connect`; earlier releases
  ignored the flag silently).
- **The CLI on PATH may be older than the app** (0.22.1 against 0.25.0 once, 0.57.0
  against 0.58.0 later; matching from 0.59.0 to 0.81.0). Commands it lacks, such as `solid.cone`, fail as unknown, and it refuses
  designs saved by the newer app (`format 41; reads up to 36`). Use the app's copy,
  which `sclib.cli()` picks.
