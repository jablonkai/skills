# Sonic Pi gotchas

Verified on Sonic Pi 5.1.0 (SuperSonic engine v0.106) on macOS.

## Changed in 5.1

- **The default tempo is 120 BPM, not 60.** Code without `use_bpm` plays twice as fast
  as on 5.0. Put `use_bpm 60` at the top to get the old speed.
- `with_bpm` and `sync` inside `density`/`with_bpm_mul` (or after `use_bpm_mul`) no
  longer speed the tempo up, so pieces that relied on it play slower.
- `:rodeo` has its chorus on by default (`use_chorus: 0` for the old sound), and the
  `:tremolo` FX defaults to a triangle wave (`wave: 4` for the old one).
- `:blade`'s `vibrato_rate_slide:` and `vibrato_depth_slide:` are in beats.
- MIDI goes out on channel 1 only; `channel: "*"` sends to all 16.
- macOS 14.4 or later is required.

## Timing

- **Sound lands 0.5 s after evaluation** (`current_sched_ahead_time` = 0.5).
  `sp.py record` starts the recorder after that lead time. A manual
  `record-start` → `run` take therefore begins with about 0.5 s of silence.
- **`stop` does not cancel notes already scheduled.** Up to 0.5 s of the old music
  (plus release tails) still plays after `stop-all-jobs`. `sp.py record` waits 1 s
  after stopping before it records, so a new take is not polluted.
- **Recording is realtime.** There is no offline render. Budget wall-clock time
  equal to the take, plus about 3 s.
- `use_bpm` affects `sleep`, `release:`/`sustain:` times and `sample_duration`.
  `sp.py record --bpm` must match it, or the take is cut short or runs long.

## Loops

- A `live_loop` without `sleep`/`sync` raises "loop did not sleep or sync!" and stops.
- **An unknown sample name is not an error.** `sample :drum_snare_sof` logs
  "no match found, skipping" and plays nothing. `sp.py run`/`record` print these as
  `WARNING`, and `sp.py logs --errors` includes them. Check the name against
  [dsl-reference.md](dsl-reference.md). A missing file path is skipped the same way, but a
  file that exists and cannot be decoded raises "Could not load sample".
- Re-running a file re-defines its loops in place. Loops from earlier runs that are
  missing from the new code keep playing. Use `stop` (all jobs), or redefine the
  loop with `stop` as its body.
- A runtime error inside a loop kills **that** loop only; the rest keep playing.
  The error can arrive after `run`'s wait window, so check `sp.py logs --errors`.
- `with_fx` wrapped **around** a `live_loop` is evaluated once: a later re-run does
  not change its options, and code placed after the block runs with the FX already
  torn down. Put `with_fx` inside the loop body.
- Without `use_random_seed`, `rrand`/`choose`/`shuffle` still give the same
  sequence on every run, because Sonic Pi seeds each thread deterministically.
  Change the seed to get variation; keep it to reproduce a take.

## Sessions

- **A crashed helper takes its session with it**, within about 2 s: the daemon is
  started with `--exit-when-stdin-closes`, and the helper holds that pipe. A daemon
  started without the flag only notices missing keep-alives, after 50–90 s.
- **The bundled `headless-record.rb` writes no file on 5.1.0** and ends with
  `ECONNREFUSED`. It talks to the engine over UDP, but the engine listens on TCP. Use
  `sp.py record` (the spider's recorder) instead. See [osc-protocol.md](osc-protocol.md).
- A headless session and the GUI can run at the same time; each picks free ports.
  Both play on the default output device.
- **An open GUI cannot be driven from outside on 5.1.** The spider now gets its token on
  stdin instead of its command line, and the log only shows it once the app has quit.
  `sp.py attach` still works on 5.0, where it is blind: errors show only in the GUI.
- `osc-cues` (port 4560) is Sonic Pi's **incoming** OSC port for `sync "/osc*/..."`
  from other apps. It is not the code-evaluation port.

## Security posture

- The control sockets (helper, daemon, spider: UDP; engine: TCP) and the cue port are on
  localhost. The engine process also holds two UDP sockets on all interfaces, on random
  ports; they are Sonic Pi's own, and the helper never uses them. There is no HTTP
  endpoint, so browsers cannot reach the session (no cross-origin exposure).
- Every spider and daemon message must carry Sonic Pi's per-launch 32-bit token;
  messages without it are logged and ignored.
- The helper keeps the token in `$TMPDIR/sonic-pi-skill/state.json` (mode 0600,
  directory 0700) and never prints it.
- **The token is not a strong secret.** Any process running as the same user can
  read it from that file, and evaluated code is full Ruby with the
  user's file and network access. Treat a running session like an open Ruby REPL:
  do not run code from untrusted sources, and `shutdown` when done.
- **Stop path:**
  - `sp.py stop`: stops all jobs.
  - `sp.py shutdown`: stops jobs and ends the engine. In attach mode it only stops
    jobs and detaches.
  - Killing the helper: the daemon, spider and engine exit within about 2 s.
