---
name: musio-studio
description: 'Drive Musio Studio, the Musio (Cinesamples) music-writing app and DAW, through its built-in local agent server: write new songs from a JSON spec (Musio instruments, notes, articulations, CC1 dynamics, tempo, sections, chords), inspect and edit the open song or a copy, find installed sounds without triggering multi-GB downloads, balance, add effects, master to a loudness target, score to picture with hit points, import MIDI, MusicXML and audio, and export WAV, MP3, stems, MIDI, MusicXML, score and part PDFs or video. Use whenever the user mentions Musio, Musio Studio or a .musiostudio file, or wants an orchestral cue with Musio or Cinesamples sounds, e.g. "write a 16-bar string cue in Musio Studio", "my Musio song is too loud, fix the mix", "turn this MIDI into a Musio song", "make the music hit the cut at 01:00:12:05", "export stems and parts from my Musio song". Not for other DAWs (reaper, fl-studio, soundcraft, audacity), engraving without Musio (musescore), or code-made sound (sonic-pi, supercollider).'
summary: "drive Musio Studio through its local agent server — songs from a JSON spec with Musio instruments, articulations and dynamics, edits on copies, range and articulation checks, download guard, mix levels, mastering to a loudness target, hit points to picture, MIDI import, WAV/MP3/stems/MIDI/MusicXML/PDF/video export"
category: audio
compatibility: "Built for Musio Studio 2.2.2 with Musio Connect 2.2.2 on macOS. Python 3.9+ standard library."
risk: medium
tags:
    - musio
    - cinesamples
    - daw
    - orchestral
    - composition
    - scoring
    - stems
license: GPL-3.0-only
metadata:
  version: "1.0.0"
  author: "Tamás Jablonkai"
---

# Musio Studio

Musio Studio has an agent server (MCP over HTTP on 127.0.0.1:47820, 78 tools). It works on the
**song open in the app, in front of the user**. `scripts/musio.py` talks to it directly, so no MCP
client has to be set up. Verified against **Musio Studio 2.2.2** on macOS.

Use the script rather than your own HTTP calls: the server answers `ok` to misspelled parameters,
notes the instrument can't play, unknown articulations and faders past their end, and it downloads
missing sounds without asking. The script stops all of these before sending.

- [references/spec.md](references/spec.md): the JSON for `build`, with writing advice for Musio's
  instruments. **Read before writing a spec.**
- [references/recipes.md](references/recipes.md): editing, mixing, mastering, picture, import, the
  Python class, and the traps. **Read before any work that isn't a plain `build`.**

```bash
M=scripts/musio.py                       # relative to this skill's directory
python3 $M status --launch               # starts the app in the background if needed
python3 $M song --notes                  # the open song with track and clip ids
python3 $M sounds "horn" --category Brass   # installed sounds ("" --category: all in it); --all: the rest too
python3 $M instrument TRACK_ID           # ranges, articulations, what CC1 and velocity do
python3 $M probe TRACK_ID                # which notes really sound, for percussion patches
python3 $M build cue.json                # new song, then reads it back and checks it
python3 $M call set_track track_id=ab12 volume_db=-3     # any of the 78 tools, arguments checked
python3 $M tools                         # all tools; 'tools NAME' shows one in full
python3 $M check                         # wrong notes, articulations, missing sounds
python3 $M levels --bar 1 --bars 16      # loudness of each track and the mix
python3 $M export wav,stems,score_pdf --to ~/Desktop/cue
```

If there is no token or no answer, ask the user to turn on **Settings > Agents > Claude Code and
other MCP apps**. The script reads the token from the app's own folder and sends it only to this
computer: never print it, copy it or write it into a file.

## The user's songs

- Start with `status`. Opening or creating a song makes the app save the open one over its file, so
  the script refuses while that has unsaved changes. Ask the user, then add `--save-open`.
- To change an existing song, work on a copy unless the user wants it changed in place:
  `call open_song song="Name"`, then `call save_song as_name="Name v2"`. The copy is then open and
  the original stays as it was. For a song file given by its path, copy the file to a
  temporary folder, open the copy, then `save_song as_name=`. The app shows the name stored inside the file.
- The user can switch songs at any time. Add `--song "Name"` to every `call` that changes something:
  it stops if another song is open. Then ask the user rather than switching back.
- Ids are new in every song and after undo they can change: take them from `song`, not from memory.
- Each call is one undo step for the user. `call undo steps=3` takes back your own last three.
- When you finish, save, and reopen the song that was open at the start if you switched.

## Sounds and downloads

Only use installed sounds. `add_track`, `build`, templates and opened songs would otherwise fetch
several GB each. If nothing installed fits, tell the user what is missing and how big it is, and
use `--download` only after a yes. Without the flag, templates are refused, because they fetch whatever they need.

"Installed" in the catalog isn't always true: a sound whose installation is still queued in Musio
Connect is listed as installed, but its track says `downloading`. The script waits after adding a
sound and returns such tracks as `not_ready`; take another sound. It also refuses to measure or
export with one in the song, because the app then freezes waiting for it. Leave the download queue
alone: it may be the user's own.

## Write a song

1. `sounds` for each part you need. Prefer "Keyswitch" patches: they hold all articulations.
   Percussion patches have silent notes inside their stated range: see the table in spec.md.
2. Write the spec, then `build` it. The notes are checked against each instrument's real range and
   articulations once it has loaded (10 to 30 s, minutes while Musio Connect is busy downloading). On an error no note is written: leave that
   song open, fix the spec and run the same `build` again. It fills the song it began.
3. Read the printed song and the `check` result against the request.
4. `levels`: you can't hear it, so balance by numbers. The melody should be 3 to 8 dB above each
   accompanying track. Correct with `set_track volume_db` and measure again.
5. Master last, since every mix change afterwards needs a new measurement: `"master"` in the spec
   does it, later it is `add_effect type=mastering master=true`, `set_effect` with the target and
   `measure_master`. A gain above about 8 dB means the limiter squeezes the climax: turn the tracks
   up first. Then `export`, and look at the PDF if there is one.

## Report

Say the song's name, the tracks and sounds used, the measured loudness, where the files are, and
what was left out (missing sounds, notes outside the recorded range). Say that the balance was
measured, not heard. Offer to play it (`call play from_bar=1`) instead of starting it unasked.
