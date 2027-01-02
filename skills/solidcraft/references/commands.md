# Command ids by task (pinned to 0.81.0)

These ids were checked against `solidcraft-cli commands` from SolidCraft 0.81.0, which
has 1347 commands. The parameter shapes are long and change between releases, so look
them up instead of copying them from here:
- `sc_commands.py WORD…` for one-line signatures;
- `sc_commands.py --id ID` for the full text and the typed signature, `--schemas` for the
  full JSON Schemas;
- `sc_commands.py --doc solidcraft-modeling/reference.md` for worked shapes and traps.

In the parameter shapes, `expr` means a number in mm, or text such as `"thickness"`,
`"w/2 - 6"` or `"5 mm"`. Text follows parameter changes.

| Task | Ids | Key params |
|---|---|---|
| Parameters | `parameters.add`, `parameters.change`, `parameters.list`, `parameters.rename`, `parameters.delete`, `parameters.export`, `parameters.import` | `add {name, expression, unit?}`. `change {changes: {name: expr}}` takes existing names only and applies all or none. `list {filter: all\|user\|sketch\|feature}` |
| Sketch | `sketch.create`, `sketch.finish`, `sketch.edit`, `sketch.solve`, `sketch.inspect` | `create {plane: XY\|XZ\|YZ\|{origin,x_dir,y_dir}\|{face:[x,y,z]}, offset?, name?}` |
| Sketch geometry | `sketch.line`, `sketch.rectangle.two_point`, `sketch.rectangle.center`, `sketch.rectangle.rounded`, `sketch.circle.center`, `sketch.arc.center_point`, `sketch.polygon.inscribed`, `sketch.slot.overall` (give `width` as a parameter, see below), `sketch.point`, `sketch.draw.dimensioned`, `sketch.fit_curves_to_section` (new in 0.47.0: a mesh or solid body's section with the sketch plane as lines and arcs) | `rectangle.two_point {p0, p1}`, `circle.center {center, radius\|diameter}`. The reply lists the new ids in `created` (`l1`, `c1`, `c1.center`) |
| Constraints and dimensions | `sketch.dimension`, `sketch.constraint.{horizontal_vertical,coincident,tangent,equal,parallel,perpendicular,fix,midpoint,concentric,collinear,symmetry}` | `dimension {entities, type?, value, far?}`. `value: "w = 40"` adds the parameter `w` and drives the dimension with it |
| Primitives | `solid.box`, `solid.cylinder`, `solid.sphere`, `solid.torus`, `solid.cone`, `solid.wedge` (new in 0.58.0) | `box {length, width, height, corner?\|center?, operation?, body_name?}`. `wedge {length, width, height, top_x_min, top_x_max, top_z_min, top_z_max, corner?}`: the face at y = width spans those x and z ranges |
| Sketch features | `solid.extrude`, `solid.revolve`, `solid.sweep`, `solid.loft`, `solid.rib`, `solid.web`, `solid.emboss`, `solid.coil`, `solid.pipe` | `extrude {distance\|through_all\|to_next, operation?: new\|join\|cut\|intersect, direction?: positive\|negative\|symmetric, profiles?, body_name?, name?}`. A cut (extrude, revolve, sweep, loft, pipe, coil, primitives) takes `keep_removed?` (new in 0.60.1): the removed material becomes a new body |
| Holes | `solid.hole`, `solid.thread` | `hole {position:[x,y,z] on a face \| sketch (+points), diameter \| clearance:"M3", type?: simple\|counterbore\|countersink, depth?}` (through all by default) |
| Edges and faces | `solid.fillet`, `solid.chamfer`, `solid.vertex_chamfer` (new in 0.54.0), `solid.shell`, `solid.draft`, `solid.offset_face`, `solid.press_pull`, `solid.replace_face` | `fillet {edges:[[x,y,z] on the edge], radius, overflow?: keep_edges\|roll_past}` (see [gotchas.md](gotchas.md#picks-and-geometry)); `shell {faces:[[x,y,z]], thickness}` |
| Repeats | `solid.pattern.rectangular`, `solid.pattern.circular`, `solid.pattern.path`, `solid.mirror` | `rectangular {features\|bodies, dir1, count1, spacing1, dir2?, count2?, spacing2?}`. `circular {features, axis, count, angle?}`. `features` may list another pattern or mirror: name the feature it repeats too (`["Peg", "PegRow"]`) |
| Booleans and bodies | `solid.combine`, `solid.split_body`, `solid.move`, `solid.scale`, `solid.remove`, `body.rename` | `combine {target, tools:[…], operation?: join\|cut\|intersect, keep_tools?}` |
| Timeline | `timeline.inspect`, `timeline.edit`, `timeline.roll_to`, `timeline.suppress`, `timeline.delete`, `timeline.dependents`, `timeline.compute_all`, `timeline.export_script` | `edit {feature, set:{…}}`, using the field shapes `timeline.inspect` shows |
| Undo and safety | `edit.undo`, `edit.redo`, `edit.checkpoint`, `edit.restore_checkpoint` | |
| Measure and check | `inspect.measure`, `inspect.holes`, `inspect.section`, `inspect.interference`, `inspect.clearance`, `inspect.center_of_mass`, `inspect.compare`, `inspect.parameter_sweep`, `inspect.minimum_radius`, `inspect.check_body` (new in 0.75.0), `document.inspect` | `measure {bodies?, summary?}` or `{items:[1-2 selections]}`; `holes {body}` (centre, axis, diameter, depth of each); `section {plane, at?\|offset?, flip?}` |
| Materials | `material.assign`, `material.inspect`, `body.mass`, `appearance.assign` | Mass uses the assigned material. The default density is 1.29 g/cm³ |
| Files | `file.new`, `file.save`, `file.save_as`, `file.export` (or `file.export_step`/`_stl`/`_3mf`/`_obj`, new in 0.30.0, which fix the format whatever the extension; `file.export_sdf` writes a Gazebo model folder), `file.package` (new in 0.54.0: the design and every design it links as one `.sc`), `file.save_mesh`, `file.insert_step`, `file.insert_mesh`, `sketch.export_dxf`, `file.send_to_slicer`, `file.send_to_app` (new in 0.60.1; targets from `file.apps`) | `export {path, format?, bodies?, quality?}` |
| Views | `view.save`, `view.fit`, `view.home` | A view saved in the design can be passed to `snapshot --view NAME` |
| Sheet metal | `sheet.convert`, `sheet.flange`, `sheet.path_flange`, `sheet.hem`, `sheet.fold`, `sheet.unfold`, `sheet.refold`, `sheet.rules`, `sheet.flat_pattern`, `sheet.export_dxf`, `sheet.export_bend_table` | Bend rules, the segment contract and a worked part: `sc_commands.py --doc solidcraft-sheetmetal/reference.md` |
| Components | `component.create`, `component.activate`, `component.move_bodies`, `component.mirror` (new in 0.59.0), `joint.*`, `motion.*` | Assemblies and mechanisms: `sc_commands.py --doc solidcraft-mechanisms` |

**Changed in 0.81.0:** the registry grew from 1346 to 1347 ids (`annotation.rebind`), diffed against the
0.80.0 CLI's own registry; none removed. Exercised, with hand-calculated results where there is a number;
0.80.0 refuses each of these:
- `surface.thicken {faces: [[x,y,z]], thickness, operation?}` thickens faces of a solid (2 mm on the top of a
  20 mm cube: 800 mm³ as a new body, 8800 joined). It leaves a hidden sheet behind, see
  [gotchas.md](gotchas.md#files-and-runs);
- `solid.hole` takes `min_wall`, and the hole warns when less is left (Ø4, 3 mm from the side, 1.6 asked:
  `the wall beside the hole is 1 mm`); the hole is cut all the same;
- patterns and mirrors copy a `solid.emboss` (a 5×5×1 deboss three times in a 60×20×5 plate: 5925 mm³);
- `solid.torus` with a tube as wide as the ring or wider (major 10, minor 12: 28515.6 mm³);
- `surface.extend` with a negative `distance` pulls an edge back (a 30×20 sheet by −5: 450 mm²);
- `thread_clearance` on `file.export`, with `model_threads`, for printed threads (M8×1.25, 20 long, as STL:
  826.5 mm³ without, 781.7 with 0.1 mm per side; the design keeps its plain Ø8 cylinder);
- `feature_edges: true` on `file.export_obj` writes the sharp edges as `l` lines;
- `parts.insert` takes `body_name` and Torx screws (`socket_head_cap_screw_hexalobular`, ISO 14579; also
  `pan_head_…` and `countersunk_screw_hexalobular`).

**Behaves differently since 0.81.0:**
- a pattern or mirror copy of a hole that starts above the part, a variable fillet on a whole round rim and
  `face.delete` on a chamfered boss give another, right shape ([gotchas.md](gotchas.md#silent-failures)). A
  design saved by 0.80.0 with such a hole keeps its old body in a session until `timeline.use_rebuilt`;
- by the vendor's notes: a tapped hole beside a counterbore or across a slot gets its whole thread, welds
  saved earlier can be laid again on opening, an emboss whose profile runs past the picked side is refused,
  a linked part's value is refused until `component.update_links` has run, and a sweep along a helix takes
  6 to 10 times as long as in 0.79.0 (use `solid.coil`).

Also new, not exercised: `annotation.rebind` (a dry run only), `failing` in the replies of `edit.undo`,
`edit.redo` and the history marker, `sketch_notes` on `parameters.change`, `narrow_face` and `loose_edge`
findings and `tolerance_mm` on `inspect.check_body`, `x|y|z` on `sketch.project_to_surface`, several `faces`
on `surface.untrim`, a guide rail with G1/G2 ends on `surface.loft`, angle strips off solid edges on
`surface.extend`, `material` on `frame.member` and `frame.end_plate`, `follow` on `material.assign`,
`shapes: "simple"` on `canvas.to_sketch`, `whole` on `canvas.edit`, `bevel_edges` in
`form.prototype.topology`, `outputs` on `render.batch` and `follow_edge_lines` on drawing views. The 42
MCP tools are the same. All six recipes rebuilt to the same volumes.

**Changed in 0.80.0:** the registry grew from 1304 to 1346 ids, diffed against the 0.79.0 CLI's
own registry; none removed. Exercised, with hand-calculated results where there is a number; 0.79.0
refuses each of these:
- `solid.split_body` takes `more_bodies: [names]` (two 20×20×10 boxes at z 4: 2400 and 1600 mm³ each,
  the smaller pieces named `A (1)` and `B (1)`);
- `sketch.offset` takes `ends: "line"|"arc"`, which closes an open offset into a profile (a 20 mm line,
  10 high: 5 mm one side with lines 1000 mm³; `symmetric: true` with arcs, a slot, 2785.4);
- `sketch.fillet` takes `type: "curvature"` (G2; a 40×30×10 plate with one r5 corner: 11941.7 mm³, an
  arc 11946.3), and `sketch.fillet.edit {curves, type}` turns one into the other;
- `sketch.spline.rebuild {curve, tolerance?, points?}` makes a spline with fewer points (31 fit points at
  0.01 mm: 6012.1 instead of 6012.0 mm³);
- `solid.rib` takes `thickness_at: "support"`, the thickness at the foot of a drafted rib (2 mm, 5° and
  10 high, 20 long on a 40×40×5 plate: 8225.0 mm³; the default `sketch` 8575.0);
- `construct.plane.square_to_line` takes `distance` (35 mm along an edge: the plane is at x 35);
- `sketch.text` takes `width`, a box that breaks the lines, and returns the text's `size`;
- `file.list {path, pattern?}` lists a folder inside the allowed ones, and `create_folders: true` on
  `file.save` makes missing folders there; outside them both are refused;
- `file.export_step`/`_stl`/`_obj` take `units: mm|cm|m|in|ft` (STL and OBJ then read back at the wrong
  size, see [gotchas.md](gotchas.md#files-and-runs)), and STL and 3MF take `side_by_side: true`, which
  lays the parts out 5 mm apart on Z 0 for printing: same volume, other positions;
- `mesh.check {body}` says whether a mesh is closed and what `mesh.convert` would repair, without
  changing it; `inspect.classify_points` takes `classes_only: true`;
- `sketch.mirror` takes `join: true` for curves mirrored one after another across one line.

**Behaves differently since 0.80.0:**
- a chamfer wider than the gap to a pin or round boss stops at it, and a design saved before can keep its
  old body ([gotchas.md](gotchas.md#files-and-runs); `timeline.use_rebuilt` switches to the new one);
- by the vendor's notes: a small arc between two lines of a contour flange bends at the sheet rule's radius
  (pass the radius you want as the flange's bend radius); new welds start with other sizes, and in an inch
  design a plain number in a weld's formula is now inches; `surface.unstitch` can number its pieces
  differently, so check the names later steps use; a loft whose walls pass through one point is refused.

Also new, not exercised: `annotation.query`, `construct.plane.best_fit`, `scan.mesh` / `scan.mesh_source`,
`select.components` / `select.region` / `select.tangent_faces`, `form.prototype.merge_edge` /
`slide_edge`, `frame.joint_plate.joints`, `inspect.weld_check`, `weld.part.*`, `weld.library.*`,
`weld.procedure.*`, `weld.along`, `weld.like`, `weld.renumber`, `view.camera`, `distance` on
`construct.plane.along_path`, a second cylinder on `construct.plane.tangent`, `match_planar_faces` and
`match_round_faces` on `joint.create`, `from` on `route.create`, `strength` for a tangent end in
`solid.loft`, `order: "mirror"` on `surface.match` and `welds: true` on `assembly.bom`. The 42
MCP tools are the same. All six recipes rebuilt to the same volumes.

**Changed in 0.79.0:** the registry grew from 1289 to 1304 ids, diffed against the 0.78.0 CLI's
own registry; none removed. Exercised, with hand-calculated results where there is a number; 0.78.0
refuses each of these:
- `solid.extrude` with `thin: true` takes `close_ends: none|start|end|both`, a plate as thick as the wall
  over the start (sketch) end, the far end or both (30×20 outline, 2 mm wall inside, 10 high: 1840, one
  end 2672, both 3504 mm³);
- `inspect.section.curves {bodies, planes: [{plane: "XY", at: 5}]}` returns a cut as exact lines and arcs
  with each region's `area`, without a sketch (recipe 1's plate at z 5: 2342.0 mm²). The reply is long;
- `inspect.section {box: {around: [body], space}}` shows only what lies in a box;
- `inspect.value_at` `values` also takes `thickness` and `overhang` (the plate: 10 mm; its underside: 90°,
  `on_build_plate: true`);
- `inspect.parameter_variants` `export: {variant, paths: [one .stl, one .3mf]}` writes one variant and
  leaves the design as it was (recipe 2 at wall 5: the STL measures 16054.3 mm³);
- `tolerance.study.evaluate {definition}` checks a gap against its limits, worst case and predicted
  spread (30 ±0.1 less 29.8 ±0.05: 0.05 to 0.35 mm, `violated` for a 0.1 mm minimum), and
  `tolerance.study.simulate` counts good assemblies with a fixed seed;
- `sketch.spline.fit_point` `connect: true` joins the spline to points already at its ends;
- `timeline.dependents {features: […]}` checks several features as one delete, and `timeline.inspect`
  lists `created_bodies`, `changed_bodies` and `removed_bodies`.

**Behaves differently since 0.79.0:**
- `file.export` to the name of a design (`part.sc` with `format: "step"`) is refused; 0.78.0 replaced the
  design with the STEP and exited 0;
- an MCP session without `--allow-path` has no folder limit ([security.md](security.md#file-access));
- by the vendor's notes, `inspect.measure` from a cylinder's axis to a straight edge stops at the edge's
  end, so it can be larger, a line that ends square on another gets a perpendicular constraint, and
  `run` and `eval` name each sketch that did not follow the model.

Also new, not exercised: `orientation: {faces, body}` on `solid.sweep` (Square to Faces), `profile_edges`
on `surface.sweep`, curvature on all four sides of `surface.boundary`, `reverse` on `joint.create`, inch
screws, nuts and lock washers in `parts.insert`, `read_back` on `file.export` and `dry_run` on
`file.export_step` with PMI, `unlocked` on `doc.open`, `route.guide`, `motion.motor_check`,
`select.same_surface`, `timeline.inspect_pick`, `annotation.check.compare`,
`annotation.datum_system.list`, `drawing.dimension.compare`, `browser.name_order`, `browser.see_through`,
`sketch.snap.hold` and `view.roll_left` / `view.roll_right`. Chamfer's *Keep edges* is `overflow:
"keep_edges"`, which the registry text leaves out; on two plain blocks it cut past the edge with the warning
`Couldn't keep the edge here`, in 0.78.0 too. The 42 MCP tools are the same. All six recipes
rebuilt to the same volumes.

**Changed in 0.78.0:** the registry grew from 1271 to 1289 ids, diffed against the 0.77.0 CLI's
own registry; none removed. Exercised, with hand-calculated results where there is a number; 0.77.0
refuses each of these:
- `solid.extrude` `profile_offset` moves every side of the profile before extruding, so one sketch
  makes a pin and its hole with clearance (Ø10 circle, 0.2 mm, 10 high: Ø10.4, 849.5 mm³);
- `solid.fillet` / `solid.chamfer` `after: "Base"` puts the feature right after that one in the
  timeline and rebuilds the rest (r2 on a 20 mm cube before a joined lip: 8982.8 mm³);
- `solid.rib` / `solid.web` `start_mode`, `end_mode` (`auto|sketch|distance|support`) set each end
  on its own (a 20×20×4 rib in a corner, both ends `sketch`: 800 mm³);
- `inspect.undercuts {body, pull}` lists the faces that can't come free along a pull direction, and
  `clear` is true only when there are none (a cross hole Ø6 through a 20 mm cube: 377.0 mm²);
- `inspect.parameter_variants` `suppress: {feature: true}` measures a variant with a feature off and
  keeps no edit; `inspect.measure {body}` takes one name; `inspect.value_at` gives normal and draft;
- `measurement.add` / `list` / `edit` / `delete` keep a measurement in the design (`edit` and
  `delete` not exercised);
- `file.export_parts {folder, name: "{component}"}` writes one STEP per component; bodies that are in
  no component are skipped, so check `files`. `dry_run: true` lists them first;
- `file.export` to `.scad` writes OpenSCAD code; features it has no command for, such as fillets,
  become facets and are named in `warnings`. `eval` can't check it, so export it with a step, not `--out`;
- `appearance.assign` `emissive: {color, strength}` (with `color`) is accepted and saved; GLB carries it
  by the vendor's notes;
- CLI: `solidcraft-cli compare A B [--json] [--tolerance MM]` names the bodies added, removed or
  changed with both volumes (exit 0 either way), and `eval --fail-on-warnings` exits 1 on a feature warning
  (exercised on a clean design only).

**Behaves differently since 0.78.0:**
- copies made by a pattern or mirror of features take the source's material and colour, in older
  designs too: three 1 cm³ steel cubes from one pattern weigh 23.55 g; 0.77.0 said 10.43 g;
- `solid.move` with `copy: true` and no `name` is called `Copy/Move1`, not `Move1`: give it a name when
  a later step refers to it;
- by the vendor's notes, welds are rebuilt on opening and can change size, and `solid.emboss` without a target
  face follows a round it runs onto.

Also new, not exercised: `attachment` on `sketch.create` and the `construct.plane.*` commands, taper
ratios such as `1:10` in `sketch.dimension`, `coordinates` on `sketch.equation_curve`, `body.visual_style`, IPE/HEA/UPN
sections in `frame.member`, `offset` and large washers in `parts.insert`, `face_ids` on GLB export,
`annotation.graphics.read`, `form.prototype.edit_curve`, `occurrence.rename` and drawing line weights.
The 42 MCP tools are the same, with new `steps` on `run_script` and `base_frame` and `face_ids` on
`export`. All six recipes rebuilt to the same volumes.

**Changed in 0.77.0:** the registry grew from 1268 to 1271 ids, diffed against the 0.76.0 CLI's
own registry: `form.revolve`, `frame.profile_file.inspect` and `annotation.zone.check` added, none
removed. Exercised, with hand-calculated results where there is a number:
- `inspect.measure {summary: true}` returns only name, volume, bbox, faces and closed per body, plus
  `total` (two 10 mm cubes: 2000 mm³); prefer it to the full reply;
- `solid.rib` / `solid.web` `direction: "custom"` with `growth` (`[x,y,z]`, an axis, an edge or a
  sketch line) grows the wall that way; one straight run, no `extend` or `symmetric` (a 25×25×4 rib
  in an L of two plates: 12500 mm³). 0.76.0 refuses both keys;
- a pattern of a pattern (3 pegs, then that row twice: 6 pegs, 30377.0 mm³). It works in 0.76.0 too,
  whose guide said it did not.

**Behaves differently since 0.77.0** (vendor notes, not reproduced):
- a line, circle or arc tangent to a spline, conic or ellipse now really touches it (it could be off
  by up to 0.77 mm), so a saved sketch with one can move when the design opens, with a message. The
  body stays as saved; compare `eval` before and after an edit;
- `motion.simulate` and `motion.load_case` give an error when a mechanism that starts assembled
  comes apart; `require_closure: false` in `motion.simulate` returns the poses anyway;
- `solid.hole` at a point where two bodies touch can cut the other body than before: name it
  with `targets`;
- in the open app, `file.new`, an import or a close that would drop unsaved work is refused unless it
  names the design, but only when another design is open too: with one design open its changes are lost.

Also new, not exercised: `color` on `note.add` / `note.update`, `drives` and `study` on
`motion.load_case`, and rails and copes in `frame.trim`. The CLI help and the 42 MCP tools are the
same, with new `rollback_on_read_error` on `run_script` and `document` on `new_design`. All six
recipes rebuilt to the same volumes.

**Changed in 0.76.0:** the registry grew from 1264 to 1268 ids, diffed against the 0.75.0 CLI's
own registry: `assembly.clash_review.{list,save_check,set}` and `sketch.line.segment_kind` added,
none removed. Exercised, with hand-calculated results where there is a number:
- `solid.hole` `allowance` (a length, may be negative) is added to the hole's diameter and to a
  recess that `head` sizes, so one parameter widens every hole for a 3D printer while each stays an
  M3 hole (M3 with 0.2 mm: Ø3.6; `inspect.holes` shows `clearance` and `allowance`). A plain `run`
  in 0.75.0 drops the key and leaves Ø3.4. Not with `modeled`;
- `solid.hole` `clearance` also takes a text parameter (`parameters.add {name: "screw", expression:
  "\"M3\"", unit: "text"}`): changing it to `"M4"` resizes the hole. `head` still needs the size
  written out;
- `surface.thicken` `thickness: {sizes: [{at: [x,y,z], size}, {at, size}]}` tapers the wall of a
  flat sheet (40×20, 2 to 4 mm: 2400 mm³);
- `solid.loft` `keep_circle_starts: true` keeps the angle each circle was drawn from, so circles a
  quarter turn apart twist the walls (r10, 20 high: 4188.8 instead of 6283.2 mm³);
- `surface.loft` between closed outlines in one plane makes the flat ring between them;
- `assembly.clash_review.save_check` saves the overlaps found, `set {a, b, state: accepted|to_fix|open,
  reason}` records a decision, and `inspect.clearance` `review: true` then marks each pair `new`,
  `changed`, `accepted`… (a moved body showed as `changed`, with the old volume);
- `file.export_step` / `file.export` `sketch_curves` (`true` or names) and `sketch_curves_only` write
  sketch curves to STEP. SolidCraft can't read them back: `eval` warns, or fails on a curves-only file;
- `timeline.suppress` replies with `warnings` (`[{feature, warning}]`; `null` means the warning
  ended) when, for example, a joined piece now floats free. By the help text `timeline.delete`,
  `timeline.reorder` and `sketch.finish` do too. Read them after an edit;
- `sketch.arc.tangent` `direction: left|right` starts the arc square to the line, and
  `sketch.line3d` `ids` names the lines (first `sketch.options {sketch_3d: true}`).

**Behaves differently since 0.76.0:** `solid.split_body` leaves the original name on the largest
piece (0.75.0 went by the plane's side: a 40 mm box cut at x 30 kept `A` on the 10 mm piece), so
give `keep_name_at` when a later step names a piece. `solid.pattern.circular` refuses an angle that
puts every copy on the original (720° with count 3; 0.75.0 exited 0 with one hole and a warning).

Also new, not exercised: `.stpx` in `doc.open` and `file.insert_step`, `solid.move` turning until one
edge points like another, leaning sides on `sheet.flange`, `iso_4161` flange nuts in `parts.insert`,
`pointcloud.deviation` `shown_only?`, `sketch.group.make` with patterns, and `faces_one_way?` on
`surface.stitch` and `surface.midsurface`. The CLI help and the 42 MCP tools are the same, with new
`fields` on `find_commands` and `sketch_curves` on `export`. All six recipes rebuilt to the same
volumes.

**Changed in 0.75.0:** the registry grew from 1253 to 1264 ids, diffed against the 0.74.0 CLI's
own registry: `inspect.check_body`, `surface.convert_to_nurbs`, `material.contact`,
`design_notes.{add,update,delete}`, `drawing.auto_center_mark.{defaults,hide}`,
`drawing.center_line.between`, `drawing.center_mark.align` and `drawing.center_style.set` added,
none removed. Exercised, with hand-calculated results where there is a number:
- `inspect.check_body {bodies?}` says whether a body is sound: `verdict` is `sound`, `usable`
  (notes only) or `errors`, with a `why` per finding. `verdict: null` with `complete: false`
  means something, such as a mesh body, was not checked; that is no pass. It judges the
  geometry, not the size, so still compare the volume;
- `body.mass {body, mass}` (kg) gives one body its real mass, such as a bought motor drawn as a
  block; `eval`, `sc_inspect.py` and `component.properties` then report it, and `mass: null` takes
  it off;
- `component.properties` `about: {axis: "Z"}` (or an edge, a round face, a construction axis)
  returns the moment of inertia about that line (a 0.5 kg 40×20×10 box at the origin: 333333 g·mm²);
- `solid.rib` / `solid.web` `fillet` rounds the roots where the wall meets the part, with
  `operation: "join"` only (r2 on a 25×25×4 rib: 12500 to 12582.8 mm³). A plain `run` in 0.74.0
  drops the key and leaves the roots sharp;
- packed STEP (`.stpZ`, `.step.gz`) opens (inserting it not exercised); 0.74.0 refuses it. Writing one is refused;
- `surface.convert_to_nurbs` puts picked round or flat faces on NURBS form, volume unchanged;
- `design_notes.add {text, features?}` stores why something was done in the design.

Also new, not exercised: `sketch.constraint.symmetry` across a plane for 3D sketches,
`component.delete` `components?`, `sheet.recognize` `keep_radii?`, `mesh.reduce` and
`mesh.convert` `replace_source?`, `form.prototype.weld` `within?`, `view.normal_to` `section?`,
`drawing.dimension.add` `alternate_unit?`, and `visible` per body in `document.inspect` and
`inspect_design`. For a screw or pin in a hole, the vendor's mechanisms guide now says to give the
joint a `circle` on both parts: a `point` stays behind, with no error, when a parameter moves the
hole. The MCP tools are the same 42. All six recipes rebuilt to the same volumes.

**Changed in 0.74.0:** the registry grew from 1247 to 1253 ids, diffed against the 0.73.0 CLI's
own registry: `sketch.snap.{next,previous}`, `form.prototype.{interpolate,cage_check}`,
`annotation.zone` and `appearance.identification_color` added, none removed. New options,
exercised with hand-calculated results:
- `solid.fillet` `between_faces: [a, b]` also takes two flat faces with one straight chamfer
  between them and replaces the chamfer with a round (a 3 mm chamfer on a 40×20×10 box, then
  radius 4: 7862.7 mm³); 0.73.0 refuses it;
- `solid.parting_draft` `angle2` drafts the side opposite the plane normal at its own angle (a
  20 mm cube cut at mid-height, 5° and 2°, `method: "shrink"`: 7522.2 mm³);
- `inspect.section` `follow: true` with `save` and a named construction plane: the saved section
  moves with the plane when a parameter changes (`{body, face}` and `{feature, path}` supports
  not exercised);
- `surface.loft` `keep_between: [first, last]` shapes the loft by every section and keeps the
  part between two of them. Earlier CLIs drop the key in a plain `run` and keep the whole loft;
- `inspect.measure` with a flat face in `items` returns `area_moments` (40×20 face: 26666.7 and
  106666.7 mm⁴); an edge as the second item sets the X axis;
- `inspect.holes` reports `thread_depth` for a tapped hole;
- `appearance.identification_color {body|feature|component, color}` marks a body without changing
  its appearance or volume.

Also new, not exercised: `file.export` `couplings?`, `follower_margin?`, `floating_base?`,
`physics_scene?`, `link_names?` and `name?`, `file.send_to_slicer` `objects?`,
`file.export_view_dxf` `tangent_edges?`, `construct.plane.midplane` `other_bisector?`,
`surface.fillet` `hold?`, `surface.chamfer` `reference?`, `form.pipe` `start?` and `end?`,
`pointcloud.deviation` `mesh?`, `frame.rotate_member` `line_1?` and `line_2?`, `route.check`
`guide?`. By the help text, `surface.{extrude,revolve,sweep,loft,boundary}` now leave construction
curves out unless `omit_construction: false`, and a STEP export with a hidden body keeps the
components of the shown ones instead of going flat. The MCP tool list and the CLI help are
unchanged. All six recipes rebuilt to the same volumes.

**Changed in 0.73.0:** the registry grew from 1241 to 1247 ids, diffed against the 0.72.1 CLI's
own registry: `surface.inset`, `inspect.section.measure` and `drawing.manual_weld.{add,edit,inspect,remove}`
added, none removed. New options, exercised with hand-calculated results:
- `inspect.section.measure {plane, at?|offset?, bodies?}` returns the exact area, perimeter,
  centroid and hole count of a cut without showing or changing anything (the plate at z 5:
  2342.0 mm²). Use it where a section picture was the only check;
- `solid.split_body` `tool: {body, point}` with `tool_sheet: "body"` takes a solid tool: the
  part inside it and the rest become two bodies, and the tool stays. `point` is still required;
- `solid.hole` and the primitives take `target_features: [names]`: every body those features make
  is cut, including the copies when the pattern is named too (`["A", "Row"]`; `["A"]` alone cuts
  only the original). `targets` still names bodies;
- `solid.pattern.path` `even_spacing: true` with `count` spreads the copies over the whole path,
  in place of `spacing` or `distance`;
- `surface.inset {body, distance, keep}` trims a sheet back from its outline (40×20 by 2 mm:
  576 mm²); `keep` is a point on the part to keep;
- `file.export_step` / `file.export` `ap242_edition: 3|4` changes the edition the STEP declares
  (default 1). `eval` reads the edition 4 file back with the same volume.

Also new, not exercised: `solid.align` `match_axes?`, `solid.move` `follow_bodies?`,
`surface.unstitch` `edges?`, `surface.stitch` `stays_surface?`, `surface.edit_face` rows, columns,
regions and `falloff?`, `sketch.text` font from a text parameter, `sketch.pattern.circular` count 1,
`joint.drive` `keep?`. `inspect.thickness` now reports `complete`: when it is false, `below_min: 0`
is no pass. A blind `solid.hole` deeper than the part carries a `warning` that it goes right through
(`run --results` shows it; `eval` does not). The MCP tool list is unchanged.

**Changed in 0.72.1:** nothing here. The registry with all schemas, the help and the bundled guides
are identical to the 0.72.0 CLI's. It is a fix release for Boundary Surface and for designs
that opened with a body twice; see [gotchas.md](gotchas.md#files-and-runs).

**Changed in 0.72.0:** the registry grew from 1236 to 1241 ids. The command bindings in the
vendor's 0.71.0 and 0.72.0 Python wheels add `design_notes.{record,list,clear}`,
`form.edit_face.move` and `inspect.terminals` (pads, pins and sockets of a body), and remove
none. Every id this file and the scripts pin is still present. New option, exercised:
- `solid.draft` `tangent: true` fills the undercut under a sphere, an axial torus or a
  lying cylinder down to the `neutral` plane: `{faces: [[0,0,19]], neutral: "XY", angle: 0,
  tangent: true}` on an r10 ball centred at z 9 gave 4952.2 mm³, as calculated. The plane has
  to cut the part below the ball's middle and leave room for the fill, else it is refused.

Also new, not exercised: `solid.loft` sections from a flat loop of a 3D sketch
(`profiles_3d`), `solid.rib` / `solid.web` `copies_keep_side?` (default true: a mirrored or
patterned one-sided wall keeps the side it took), `inspect.holes` `stages` in the reply (the
full profile of a hole that diameter, counterbore and countersink don't describe),
`parameters.change` `mate_warnings` in the reply, `file.export_sdf` `mesh_uris?` and
`simple_collisions?`, `doc.open` `stackup?` (KiCad boards), `sketch.blend_curve3d`
`continuity?`, `surface.edit_face` moves as expressions, and `transparent?` on the MCP
`screenshot` tool. The MCP tool list is unchanged.

Behaviour changes that touch this skill are in [gotchas.md](gotchas.md): thousands
separators, sizes that disagree, refused fillets and face offsets, and the vendor's known
wrong-part cases. All six recipes rebuilt to the same volumes.

**Changed in 0.71.0:** the registry grew from 1223 to 1236 ids, diffed against the 0.70.0
CLI's own registry: 13 added, none removed, and every id this file and the scripts pin is
still present. New options, exercised:
- `solid.fillet` `between_faces: [a, b]` with `radius`: rounds only the edges two adjacent
  faces share (plain `faces` rounds each face's whole boundary);
- `solid.fillet` `type: "full_round"`, `faces: [side, end, parallel side]`: the sides set
  the radius, so give no size, `edges` or `between_faces`;
- `solid.rib` `operation: "new"` keeps the rib as its own body (`solid.web` has it too, not
  exercised). 0.70.0 ignores the key in a plain `run` and joins;
- `sketch.constraint.horizontal` `points` takes 2 to 200 points in one step (`vertical` and
  `horizontal_vertical` list the same, not exercised).

Also new, not exercised: `file.insert_step` `translate?`, `file.export` / `file.insert_mesh`
`.osd` (SprutCAM), `doc.open` `pmi?`, `document.inspect` `history?`,
`inspect.interference` `thread_from_drill?`, `solid.hole` `body?`, `surface.fillet`
`type: chord|curvature`, `surface.loft` `centerline?`, `select.sharp_edges` `convexity?`.
Added ids, look them up with `sc_commands.py --id ID` first:
`surface.tspline.{attach,band,continue,detach,edge_order,fill,join,mark,replace,weight,weight_range}`
and `weld.{copy,standard}`. The MCP tool list is unchanged.

Behaviour changes that touch this skill are in [gotchas.md](gotchas.md): thousands
separators, refused joins and cuts, and the vendor's known wrong-part cases. All six
recipes rebuilt to the same volumes.

**Changed in 0.70.0:** the registry grew from 1209 to 1223 ids, diffed against the 0.69.1
CLI's own registry: 14 added, none removed, and every id this file and the scripts pin is
still present. Most changed signatures on pinned ids only spell out `name`, `body_name`
and `body_names` in full. New options on pinned ids, exercised:
- `solid.pattern.rectangular` / `solid.pattern.circular` `faces: [[x,y,z] | face names]`
  with `body?`: repeat a pocket, hole or boss by its faces, cut from or joined to its body;
- `timeline.rollback` `feature: id|name` (the marker goes right after it) instead of
  `position`; `timeline.roll_to` takes one of the two as well;
- `parameters.add` / `parameters.change` `value`, another name for `expression`.

Also new, not exercised: `solid.rib` / `solid.web` `draft?` and `pull?` (the vendor notes
a mirrored copy can taper the wrong way), `view.apply` `camera?: {eye, target, up?, fov?,
roll?}`, `edit.restore_checkpoint` `expected_revision?`, `material.assign` /
`appearance.assign` `entry` (a library entry), `file.export_step` with a component as
root, `sketch.offset` `free_ends?`, `construct.plane.tangent` `point?`,
`assembly.constraint.create` `center_faces?`. Added ids, look them up with
`sc_commands.py --id ID` first: `solid.solid_sweep` (carry a body along a path and keep,
join or cut what it passes through; the vendor notes a swept ring can lose volume, so
check it), `surface.from_net`, `form.extrude`, `inspect.distance_to_body`,
`timeline.use_rebuilt`, `view.quick_measure`, `view.wireframe`,
`drawing.dimension.{attach,snaps}`, `drawing.dimension_spacing.set` and
`library.entry.{favorite,picks,status,update}`.

Behaviour changes in the release notes that touch this skill: a fillet that would swallow
a hole or boss it cannot keep is now refused, naming where it is (0.69 could drop it
silently); a `Reduce` fillet can now come out larger; designs saved by 0.69 with more than
about 14 MB of design text don't open. All six recipes rebuilt to the same volumes.

**Changed in 0.69.1:** the registry grew from 1188 to 1209 ids. The command bindings in the
vendor's 0.68.0 and 0.69.1 Python wheels add 22 ids and remove none (`drawing.revision_table`
is in the wheels but not the registry, which may explain the net 21). Every id this file and
the scripts pin is still present. New options on pinned ids, all exercised:
- `inspect.holes` `within?: {min:[x,y,z], max:[x,y,z]}` (world mm): only holes whose entry
  point lies in the box are listed and counted; `outside_within` says how many were left out;
- `inspect.interference` `limit?`: list only the largest N overlaps; `count` still counts
  all of them and `omitted` plus `total_volume_mm3` are added (`limit: 0` lists none);
- `timeline.reorder` / `timeline.reorder_many` `before?` / `after?` (a feature id or name)
  instead of `position`, exactly one of the three; a move that would break a later feature
  is still refused unless `allow_errors`.

Also new, not exercised: `file.export_step` `named_selections?` (saved face-only selections
as STEP names, flat file), the `screenshot` MCP tool's `fit?`. Added ids, look them up with
`sc_commands.py --id ID` first: `body.mass` (leave a body out of the mass), `sketch.helix`,
`solid.convert_blend` (fillet ↔ chamfer), `surface.tspline{,.merge,.move_points,.net,.split}`,
`surface.edit_face`, `form.edit_face`, `form.prototype.{make_circular,pull}`,
`browser.{show_all,swap_visibility,expand_visible}`, `drawing.parts_list.renumber` and
`weld.{sequence,suppress,to_bodies}`, `weld.symbol.{delete,look,visibility}`. Mesh export can
print an informational `face N: reaches the 25° asked …` line on stderr; it is not an error.
The MCP tool list is unchanged.

**Changed in 0.68.0:** the registry grew from 1181 to 1188 ids. The command bindings in the
vendor's 0.67.0 and 0.68.0 Python wheels add 9 ids and remove none; they leave out 43
`drawing.*` ids (many `….planned` placeholders), so the net 7 suggests two such unbound ids
went away, which the wheels cannot show. Every id this file and the scripts pin is still
present. For the pinned ids the only new parameters are options, listed from their help text
(only `visible_only` was exercised):
- `file.export` and `file.export_step`/`_stl`/`_3mf`/`_obj` `visible_only?`: only the bodies
  the view shows; refused together with a non-empty `bodies` and when no body is visible;
- `solid.extrude`, `solid.revolve`, `solid.sweep`, `solid.pipe`, `solid.coil`, `solid.emboss`
  `target_features?`, `solid.combine` `tool_features?`, and `solid.move`, `solid.align`,
  `solid.scale`, `solid.remove` `body_features?`: name upstream features instead of bodies,
  taking the bodies they create; `solid.combine` `target`/`tools`, `surface.thicken`
  `bodies`/`thickness` and the `bodies` of `solid.align`/`solid.remove`/`solid.scale` became
  optional to allow that;
- `construct.plane.offset` `reverse?` (the plane faces the other way);
- `solid.thread` `start_on_face?` (default true: the groove starts on the cylinder's own
  frame and turns with the part; false keeps the older world-axis start).

Added ids, not exercised, so look them up with `sc_commands.py --id ID` first:
`solid.parting_draft` (drafts every wall away from a parting plane, optionally splitting the
body), `frame.joint_plate{,.check}`, `drawing.revision`, `drawing.revision_table` and
`form.prototype.{freeze,smooth,isolate,detach_surface}`. New CLI flag: `run`/`eval
--fail-on-import-warnings` (see [cli.md](cli.md)). The MCP tool list is unchanged.

Recipes 1 to 6, the eval `--param` preview (13042.9 mm³), the curved-face primitive cuts,
the parameter-name, unknown-key, mesh-to-STEP and OBJ gotchas and the cleanup of the headless
server after success, error, SIGTERM, Ctrl-C and SIGKILL give the documented numbers and
errors. The big-fillet and slot-width checks were not re-run for this release.

**Changed in 0.67.0:** the registry grew from 1172 to 1181 ids (none removed), diffed
through the command bindings in the vendor's 0.66.0 and 0.67.0 Python wheels. Every id this
file and the scripts pin is still present. For the pinned ids the only new parameters are
options, listed here from their help text (only the namespaced names were exercised):
- `parameters.add` accepts a namespaced name (`case.wall`) once
  `parameters.group.create {name: "case", namespace: true}` made the namespace;
  `sc_params.py --set case.wall="5 mm"` and `sc_verify.py --param` handle such names;
- `parameters.list` `include_user_groups?`; the `parameters.export` reply adds
  `not_exported` (dimension parameters left out) and `note`;
- `file.export` and `file.export_step` `instance_suffix?: false` drops the `:1`, `:2` from
  the occurrence names of a STEP assembly (not together with `structure: products`);
- `solid.pattern.rectangular` `distance1`/`distance2` take `count_total`: the extent then
  includes the seed's own width;
- `solid.split_body` `trim_planes?`, `trim_piece?` (cut by several planes, keep one piece);
- the `inspect.clearance` reply adds `intended`: pairs declared as meant to touch, which
  `overlaps` and `near` then leave out.

Added ids: `parameters.group.{create,rename,assign,delete}` (`create` checked here), and,
not exercised, so look them up with `sc_commands.py --id ID` first:
`assembly.intended_contact.{add,list,remove}` (saves such a pair in the design),
`parts.hole_size` (the screw size a hole was made for) and `engine.script_types`
(TypeScript declarations for the new `run_script` tool, see [cli.md](cli.md#mcp-what-the-scripts-use)).

Recipes 1 to 6, the curved-face cut checks, the big fillet, the slot-width drift and the
other gotcha checks run for this release give the documented numbers and errors.

**Changed in 0.66.0:** the registry grew from 1169 to 1172 ids (none removed), diffed
through the command bindings in the vendor's 0.65.0 and 0.66.0 Python wheels. Every id this
file and the scripts pin is still present. For the pinned ids the only new parameters are
options:
- `inspect.measure` `limit?`, `offset?` (page the bodies; `total` then sums **the page only**)
  and `count_only?` (just `body_count`); `document.inspect` `limit?`, `offset?` page bodies and
  timeline. Without them nothing is cut off, so the scripts are unaffected;
- `file.export_step` `structure?: products` writes one STEP product per body, named after it,
  under one assembly; not together with face names or PMI;
- `parameters.export` `include_model?` adds sketch dimensions and feature inputs, with their
  owner and input label, to the user parameters.

By their help text, `solid.shell` opens up to 4096 faces (was 1000) and
`timeline.export_script` now exports components, placements and joints (not re-checked here).
Added ids (not exercised, so look them up with `sc_commands.py --id ID` first):
`solid.living_hinge` (slot rows that let a plate bend), `surface.rebuild` and
`select.dimensions_on_click`.

Recipes 1 to 6, the curved-face cut checks, the big fillet, the slot-width drift and the
other gotcha checks run for this release give the documented numbers and errors.

**Checked in 0.65.0:** the registry grew from 1167 to 1169 ids. Every id this file and
the scripts pin is still present, and recipes 1 to 6 and the curved-face cut checks give
the documented numbers.

**Changed in 0.64.0:** the registry grew from 1160 to 1167 ids (none removed), among them
`drawing.center_circle.{add,edit,inspect,remove}`, `drawing.center_marks.from_holes` and
`file.export_face_dxf` (`{body, point, path?}`: one planar face as DXF, returned as text
without `path`). Every id this file and the scripts pin is still present. The only new
parameters are options:
- `curved_faces?: shaped|chord` on `file.export`, `file.export_stl`, `file.export_3mf`,
  `file.export_obj` and `file.save_mesh` (`chord` gives a lighter mesh of the same volume);
- `file.export` `model_threads?: none|all|[names]` writes real threads into the exported
  file only; the STEP/STL/SDF export replies add `modelled_threads`;
- `inspect.interference` and `inspect.clearance` replies add `thread_hand_mismatches`;
- `document.close` `discard?` throws away unsaved work: never pass it unasked;
- `reply: full|short` on `drawing.create`, `drawing.open`, `config.activate` and
  `config.table`; `sketch.insert_dxf` `layers`, `by_layer`, `three_d`, `flatten`.

Recipes 1 to 6 and the gotcha checks give the numbers documented for 0.63.0, and `run`
and `eval` now print import warnings on stderr.

**Changed in 0.63.0:** the registry still has 1160 ids (none added or removed), diffed
through the command bindings in the vendor's 0.62.0 and 0.63.0 Python wheels. Every id this
file and the scripts pin is still present. 29 commands changed their help text, and the only
new parameters are options:
- `file.export_step` `persistent_face_names?: bool` names every face that `face_names` leaves
  out by its persistent name (the one `model.faces` lists);
- `solid.align` and `occurrence.align` `coaxial?`; `weld.create` `face2?`;
- the MCP `screenshot` tool takes `labels: "bodies"`, as `snapshot --labels bodies` does;
- `solid.hole`: a `thread_depth` past the wall it reaches threads that whole wall with a
  warning instead of being refused; `inspect.minimum_radius` leaves hidden bodies out by default;
  `inspect.hole_stacks` lists mesh bodies under `unchecked`;
  `sketch.constraint.symmetry` without `mode` tries `lines` for two lines whose ends cannot
  mirror; `sketch.dimension` measures a point or circle to a circle along x or y.

Recipes 1 to 6, the fillet `overflow` volumes (1519.4 and 1476.5 mm³), the `wall = 4`
preview (13042.9 mm³) and the other gotcha checks give the numbers and errors documented
for 0.62.0.

**Changed in 0.62.0:** the registry grew from 1144 to 1160 ids (16 more, none removed),
diffed through the command bindings in the vendor's 0.61.0 and 0.62.0 Python wheels. Every id
this file and the scripts pin is still present. 16 signatures changed, and for the pinned ids
the change only adds options:
- `solid.fillet` `overflow?: keep_edges|roll_past`. A round bigger than the face beside its
  edge now ends on that face's far edge (`keep_edges`, the default for a new fillet) instead of
  rolling past and swallowing it (`roll_past`, as before and as fillets in older designs
  rebuild). An r4 round on a top edge of a 40×20×2 box gives 1519.4 mm³ by default and 1476.5
  with `roll_past`; a round smaller than the side face, as in the recipes, is unchanged;
- `file.save`, `file.save_as` `also_export?: [stl|3mf|step]` also writes the design beside
  the saved file with the same base name (`part.sc` → `part.stl`, `part.step`); a failed
  export is listed in `also_exported` and does not fail the save. The skill still exports
  with `--out`, which it reads back;
- `solid.thread` `clearance?` (radial, moves the modelled profile off the material for
  printed fits); `solid.split_body` `keep_name_at?: [x,y,z]` (the piece that keeps the name);
- `inspect.interference` `exclude_pairs` takes `[a, b, reason]` (declares the overlap
  intended for the session) and `against: "*"`; each overlap now carries an `intent`;
- `view.save` warns when the name is a standard view (`top`, `iso`, …), which `view.apply`
  turns to first; `config.activate`/`.preview` `refuse_failures?`; drawing `text_height`.

Added ids (not exercised, so look them up with `sc_commands.py --id ID` first): `view.level`,
`weld.edit`, `frame.end_plate.split`, `config.rebuild_all`, `plugin.last_failure`,
`library.create` and `library.entry.*`/`library.places.*` (part libraries). Designs are saved
in format 89, which older releases open only with a warning; a design from 0.61 rebuilds the
features whose kernel results changed once on its first open (release notes). `mcp` gains
`--step-log FILE` (see [cli.md](cli.md)), and the Python package's `connect()` takes
`allow_paths`.

Plate, bracket (its `wall` edit and the `eval --param` preview), flange, the slot-width and
polygon-radius checks and the gotchas give the numbers and errors documented for 0.61.0;
the mesh exports, `solid.wedge`, `solid.vertex_chamfer`, `component.mirror` and
`keep_removed` still build.

**Changed in 0.61.0:** the registry grew from 1143 to 1144 ids (1 more, none removed), diffed
against the 0.60.2 dump. Every id this file and the scripts pin is still present, and the help
text is unchanged. 13 signatures changed; for the pinned ids the change only adds options:
- `sketch.slot.overall`, `.center_to_center`, `.center_point`, `sketch.circle.two_point` and
  `sketch.polygon.inscribed`/`.circumscribed` take expressions as point coordinates
  (`"p0": ["-L/2", 0]`), and the points follow the parameters. A 10 mm wide, 5 mm thick slot
  from −L/2 to L/2 gives 1892.7 mm³ at L = 40 and 2892.7 at L = 60, **if its `width` is a
  parameter**; as a number the width drifts (see [gotchas.md](gotchas.md#picks-and-geometry));
- `sketch.dimension` `far?: [ids]` measures to the far edge of those circles or arcs: two
  circles, both named, `value: 50` gives an overall extent of 50;
- `drawing.export` `new_file?` (true refuses an existing file); `route.check` `wall?`.

Added id (not exercised, so look it up with `sc_commands.py --id ID` first):
`form.prototype.make_symmetric` (mirrors one side of a Form onto the other). Designs are saved
in format 88, which older releases open only with a warning. The app ID is now
`io.tangencylabs.solidcraft`, so macOS asks again for the app's permissions (release notes).

Plate, bracket (and its `wall` edit and history replay), flange, the mesh exports,
`solid.wedge`, `solid.vertex_chamfer`, `component.mirror`, `keep_removed` and the gotchas give
the same numbers and errors as on 0.60.2.

**Changed in 0.60.2:** the registry grew from 1141 to 1143 ids (2 more, none removed). Every
id this file and the scripts pin is still present. Signatures were diffed through the command
bindings in the vendor's 0.60.1 and 0.60.2 Python wheels: 40 changed, and for the pinned ids
the change only adds options:
- `solid.rib`, `solid.web` `symmetric?` (default false) grows the wall to both sides: a 2 mm
  rib of 36 mm between two plates 12 mm apart, sketched halfway, adds 864 mm³ instead of 432;
- `solid.extrude` `to2` (second side) and `solid.revolve` `to` also take `{plane}` or
  `{construct_point}` and follow it: a 10×10 profile up 5 and down to a plane at −8 gives
  1300 mm³; `to2` refuses a slanted plane, `revolve` a plane that doesn't hold the axis;
- `solid.thread` and `solid.hole` know the `camera_filter` series (lens filter threads);
- `keep_removed` names the kept body with `body_name`.

Added ids: `inspect.face_kernel_info {body, face}` (surface kind, edges, area and the feature
that made one face) and `inspect.surface_types` (colours faces by surface kind, display only).
Many sizes given as no number are now refused with the input's name, where earlier releases
quietly built the default. Designs are saved in format 87, which older releases open only with
a warning.

Plate, bracket (and its `wall` edit and history replay), flange, the mesh exports,
`solid.wedge`, `solid.vertex_chamfer` and the gotchas give the same numbers and errors as on
0.60.1.

**Changed in 0.60.1:** the registry grew from 1132 to 1141 ids (9 more, none removed),
diffed against the 0.59.0 dump. Every id this file and the scripts pin is still present.
41 signatures changed; for the pinned ids the change only adds options:
- `keep_removed?` on every cut (`solid.extrude`, `revolve`, `sweep`, `loft`, `pipe`,
  `coil`, `box`, `cylinder`, `sphere`, `torus`, `wedge`, `cone`, `surface.thicken`): a
  20×20×10 box cut by a Ø10 cylinder keeps 3214.6 mm³ and gives a second 785.4 mm³ body;
- `solid.extrude` `to_next?` (or `extent: to_next`): a Ø4 profile on XY runs up to a roof
  box at z = 20 (251.3 mm³); `solid.hole` can end at `{plane}` or `{construct_point}`;
- `sketch.offset`/`sketch.blend_curve` `construction?`; `solid.thread` `cone_tip?`;
  `construct.plane.offset` from a sketch and `centred?`; `file.export_sdf` `gravity?`;
  `document.close` `then_activate?`; `sketch.export_dxf` now leaves construction out.

Added ids (none exercised, so look them up with `sc_commands.py --id ID` first): `file.apps` and `file.send_to_app` (an app the user
added in Send to App; it opens another app, so only when asked), `assemble.cancel`,
`drawing.template.import` (an SVG sheet format to `.scdwg`), `route.accept`,
`route.body` (a cable body), `weld.execution_class` (EN 1090-2), `weld.export`
(CSV/JSON), `weld.import_points`. MCP `screenshot` is now a core tool, and `mcp
--step-mode` is new (see cli.md).

Plate, bracket (and its `wall` edit and history replay), flange, the mesh exports,
`solid.wedge` (1500 mm³), `component.mirror` (250 mm³ per occurrence) and the gotchas give the same
numbers and errors as on 0.59.0.

**Changed in 0.59.0:** the registry grew from 1124 to 1132 ids (8 more, none removed),
diffed against the 0.58.0 dump. Every id this file and the scripts pin is still present.
18 signatures changed; for the pinned ids the change only adds options:
- `solid.extrude`, `solid.rib`, `solid.web` `whole_curves?` (default true: one face per
  spline or ellipse); `solid.mirror` `components: [names]` mirrors whole components (see
  `component.mirror`); `sheet.flange` `profile?` (a closed sketch as the flange outline);
- `edit.restore_checkpoint` `keep?` (true keeps that checkpoint and later ones to return
  to again); `drawing.check` also reports `records`.

Added ids (only `component.mirror` and `annotation.check` were exercised, so look the
rest up with `sc_commands.py --id ID` first):
- `component.mirror {components, plane, as?: instance|opposite_hand}`: a 10×5×5 box in a
  new component mirrored on `YZ` gives a second `Part:2` occurrence (250 mm³ each; `eval` counts both, 500 mm³ in total);
- `annotation.check` (what the 3D annotations lack, with a fix per finding);
- sheet-metal bend notes: `sheet.bend_notes.add`, `bend_note.list`, `.place`, `.delete`;
- `assemble.begin`, `assemble.finish` (interactive drag mode in the app).

Plate, bracket (and its `wall` edit), flange, `solid.wedge` (1500 mm³), `new_component`
and the gotchas give the same numbers and errors as on 0.58.0.

**Changed in 0.58.0:** the registry grew from 1090 to 1124 ids (34 more, none removed),
diffed against the 0.57.0 standalone copy. Every id this file and the scripts pin is still
present. 41 signatures changed; for the pinned ids the change only adds options:
- `operation: new_component` (with `component_name?`, `new_component?`) on `solid.box`,
  `solid.cylinder`, `solid.sphere`, `solid.torus`, `solid.cone`, `solid.revolve`,
  `solid.sweep`, `solid.loft`, `solid.pipe`, `solid.coil` and the new `solid.wedge`: the new
  body goes into a new component under the active one;
- `solid.loft` `continuity?: [g0..g3, g0..g3]` for how each end meets its section's
  extrusion; `solid.split_body` `whole_curves?`; `file.send_to_slicer` sends the bodies of
  one component as one 3MF object.

Added ids (listed in the registry; only `solid.wedge` and `new_component` were exercised,
so look the rest up with `sc_commands.py --id ID` first):
- modeling: `solid.wedge` (20×10×10 with a 10×10 top face gives 1500 mm³),
  `sketch.dimension_tolerance` (± or fit tolerance on a sketch dimension);
- 3D annotations (PMI): `annotation.begin`, `.finish`, `.cancel`, `.choices`, `.list`,
  `.standard`, `annotation.datum.*`, `annotation.frame.*`, `annotation.plane.*`;
- review markups: `markup.add`, `.edit`, `.delete`, `.list`, `.image`, `.reply`,
  `.resolve`, `.reject`, `.reopen`, and `view.review`;
- welds: `weld.status`, `weld.size_up_to`, `weld.symbol.place`;
- display: `body.triangle_edges` (draws a mesh body's triangle edges).

Plate, bracket (and its `wall` edit), flange, `solid.vertex_chamfer` (998.667 mm³) and the
gotchas give the same numbers and errors as on 0.57.0.

**Changed in 0.57.0:** the registry grew from 1062 to 1090 ids (28 more). Every id this file
and the scripts pin is still present. No 0.55.0 copy was left to diff against, so the new
ids are not listed here; find one with `sc_commands.py WORD` and read it with `--id` first.
`solid.vertex_chamfer` (998.667 mm³ on the 10 mm cube) and the recipes give the same
numbers as on 0.55.0.

**Changed in 0.55.0:** the registry grew from 1028 to 1062 ids (34 more). Every id this file
and the scripts pin is still present. No 0.54.1 copy was left to diff against, so the new
ids are not listed here; find one with `sc_commands.py WORD` and read it with `--id` first.
`solid.vertex_chamfer` (998.667 mm³ on the 10 mm cube) and the recipes give the same
numbers as on 0.54.1.

**Added in 0.54.x** (16 ids since 0.53.0, all from 0.54.0, none removed; 0.54.1 itself only
fixes opening 0.53 designs with a Custom thread. `solid.vertex_chamfer` and `file.package`
were exercised (a 2 mm corner chamfer on a 10 mm cube gives 998.667 mm³); the rest are
only listed in the registry, so look each up with `sc_commands.py --id ID` first):
- modeling: `solid.vertex_chamfer`, `solid.cam` (lift cam from dwell/rise stages),
  `sketch.blend_curve3d`, `document.certify_geometry` (`{on}`: prove blend accuracy;
  off by default, which builds fillets, chamfers and shells several times faster);
- checks: `inspect.holes`, `inspect.machinability`, `inspect.tolerance_stack`,
  `inspect.sweep_clearance`, `inspect.free_occurrences`;
- assemblies and motion: `assembly.stability`, `motion.load_case`;
- files and UI: `file.package`, `view.timeline`, and the live-screen plugin commands
  `plugin.screen`, `plugin.screen_run`, `plugin.screens`.

**Added in 0.53.0** (18 ids, none removed; listed in the registry, not exercised here, so
look each up with `sc_commands.py --id ID` first): `solid.tab_slot`,
`sketch.constraint.pierce`, `surface.offset_curve`, `inspect.where_used`,
`inspect.fastener_rationalize`, `file.locks`, `assembly.propagate`,
`component.link_mode`, `occurrence.enable`, `plugin.precompile`, `sketch.brush_3d`, five
`sketch.*_ink` commands and two `browser.*` display commands.

**Added in 0.25.0** (missing from the 0.22.1 CLI):
- solids and sketches: `solid.cone`, `sketch.arc3d`, `sketch.transform`, `sketch.toggle_diameter`, `sketch.spline.insert_point`, `canvas.to_sketch`;
- files: `file.send_to_slicer`, `file.open_in_easyprint`;
- rendering: `render.batch`, `render.compare`;
- views: `view.fit`, `view.home`, `view.perspective`;
- other: `edit.repeat`, `document.revision`, `component.copy_bodies`, `occurrence.reparent`, and a few `appearance.*` commands.
