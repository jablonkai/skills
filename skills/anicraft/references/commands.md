# Commands pinned for 0.4.0

437 commands: `modify` 39, `file` 35, `layer` 33, `timeline` 30, `draw` 17, `motion` 16, `view`
16, `element` 15, `bone` 14, `ease` 14, `raw` 13, `align` 13, `filter` 13, `library` 12,
`swatch` 11, `data` 11, `edit` 10, `text` 10, `scene` 9, `frames` 9, `paint` 9, `sound` 9,
`macro` 8, `warp` 6, `path` 6, `brush` 6, `tween` 5, `stroke` 5, `plugin` 5, `script` 5,
`camera` 4, `symbol` 4, `arrange` 4, `prefs` 3, `desktop` 3, `find` 3, `actions` 3, `doc` 2,
`publish` 2, `array` 2, `explorer` 1, `control` 1, `instance` 1.
Look anything else up: `ac_commands.py WORD…`, `--prefix GROUP.`, `--id ID`.
`frame` below is 0-based for the engine (1-based in `ac_build.py` specs).

| Task | Command | Key params |
|---|---|---|
| Stage | `doc.set_stage` | `width height fps background` |
| Read state | `doc.info` | = `info` |
| Shapes | `draw.rect` `ellipse` `star` `line` `path` `freehand` `brush` | `x y w h fill stroke stroke_width radius` (path: `d`, SVG) |
| Editable primitives (new in 0.4.0) | `draw.rect_primitive` `oval_primitive`, `modify.primitive` | `radius\|radii` / `start end inner`; `modify.primitive` changes them later |
| Text | `text.create` / `text.edit` (selection) | `text x y font size bold italic color align width` |
| Symbol | `modify.convert_to_symbol` | `name kind: graphic\|movie_clip\|button` |
| Place from library | `library.place` | `symbol\|bitmap\|sound x y` |
| Library | `library.items`, `library.rename`, `library.delete_unused` | |
| Import | `file.import` (stage, new layer) / `file.import_to_library` | `path x y` / `path name` |
| Select | `element.select`, `edit.select_all`, `edit.deselect`, `layer.select` | `ids` / `layer select` |
| Transform | `element.set_transform`, `element.translate` | `x y sx sy rotation` / `dx dy` |
| Look | `element.set_fill` `set_stroke` `set_alpha` `set_filters` `set_blend` | |
| Swap | `element.swap_bitmap`, `element.swap_symbol` | `bitmap` / `symbol` |
| Copies in a layout (new in 0.4.0) | `array.create` (selection) | `mode: linear\|radial\|grid count` + `dx dy` / `radius sweep_angle` / `rows columns spacing_x spacing_y` |
| Layer look (new in 0.4.0) | `layer.set_effects`, `timeline.set_frame_effects`, `layer.effects` | `alpha\|brightness\|tint… blend filters`, for the layer or one keyframe |
| Layers | `layer.new` `rename` `delete` `set_type` `new_folder` `add_motion_guide` `set_depth` | `name layer type` |
| Frames | `timeline.insert_frame` `remove_frame` | `layer(s) frame count` |
| Keys | `timeline.insert_keyframe` `insert_blank_keyframe` `clear_keyframe` `move_keyframes` | `layer(s) frame` |
| Playhead | `timeline.goto` | `frame` |
| Classic / shape tween | `timeline.create_tween` / `create_shape_tween`, `set_easing`, `remove_tween` | `layer frame easing` |
| Motion tween | `timeline.create_motion_tween` | `layer frame kind` |
| Reverse, bake (new in 0.4.0) | `timeline.reverse_frames`, `timeline.convert_to_frame_by_frame` | `layer frame count` / `every` (2 = on twos) |
| Motion keys | `motion.set_key` `remove_key` `set_ease` `info` | `property value frame layer` |
| Motion path | `motion.set_path` `clear_path` `orient` `add_point` `pin_point` `move_path` | `d` (SVG, stage px) |
| Shape hints | `tween.add_hint` `move_hint` `remove_hint` `clear_hints` `hints` | `hint x y side layer frame` |
| Labels | `timeline.set_label` | `label layer frame` |
| Camera | `camera.add` `set` `info` `remove` | `x y dx dy zoom zoom_by rotation tint tint_amount frame` |
| Bones | `bone.add` `set_limits` `pin` `pose` `solve` `info` `remove` | `from to head tail name` / `bone min max` / `bone angle frame` |
| Sound | `sound.place` `set` `remove`, `sound.split` (new in 0.4.0, cuts a stream sound at `frame`); `layer.set_volume` | `sound layer frame sync extend in_sec out_sec` |
| Actions | `actions.set` `clear` `list` | `actions:[{op,…}] layer frame` or `element event` |
| Scripts | `script.check` `set` `list` `clear` `set_class` | `text language layer frame` |
| Instance name | `instance.set_name` | for script targets |
| Play | `control.test_movie` | `frames events` |
| Scenes | `scene.new` `select` `rename` `duplicate` `delete` | |
| Save | `file.save_as` | `path confirm` |
| Export | `file.export_*` | see [export.md](export.md) |

**Changed in 0.4.0:** the registry grew from 406 to 437 ids, diffed against the 0.3.0 CLI's own
registry; none removed. Exercised: every id marked new above, `kind` on `create_motion_tween`,
`in_sec`/`out_sec`, WebP and BMP import, a Lottie `.json` in `file.open`, and the video encoder
settings ([export.md](export.md)). New but not exercised: `modify.distort`, `smooth`, `straighten`,
`optimize`, `create_object`, `break_apart_to_layers`, `layers_to_symbol`, `distribute_to_keyframes`,
`array.create_timeline`, `timeline.stagger_frames`, `library.new_symbol`, `library.symbol_frames`,
`paint.lasso_fill`, `raw.select_area`, `raw.select_wand`. `create_tween`, `create_shape_tween` and
`remove_tween` now also take `layers` and `count`.
