# Commands and tools (0.1.1)

Two ways in: a dedicated MCP tool (`text_add`, `shapes_offset` …, ~134 of them; find one
with `scripts/sc_tools.py WORD`, its arguments with `--name TOOL`), or an engine command
through `command_execute {"command": "shape.add-rect", "params": {…}}` (also
`stencilcraft-cli run --command JSON`). A tool name is the command name with `.`/`-` as `_`.
Every edit is one undo step (`edit.undo`); a refused call changes nothing.

Params must match exactly: an unknown or a missing field is refused with "data did not match
any variant of untagged enum Command". `?` marks an optional field. Lengths in mm, y down.

## Engine commands without their own tool

| Command | Params |
|---|---|
| `document.new` | `{width_mm, height_mm}`: empty board, one layer `base` (keeps the old kerf) |
| `document.set-board` | `{width_mm, height_mm}` |
| `shape.add-rect` / `shape.add-ellipse` | `{x, y, width, height}` (top-left corner) |
| `shape.add-rounded-rect` | `{x, y, width, height, radius}` |
| `shape.add-polygon` | `{cx, cy, radius, sides, rotation}` |
| `shape.add-star` | `{cx, cy, radius, inner_radius, points, rotation}` |
| `shape.add-path` | `{path: [{"MoveTo":{x,y}}, {"LineTo":{x,y}}, {"CurveTo":[{x,y},{x,y},{x,y}]}, "ClosePath"], style: "cut"\|"engrave"}` |
| `shape.set-path` | `{id, path}` |
| `shape.remove` / `shapes.remove` | `{id}` / `{ids}` |
| `shapes.duplicate` | `{ids, dx_mm?, dy_mm?}` (default 0: an exact copy on top, cut twice) |
| `shape.move` / `shape.rotate` / `shape.scale` | `{id, dx_mm, dy_mm}` / `{id, degrees}` / `{id, scale_x, scale_y}` |
| `shape.set-bounds` | `{id, x, y, width, height}` |
| `shapes.transform` | `{ids, dx_mm, dy_mm, scale_x, scale_y, degrees}` (all required); `transform_each` tool has optional fields |
| `shapes.affine` | `{ids, matrix: [a, b, c, d, e, f]}` |
| `shapes.align` | `{ids (≥ 2), alignment: left\|horizontal-center\|right\|top\|vertical-center\|bottom\|center, to_board}` |
| `shapes.distribute` | `{ids, axis: horizontal\|vertical}` |
| `shape.boolean` | `{a, b, operation}` |
| `layer.add` | `{name, operation?}`: new top layer with its own operation of that kind |
| `layer.set-visible` / `layer.remove` | `{index, visible}` / `{index}` |
| `kerf.set` | `{width_mm}` |
| `path.reverse` / `path.add-anchor-points` | `{ids}` |
| `shapes.knife` | `{ids, from, to, mode, gap_mm?}` |
| `shapes.bridge` | `{ids, width_mm?, direction?}`: stencil bridges across islands |
| `text.change-case` | `{ids, case: upper\|lower\|title\|sentence}` |
| `image.place` / `image.adjust` / `image.reduce-colours` / `image.trace-colours` | see `crates/engine` naming; prefer the `import_file` and `image_*` tools |
| `edit.undo` / `edit.redo` | `{}` |

## Tools by task

**Document**: `doc_open {path}` (.stencilcraft or .studio/.studio3), `doc_save {path}`,
`doc_summary`, `document_set_meta {title?, notes?}`, `templates_list`,
`document_new_from_template {template, params?: {preset, width_mm, height_mm, fold, hole_mm}}`
(templates: blank, card, emboss, gift-tag, pixscan, print-and-cut, sketch, stamping, stipple,
vinyl-sticker, heat-transfer-tshirt, sticker-sheet, greetings-card, stencil,
sketched-message, foil-stamp-card, foil-stamp-notebook, acrylic-light, metal-engraved-decor,
embossed-card, embossed-sticker, coin-case, faux-leather-tray, leather-earrings,
leather-keychain).

**Pages and canvas**: `page_set {index: 0, preset?: letter|a4|mat-12x12|mat-12x24|joy-mat-4.5x6.5|joy-mat-4.5x12|joy-xtra-mat-8.5x12|custom, width_mm?, height_mm?, orientation?, name?, mat?, media?, color?}`,
`page_add`, `page_remove`, `guide_add {axis, position_mm}`, `grid_set`, `snap_set`.

**Layers**: `layer_rename {index, name}`, `layer_move {from, to}`, `layer_set_locked`,
`layer_set_template {index, template}` (shown, never exported or cut), `layer_set_color`,
`layer_color_sync`, `shapes_move_to_layer {ids, layer: INDEX}` (shapes take the layer's
operation), `shapes_arrange`.

**Operations**: `shapes_set_production {ids, operation?, line_color?, fill_color?, material?, send?, clear?}`
(operation: cut, kiss-cut, die-cut, draw, score, engrave, perforate, print-then-cut, guide;
joins the first operation of that kind, else makes one), `select_by_operation {style: cut|engrave}`,
`select_by_layer {index}`, `select_all`, `shapes_set_hidden`, `shapes_set_locked`,
`shape_contour {id, contours, hidden}`, `shapes_set_stroke_width`.

