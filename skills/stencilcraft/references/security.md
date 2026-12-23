# Security posture

## Hardware

- `stencilcraft-cli cut` without `--device` only encodes: it prints the transcript and, with
  `--out FILE`, writes the byte stream to a file. `--device usb|serial|tcp|file|stdout` sends
  for real. The scripts refuse any `--device`; this skill never sends. The person runs the
  final command themselves, at the machine, after loading material and a test cut.
- The MCP server (`stencilcraft-cli mcp`) has no send method. The desktop app's control
  socket does (`hardware.cut` with `send: true`): never call it.
- Matless "pop-out" cutting is not implemented; do not send matless through-cuts on cardstock.

## Files

- Headless commands read the files named in parameters and write only the output paths.
  Write edits to a new file and compare (`sc_verify.py diff`) before replacing an original.
- Imports read only geometry; linked files in SVGs are never fetched.
- Saving an opened `.studio`/`.studio3` writes `.stencilcraft`; the original is untouched.

## Live app (not used by this skill)

`stencilcraft-cli mcp --control PORT` forwards tool calls to the open StencilCraft window,
whose control socket listens on 127.0.0.1 **without authentication**. Only drive the
person's window when they ask for it, and do not leave a control port open.
