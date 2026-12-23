# Recipes

Each recipe below was run end to end on Godot 4.8 with the skill's scripts. `B` is the
skill's `scripts/` folder.

## Contents

- [Headless test script template](#headless-test-script-template)
- [2D collect game](#2d-collect-game)
- [3D scene with physics](#3d-scene-with-physics)
- [UI scene with signals](#ui-scene-with-signals)
- [Capture frames with scripted input](#capture-frames-with-scripted-input)
- [Web export and local preview](#web-export-and-local-preview)
- [macOS export](#macos-export)
- [Patch packs](#patch-packs)
- [Diagnose a broken project](#diagnose-a-broken-project)

## Headless test script template

The exit code is the verdict, and the watchdog catches script errors that abort the
test before it reaches `quit()`:

```gdscript
extends SceneTree
# tests/test_<feature>.gd — run: bash $B/gd-run.sh . --test res://tests/test_<feature>.gd
# quit(0) pass, 1 fail, 2 watchdog (a script error aborted the test).


func _initialize() -> void:
	create_timer(10.0).timeout.connect(func(): printerr("FAIL watchdog"); quit(2))
	var scene: Node = load("res://main.tscn").instantiate()
	root.add_child(scene)
	await process_frame           # _ready() has run
	# … drive it: Input.action_press("move_right"), button.pressed.emit(), set properties …
	for i in 120:                 # 2 s of game time at the fixed 60 fps
		await physics_frame
	var ok: bool = scene.score == 3   # typed: `:=` on an untyped property is a parse error
	print("%s score=%d" % ["PASS" if ok else "FAIL", scene.score])
	quit(0 if ok else 1)
```

- `root` is the SceneTree's root Window. Adding the scene there runs `_ready()`,
  `_process()` and physics, just as in the game.
- `Input.action_press()` works headless, and `Input.get_vector()` and
  `is_action_pressed()` see it. Release the action afterwards.
- Timers and `await` run on the fixed step, so 120 physics frames take well under a
  second of wall time.
- `gd-run.sh` echoes lines that start with `PASS`, `FAIL` or `TEST`.
- Keep tests in `tests/`. Add a `tests/.gdignore` only if you want them left out of
  exports. That also hides them from `res://`, so `--test` needs an absolute path then.

## 2D collect game

`bash $B/gd-new.sh coin-hunt --wasd --size 640x360` sets up the project, then:

`player.gd`
```gdscript
extends CharacterBody2D

@export var speed := 240.0


func _physics_process(_delta: float) -> void:
	velocity = Input.get_vector("move_left", "move_right", "move_up", "move_down") * speed
	move_and_slide()


func _draw() -> void:
	draw_circle(Vector2.ZERO, 16, Color("#4fc3f7"))
```

`coin.gd`
```gdscript
extends Area2D

signal collected


func _on_body_entered(body: Node2D) -> void:
	if body is CharacterBody2D:
		collected.emit()
		queue_free()


func _draw() -> void:
	draw_circle(Vector2.ZERO, 10, Color.GOLD)
```

`main.gd`
```gdscript
extends Node2D

var score := 0


func _ready() -> void:
	for coin in $Coins.get_children():
		coin.collected.connect(_on_coin_collected)
	_update_label()


func _on_coin_collected() -> void:
	score += 1
	_update_label()


func _update_label() -> void:
	$HUD/Score.text = "Score: %d" % score
```

`main.tscn`: repeat the Coin block for Coin2 and Coin3 at x = 300 and 400.
```ini
[gd_scene format=3]

[ext_resource type="Script" path="res://main.gd" id="1_main"]
[ext_resource type="Script" path="res://player.gd" id="2_player"]
[ext_resource type="Script" path="res://coin.gd" id="3_coin"]

[sub_resource type="CircleShape2D" id="CircleShape2D_player"]
radius = 16.0

[sub_resource type="CircleShape2D" id="CircleShape2D_coin"]
radius = 10.0

[node name="Main" type="Node2D"]
script = ExtResource("1_main")

[node name="Player" type="CharacterBody2D" parent="."]
position = Vector2(100, 180)
motion_mode = 1
script = ExtResource("2_player")

[node name="Shape" type="CollisionShape2D" parent="Player"]
shape = SubResource("CircleShape2D_player")

[node name="Coins" type="Node2D" parent="."]

[node name="Coin1" type="Area2D" parent="Coins"]
position = Vector2(200, 180)
script = ExtResource("3_coin")

[node name="Shape" type="CollisionShape2D" parent="Coins/Coin1"]
shape = SubResource("CircleShape2D_coin")

[node name="HUD" type="CanvasLayer" parent="."]

[node name="Score" type="Label" parent="HUD"]
offset_left = 16.0
offset_top = 12.0
theme_override_font_sizes/font_size = 24
text = "Score: 0"

[connection signal="body_entered" from="Coins/Coin1" to="Coins/Coin1" method="_on_body_entered"]
```

- `motion_mode = 1` is floating, for a top-down game. Use the default (grounded) for a
  platformer with gravity.
- Collision layers default to layer 1 and mask 1, so bodies and areas see each other.
  Set `collision_layer` / `collision_mask` when you add enemies or walls.
- Drawing with `_draw()` needs no art assets. For sprites, add a `Sprite2D` with
  `texture = ExtResource("…")` and run `--import` after adding the PNG.

Verify: `gd-verify.py .`, then a test that holds `move_right` until
`score == $Coins.get_child_count()`, then `gd-capture.sh . shot.png --frame 30`.

## 3D scene with physics

`gd-new.sh DIR --3d --wasd` gives a starting scene. This one adds a floor, a player with
gravity and a goal area. In 3D, `-Z` is forward, so `move_up` maps to negative `z`. Write
transforms as `position` and `rotation_degrees`; Godot folds them into a `Transform3D`
when it saves.

`main.tscn`:

```ini
[gd_scene format=3]

[ext_resource type="Script" path="res://main.gd" id="1_main"]
[ext_resource type="Script" path="res://player.gd" id="2_player"]

[sub_resource type="ProceduralSkyMaterial" id="Sky_mat"]

[sub_resource type="Sky" id="Sky_1"]
sky_material = SubResource("Sky_mat")

[sub_resource type="Environment" id="Env_1"]
background_mode = 2
sky = SubResource("Sky_1")
ambient_light_source = 3
ambient_light_sky_contribution = 0.0
ambient_light_color = Color(1, 1, 1, 1)
ambient_light_energy = 0.3

[sub_resource type="BoxMesh" id="FloorMesh"]
size = Vector3(20, 1, 20)

[sub_resource type="BoxShape3D" id="FloorShape"]
size = Vector3(20, 1, 20)

[sub_resource type="StandardMaterial3D" id="FloorMat"]
albedo_color = Color(0.35, 0.55, 0.35, 1)

[sub_resource type="CapsuleMesh" id="PlayerMesh"]

[sub_resource type="CapsuleShape3D" id="PlayerShape"]

[sub_resource type="StandardMaterial3D" id="PlayerMat"]
albedo_color = Color(0.9, 0.4, 0.2, 1)

[sub_resource type="BoxShape3D" id="GoalShape"]
size = Vector3(2, 2, 2)

[sub_resource type="BoxMesh" id="GoalMesh"]
size = Vector3(2, 2, 2)

[node name="Main" type="Node3D"]
script = ExtResource("1_main")

[node name="Env" type="WorldEnvironment" parent="."]
environment = SubResource("Env_1")

[node name="Sun" type="DirectionalLight3D" parent="."]
rotation_degrees = Vector3(-50, -30, 0)
light_energy = 0.8
shadow_enabled = true

[node name="Camera" type="Camera3D" parent="."]
position = Vector3(0, 5, 8)
rotation_degrees = Vector3(-32, 0, 0)
current = true

[node name="Floor" type="StaticBody3D" parent="."]
position = Vector3(0, -0.5, 0)

[node name="Mesh" type="MeshInstance3D" parent="Floor"]
mesh = SubResource("FloorMesh")
surface_material_override/0 = SubResource("FloorMat")

[node name="Shape" type="CollisionShape3D" parent="Floor"]
shape = SubResource("FloorShape")

[node name="Player" type="CharacterBody3D" parent="."]
position = Vector3(0, 3, 0)
script = ExtResource("2_player")

[node name="Mesh" type="MeshInstance3D" parent="Player"]
mesh = SubResource("PlayerMesh")
surface_material_override/0 = SubResource("PlayerMat")

[node name="Shape" type="CollisionShape3D" parent="Player"]
shape = SubResource("PlayerShape")

[node name="Goal" type="Area3D" parent="."]
position = Vector3(5, 1, 0)

[node name="Mesh" type="MeshInstance3D" parent="Goal"]
mesh = SubResource("GoalMesh")

[node name="Shape" type="CollisionShape3D" parent="Goal"]
shape = SubResource("GoalShape")

[node name="HUD" type="CanvasLayer" parent="."]

[node name="Status" type="Label" parent="HUD"]
offset_left = 16.0
offset_top = 12.0
offset_right = 300.0
offset_bottom = 44.0
theme_override_font_sizes/font_size = 24
text = "Reach the box"

[connection signal="body_entered" from="Goal" to="." method="_on_goal_body_entered"]
```

`main.gd`:

```gdscript
extends Node3D

var reached := false


func _ready() -> void:
	if "--demo" in OS.get_cmdline_user_args():
		Input.action_press("move_right")


func _on_goal_body_entered(body: Node3D) -> void:
	if body.name == "Player":
		reached = true
		$HUD/Status.text = "You win"
```

`player.gd`:

```gdscript
extends CharacterBody3D

@export var speed := 4.0


func _physics_process(delta: float) -> void:
	if not is_on_floor():
		velocity += get_gravity() * delta
	var input := Input.get_vector("move_left", "move_right", "move_up", "move_down")
	velocity.x = input.x * speed
	velocity.z = input.y * speed
	move_and_slide()
```

`tests/test_goal.gd` waits for the player to land before moving it, so a missing floor
collider fails the test instead of passing by luck. It presses a real key, so it covers
the input map as well:

```gdscript
extends SceneTree

func _initialize() -> void:
	create_timer(10.0).timeout.connect(func(): printerr("FAIL watchdog"); quit(2))
	var main: Node = load("res://main.tscn").instantiate()
	root.add_child(main)
	var player: CharacterBody3D = main.get_node("Player")
	for i in 120:
		await physics_frame
	var landed: bool = player.is_on_floor() and absf(player.position.y - 1.0) < 0.05
	_key(KEY_D, true)
	for i in 120:
		await physics_frame
		if main.reached:
			break
	_key(KEY_D, false)
	var ok: bool = landed and main.get_node("HUD/Status").text == "You win"
	print("%s landed=%s reached=%s y=%.3f" % ["PASS" if ok else "FAIL", landed, main.reached, player.position.y])
	quit(0 if ok else 1)


# A real key event, so the test also covers the input map.
func _key(code: Key, pressed: bool) -> void:
	var event := InputEventKey.new()
	event.physical_keycode = code
	event.pressed = pressed
	Input.parse_input_event(event)
```

Capture it with `gd-capture.sh . shots/3d.png --frame 40 -- --demo`. A frame that shows
only sky usually means that the camera points away; one that is a single flat colour has no
current `Camera3D`.

## UI scene with signals

`ui/counter.tscn`: a full-rect Control containing a centred VBox with a label and two
buttons.
```ini
[gd_scene format=3]

[ext_resource type="Script" path="res://ui/counter.gd" id="1_counter"]

[node name="Counter" type="Control"]
layout_mode = 3
anchors_preset = 15
anchor_right = 1.0
anchor_bottom = 1.0
script = ExtResource("1_counter")

[node name="Center" type="CenterContainer" parent="."]
layout_mode = 1
anchors_preset = 15
anchor_right = 1.0
anchor_bottom = 1.0

[node name="VBox" type="VBoxContainer" parent="Center"]
layout_mode = 2
theme_override_constants/separation = 12

[node name="CountLabel" type="Label" parent="Center/VBox"]
unique_name_in_owner = true
layout_mode = 2
theme_override_font_sizes/font_size = 32
text = "Count: 0"
horizontal_alignment = 1

[node name="Increment" type="Button" parent="Center/VBox"]
layout_mode = 2
text = "Add one"

[node name="Reset" type="Button" parent="Center/VBox"]
layout_mode = 2
text = "Reset"

[connection signal="pressed" from="Center/VBox/Increment" to="." method="_on_increment_pressed"]
[connection signal="pressed" from="Center/VBox/Reset" to="." method="_on_reset_pressed"]
```

`ui/counter.gd`
```gdscript
extends Control

signal count_changed(value: int)

var count := 0


func _on_increment_pressed() -> void:
	count += 1
	%CountLabel.text = "Count: %d" % count
	count_changed.emit(count)


func _on_reset_pressed() -> void:
	count = 0
	%CountLabel.text = "Count: 0"
	count_changed.emit(count)
```

In the test, `button.pressed.emit()` fires the connected handler, just as a click
would. Also connect to the custom signal and assert on what it carried:

```gdscript
	var seen: Array[int] = []
	ui.count_changed.connect(func(v: int): seen.append(v))
	ui.get_node("Center/VBox/Increment").pressed.emit()
	ui.get_node("Center/VBox/Increment").pressed.emit()
	var ok: bool = ui.get_node("%CountLabel").text == "Count: 2" and seen == [1, 2]
```

To make a UI scene the entry point, set `run/main_scene` to it, or instance it under a
`CanvasLayer` in the game scene.

## Capture frames with scripted input

`gd-capture.sh` renders the game as it runs, so with no player input nothing moves.
For a frame that shows gameplay, let the game read a user argument and drive itself:

```gdscript
# main.gd
func _ready() -> void:
	if "--demo" in OS.get_cmdline_user_args():
		Input.action_press("move_right")
```

```bash
bash $B/gd-capture.sh . shots/collect.png --frame 90 --every 30 -- --demo
python3 $B/gd-verify.py --png shots/collect.png --png-size 640x360
```

Then open the PNG with the Read tool. Overlapping nodes, off-screen UI and wrong
colours only show up visually.

## Web export and local preview

```bash
bash $B/godot.sh --check                                   # templates installed?
bash $B/gd-preset.sh . web                                 # only if no Web preset exists yet
bash $B/gd-export.sh . Web build/web/index.html            # preset "Web" in export_presets.cfg
python3 -m http.server 8000 --directory build/web          # then open http://localhost:8000
```

A single-threaded export (`variant/thread_support=false`) runs from any static
server. `file://` does not work, because browsers block loading the `.wasm` from it.

## macOS export

```bash
bash $B/gd-preset.sh . macos                               # preset + import_etc2_astc=true
bash $B/gd-export.sh . macOS build/mac/CoinHunt.zip        # or .app / .dmg
unzip -q build/mac/CoinHunt.zip -d build/mac && build/mac/*.app/Contents/MacOS/* --headless --quit-after 30
```

The `.app` inside is named after `config/name`, not after the zip. The exported binary
accepts the same runtime flags, so a headless smoke run of the build itself is cheap.

## Patch packs

Ship only the files that changed since a release. Keep the `.pck` of every release: the
patch is computed against it.

```bash
bash $B/gd-export.sh . Web build/base.pck --pack             # at release time
bash $B/gd-export.sh . Web build/patch1.pck --patch build/base.pck
bash $B/gd-export.sh . Web build/patch2.pck --patch build/base.pck,build/patch1.pck
```

`gd-export.sh` lists the files in the patch. Check that list: an unchanged `.tscn` in it
means that its nodes have no `unique_id` (see [gotchas](gotchas.md#project-and-import)).
If the base has already shipped without ids, copy the ids it was exported with. Run this
with `--main-pack build/base.pck --script <absolute path>`, put each printed `unique_id`
on the same node in your `.tscn`, and export the patch again:

```gdscript
extends SceneTree

func _initialize() -> void:
	ResourceSaver.save(load("res://main.tscn"), "user://released.tscn")
	for line in FileAccess.get_file_as_string("user://released.tscn").split("\n"):
		if line.begins_with("[node"):
			print(line)
	quit()
```

Prove the patch against the released pack with a script that loads it first:

```gdscript
# tests/prove_patch.gd (pass its absolute path: tests/ is not in the pack)
extends SceneTree

func _initialize() -> void:
	for pack in OS.get_cmdline_user_args():
		print("loaded %s: %s" % [pack, ProjectSettings.load_resource_pack(pack)])
	change_scene_to_file("res://main.tscn")
```

```bash
bash $B/godot.sh --headless --main-pack "$PWD/build/base.pck" \
  --script "$PWD/tests/prove_patch.gd" --quit-after 30 -- "$PWD/build/patch1.pck"
```

A shipped game picks up a patch only if that release already contains a loader. Scripts
and scenes that are already loaded keep their old version, so make the loader a small boot
scene that is the main scene and references nothing else:

```gdscript
# boot.gd, on the root node of boot.tscn (run/main_scene)
extends Node

const PATCH := "user://patch1.pck"

func _ready() -> void:
	if FileAccess.file_exists(PATCH) and not ProjectSettings.load_resource_pack(PATCH):
		push_error("could not load " + PATCH)
	get_tree().change_scene_to_file.call_deferred("res://main.tscn")
```

Getting the file into `user://` (for example with `HTTPRequest`) is up to the game. A
patch can replace any code, so download it only from your own server over HTTPS.

## Diagnose a broken project

1. `python3 $B/gd-verify.py .` finds broken resource ids, missing files, bad parent
   paths, and connections to methods that don't exist. None of these needs Godot.
2. `bash $B/gd-run.sh . --check` imports and parse-checks every script, and reports
   `file:line` for each parse error.
3. `bash $B/gd-run.sh . --frames 120` runs the game and shows runtime errors
   (`Node not found`, calls on null) with a GDScript backtrace.
4. Fix, then rerun steps 1–3 until all three are clean. Report what was wrong at
   `file:line`, not only that it now passes.
