# Exports

All are commands (run them as spec steps or with `exec`). `from`/`to` are frames —
1-based in an `ac_build.py` spec, 0-based with `exec`/`run` — and span every scene in
order. `confirm: true` overwrites an existing file. Folders must exist (`ac_build.py`
creates them).

| Command | Output | Check |
|---|---|---|
| `file.export_video {path .mp4/.m4v/.mov/.webm, from, to, scale, audio, crf, max_bitrate, keyframe_interval, h264_profile, pixel_format, ffmpeg}` | H.264+AAC with the built-in encoder / WebM via ffmpeg (`ANICRAFT_FFMPEG` or PATH) | `ac_verify.py media F --frames N --size WxH --fps F` |
| `file.export_gif {path, from, to, scale, loop}` | animated GIF | `ac_verify.py media F --frames N` (above 50 fps: N = the result's `frames`) |
| `file.export_png_sequence {dir, from, to, scale}` | `frame_00001.png`… (1-based names) | `ac_verify.py seq DIR --frames N --size WxH` |
| `file.export_apng {path}` / `file.export_webp {path}` (`from, to, scale, loop, background`) | full-colour animation with transparency | APNG: `ac_verify.py media F --frames N`; WebP: the result's `frames` |
| `file.export_svg_sequence {dir, from, to}` | `frame_00001.svg`… | count the files |
| `file.export_sprite_sheet {path .png, from, to, scale, columns, padding, background}` | PNG + `<name>.json` (TexturePacker-style `frames` hash + `meta`) | `ac_verify.py sheet F.json --frames N` |
| `file.export_lottie {path, from, to, background}` | Lottie JSON (`fr`, `ip`, `op`, `w`, `h`, `layers`) | `ac_verify.py lottie F --frames N --fps F` |
| `file.export_html {path, title, sound, fit}` | one self-contained page with a player; runs actions and the AS3 subset | `ac_verify.py html F` |
| `file.export_svg {path, frame}` | one frame as SVG (text becomes paths) | open/render it |
| `file.export_png {path, frame, scale}` | one frame | view it |
| `file.export_audio {path .wav, from, to, rate, bits}` | the mixed soundtrack | ffprobe |

Notes (checked on 0.4.0 unless marked):
- **MP4 needs no ffmpeg since 0.4.0** and the result's `encoder` says which one ran. ffmpeg still
  makes WebM, and MP4 with `crf: 0`, `crf` together with `max_bitrate`, 4:2:2 / 4:4:4, or a size
  or speed the built-in encoder can't take. 0.3.0 ignored `crf` and the other settings without a word.
  MP4 is tagged BT.709, limited range, so colours can shift slightly from older exports (vendor notes).
- **GIF above 50 fps**: since 0.4.0 it drops frames to keep the speed (60 fps, 60 frames → 50 frames,
  1.00 s; 0.3.0 wrote 60 frames that ran 1.20 s). The result has `movie_frames` next to `frames`.
- **Sprite-sheet limit**: 16 777 216 px total. 60 frames of 800×800 fail; `scale: 0.25` fits.
  The map's per-frame `duration` is in ms and adds up to the running time since 0.4.0 (0.3.0: 1200 ms
  for a 1 s movie at 60 fps).
- **Lottie** reports what it approximated or left out in `notes`/`report`; tell the user. Placed
  bitmaps are exported as image layers since 0.4.0 (0.3.0 left them out); a bitmap used as the fill
  of a drawn shape is still left out, and so are layer filters (vendor notes).
- **One-frame exports** (`export_png`, `export_svg`) refuse a frame past the end; 0.3.0 wrote a PNG anyway.
- **HTML** embeds code, paths, images and sounds; `stored_frames`/`timelines` show what it kept.
- Video frame count equals the timeline frame count; duration = frames / fps.
- Text is outlined in SVG/Lottie, so verify text changes in the document
  (`ac_verify.py doc --text`), not in the exports.
- For a quick look without a deliverable, the CLI's `render`, `render-seq` and `gif`
  (1-based) are faster than export steps.
