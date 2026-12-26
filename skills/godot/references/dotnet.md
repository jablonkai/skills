# C# / .NET projects

Verified on Godot **4.8.stable.mono** with .NET SDK 11.0.101 on macOS. Exporting a
finished app was not verified, because the .NET export templates were not installed.

## Contents

- Setup
- Class rules
- C# next to GDScript
- Tests
- Errors
- Export
- What fails silently

## Setup

You need the .NET build (`brew install --cask godot-mono` → `Godot_mono.app`) and the
.NET SDK (`brew install dotnet`). With both Godot builds installed, the scripts choose
the .NET one for any project that has a `.csproj`, `.cs` files or a `[dotnet]` section.

```bash
bash "$B/gd-new.sh" DIR --cs --wasd      # new project: Main.cs, .csproj, .sln
bash "$B/gd-build.sh" DIR --init         # add C# to an existing project
bash "$B/gd-run.sh" DIR                  # build, import, lint, run
```

`--init` writes what the editor would create with its first C# script:

- `<assembly>.csproj`, with the `Godot.NET.Sdk` version and target framework read from
  the installed Godot (4.8: `Godot.NET.Sdk/4.8.0`, `net10.0`). Raise the SDK version
  together with Godot.
- `<assembly>.sln`, which exports require. It must be a `.sln`: recent SDKs create
  `.slnx` by default, and Godot doesn't look for that.
- `[dotnet] project/assembly_name` in `project.godot`. It must equal the `.csproj`
  file name. Without the setting Godot uses `config/name`, so renaming the game breaks
  every script.

Commit the `.csproj`, `.sln` and `.cs.uid` files. Build output goes to `.godot/mono/`.
NuGet packages go into the `.csproj` as usual (`dotnet add "DIR/X.csproj" package …`).
The first build downloads the Godot packages from nuget.org. Offline, use the copies in
the app as a source:
`Godot_mono.app/Contents/Resources/GodotSharp/Tools/nupkgs`.

## Class rules

```csharp
using Godot;

public partial class Player : CharacterBody2D
{
    [Signal] public delegate void HitEventHandler(int damage);
    [Export] public float Speed { get; set; } = 200f;

    private Label _score = null!;

    public override void _Ready()
    {
        _score = GetNode<Label>("%Score");
        GetNode<Button>("Restart").Pressed += OnRestartPressed;
    }

    public override void _PhysicsProcess(double delta)
    {
        Velocity = Input.GetVector("move_left", "move_right", "move_up", "move_down") * Speed;
        MoveAndSlide();
    }

    public async void Flash()
    {
        await ToSignal(GetTree().CreateTimer(0.2), SceneTreeTimer.SignalName.Timeout);
        EmitSignal(SignalName.Hit, 3);
    }

    private void OnRestartPressed() => GetTree().ReloadCurrentScene();
}
```

- **The class is `partial` and named exactly like its file** (case-sensitive), one node
  class per file. The scene refers to the file: `path="res://Player.cs"`.
- A signal delegate ends in `EventHandler`; the signal's name is the part before it
  (`Hit`).
- The API is PascalCase, but **strings keep Godot's own names**: input actions, node
  paths, and engine signals in a `[connection]` (`signal="body_entered"`). Your own C#
  methods and signals keep their C# spelling there: `method="OnBodyEntered"`,
  `signal="Hit"`.
- Exported properties are set in the scene by their C# name: `Speed = 250.0`.
- `delta` is a `double`, and vectors take `float`: `Speed * (float)delta`.
- `Position` and other struct properties return a copy. `Position.X = 5` doesn't
  compile; write `Position = Position with { X = 5 }`.
- C# events connected with `+=` to a node that outlives the subscriber need a `-=` in
  `_ExitTree()`.

## C# next to GDScript

Both languages work in one project. From GDScript, C# members keep their exact names:
`player.Speed`, `player.Flash()`, `player.connect("Hit", …)`. `player.get("speed")`
returns `null` without an error. Inherited engine members stay snake_case
(`player.queue_free()`).

## Tests

The GDScript test template in SKILL.md works on C# scenes with the names above, and it
needs no extra package. That makes it the default choice. A test can also be C#:

```csharp
// tests/TestCollect.cs — gd-run.sh DIR --test res://tests/TestCollect.cs
using Godot;

public partial class TestCollect : SceneTree
{
    public override async void _Initialize()
    {
        CreateTimer(10.0).Timeout += () => { GD.PrintErr("FAIL watchdog"); Quit(2); };
        var main = GD.Load<PackedScene>("res://main.tscn").Instantiate<Main>();
        Root.AddChild(main);
        await ToSignal(this, SceneTree.SignalName.ProcessFrame);
        var ok = main.Score == 0;
        GD.Print(ok ? "PASS" : "FAIL");
        Quit(ok ? 0 : 1);
    }
}
```

C# tests compile into the game assembly. The generated `.csproj` leaves `tests/` out of
`ExportRelease`; do the same by hand in a project that has its own `.csproj`.
If the project already uses gdUnit4Net or another framework, follow that.

## Errors

- **Compiler errors** come from `gd-build.sh` as
  `ERROR: C# Main.cs(5,13): error CS0103: …`. When the build fails, `gd-run.sh` stops
  before running anything.
- `GD0001 Missing partial modifier` usually brings `CS0117 … 'SignalName' does not
  contain …` along. Fix `partial` first.
- **Exceptions** are logged as `ERROR: System.NullReferenceException: …` with
  `in …/Main.cs:line N`. They end the method, not the process, and the exit code stays 0.
- `Cannot instantiate C# script because the associated class could not be found` has
  three causes: the project was never built, the class and file names differ, or the
  assembly name and the `.csproj` name differ.
- `No loader found for resource: res://X.cs` means the standard build opened a C#
  project.

## Export

- **Web:** not possible with C# in Godot 4. `gd-export.sh` refuses it.
- **Desktop** needs the .NET export templates, a separate download (folder
  `4.8.stable.mono`). The standard ones don't work.
- On Windows and Linux, Godot puts the assemblies in a `data_…` folder next to the
  executable. Ship it with the game. (From the Godot documentation, not tested here.)
- **`--pack` and `--patch` contain no C# code**, only scenes and assets. A change in a
  `.cs` file needs a full export.
- `gd-export.sh` compiles the export configuration first and treats any error in the
  export log as a failure.

## What fails silently

| Situation | What raw Godot does |
|---|---|
| Code doesn't compile | runs the previous DLL, exit 0 |
| `--import` with broken C# | nothing, exit 0; it doesn't build |
| Export without a `.sln`, or with code that doesn't compile | logs an error, writes a pack, exit 0 |
| `[connection]` to a missing C# method | nothing; `gd-verify.py` catches it |