**Text**: `text_fonts {query?}`, `text_add {text, font: {family, style?, file?}, size (pt), x, y (first baseline), alignment?, letter_spacing?, line_spacing?, kerning?, vertical?, weld?, flow?, letters?, style?: cut|engrave}`,
`text_edit {id, …}`, `text_to_outlines {ids}`, `text_ungroup {id, to: lines|letters}`,
`text_monogram {initials, font, size?, x, y, frame?: none|circle|square|diamond|scallop, padding_mm?}`.
1 pt = 0.3528 mm; cap height is roughly 0.7 × size × 0.3528 mm. "StencilCraft Single Line"
is the built-in pen font (printable ASCII; it lands in an engrave operation).

**Shapes and effects**: `generate_shape {shape: {kind, …}, x, y, width, height, replace?}`
(heart; arrow {head_length, shaft_width}; speech-bubble; ring {inner_ratio}; crescent;
gear {teeth, tooth_depth, hole_ratio}; spiral {turns} (open); banner; scallop-circle
{scallops}; scallop-square; triangle {variant}), `generate_score_line {x0, y0, x1, y1, tip?, passes?}`,
`generate_weed {ids, margin_mm?, spacing_mm?, direction?, clearance_mm?}`,
`generate_registration {ids, margin_mm?, arm_mm?, mark?: corners|crosshair, style?}`,
`generate_puzzle {id, rows?, columns?, tab_size?, seed?}`, `generate_popup`,
`generate_rhinestone {ids, size?: ss6…ss30, stone_mm?, spacing_mm?, layout?, lines?, pattern?}`,
`generate_punch`, `generate_fill {ids, pattern?, spacing_mm?, angle_deg?}` (engrave hatch),
`generate_perforate {ids, cut_mm, gap_mm}`, `generate_wavy`, `generate_warp`,
`generate_object_on_path`, `generate_replicate`, `generate_tool_lines`, `generate_release`.

**Path work**: `shapes_offset {ids, distance_mm, join?, miter_limit?}` (adds an outline,
keeps the original), `shapes_weld {ids}` (first id kept), `shape_pathfinder {ids, operation: union|difference|subtract-all|intersect|xor|divide|trim|merge|crop|outline|minus-back}`
(answers new ids; the sources are gone), `shapes_combine` / `shapes_uncombine`
(non-destructive), `shapes_slice {a, b}`, `shapes_make_compound` / `shapes_release_compound`,
`shapes_to_path`, `path_simplify {ids, tolerance_mm}`, `path_outline_stroke`, `path_close`,
`path_join`, `path_break`, `query_node_count`, `query_dimensions {ids}`, `measure_distance`.

**Copies and layout**: `shapes_replicate_side {ids, side, gap_mm}`,
`shapes_replicate_array {ids, axis, count (incl. the original), gap_mm}`,
`shapes_replicate_fill {ids, gap_mm}` (as many as fit on the board), `shapes_mirror_copy`,
`shapes_rotate_copies {ids, count}`, `shapes_nest {ids, spacing_mm, rotation_step_deg, algorithm}`,
`transform_each {ids, dx_mm?, dy_mm?, scale_x?, scale_y?, degrees?, each?}`,
`shapes_align_to_key`, `shapes_distribute_spacing {ids, axis, gap_mm}`,
`clipboard_copy/paste`, `group_create/ungroup`.

**Stickers, print then cut**: `shapes_create_sticker {ids, border_mm?, cut?: kiss-cut|die-cut}`,
`shapes_flatten`, `production_print_sheet`, `export_print_sheet {path, format: pdf|png, dpi?, bleed?, bleed_mm?}`
("nothing to print" unless something is print-then-cut or flattened).

**Images**: `import_file {path, fit_to_page?, join?, join_tolerance?, dpi?}` (answers
`{shapes, images}`), `image_fit_board`, `image_set_bounds`, `image_remove_background`,
`image_trace {id, options?: {threshold, despeckle, low_pass, high_pass, colour_range, smoothing, corner_threshold, mode}, style?}`,
`image_remove`, `objects_remove`.

**Output**: `kerf_apply {width_mm}`, `export_svg {path, artwork?}`, `export_dxf`, `export_pdf`
(cut red, engrave blue, no images), `export_image {path, dpi?}`,
`export_gcode {path, feed?, power?, engrave_power?, passes?, ramp?, mode?}` (score, draw
and other non-laser operations are skipped with a warning), `tile_run {path (prefix), sheet_w, sheet_h, overlap, marks?, bounds?: page|artwork}`,
`tile_preview`.

**Production and machines**: `machines_list`, `machine_capabilities {model}`,
`machine_dry_run {model, media?, force?, speed?, tool?, holder?, passes?, overcut?, mat?, media_size?, pen?, bbox?, regmarks?, order?, interior_first?, closed_overcut?, mirror?, weld?, layers?: [{layer, skip?, holder?|tool?, passes?, force?, speed?}], path?}`
(transcript of the first 5000 commands; `path` writes the whole byte stream),
`production_machines`, `production_mats {machine?, mat?, copies?, spacing_mm?, nest?, algorithm?, rotation_step_deg?, mirror_on?, mat_free?}`,
`production_job {mats, cut_by?, groups?, inside_first?, overcut_mm?, passes?, weed?, …}`,
`shapes_move_to_mat`, `shapes_attach`.

Answers name what changed: `{"ShapeAdded":{"id":7}}`, `{"ShapesAdded":{"ids":[…]}}`,
`{"ShapesEdited":{"ids":[…]}}`, `{"Document":{"Dimensions":{x, y, width, height}}}`.
