-- rpr_engine.lua: runs inside REAPER. rpr.py prepends ARGS (a Lua table) and RESULT (a path).
-- Everything a user script may call is in the global table R.
local r = reaper
R = {warnings = {}, log = {}}
function R.warn(...) R.warnings[#R.warnings + 1] = string.format(...) end
local function fail(...) error(string.format(...), 0) end

-- JSON out ---------------------------------------------------------------------------------
local function esc(s)
  return '"' .. s:gsub('[%c"\\]', function(c) return string.format("\\u%04x", c:byte()) end) .. '"'
end
function R.json(v)
  local t = type(v)
  if t == "table" then
    local o = {}
    if #v > 0 or next(v) == nil then
      for i = 1, #v do o[i] = R.json(v[i]) end
      return "[" .. table.concat(o, ",") .. "]"
    end
    for k, x in pairs(v) do o[#o + 1] = esc(tostring(k)) .. ":" .. R.json(x) end
    table.sort(o)
    return "{" .. table.concat(o, ",") .. "}"
  elseif t == "number" then
    if v ~= v or v == math.huge or v == -math.huge then return "null" end
    return math.type(v) == "integer" and tostring(v) or string.format("%.6f", v)
  elseif t == "boolean" then return tostring(v)
  elseif t == "nil" then return "null" end
  return esc(tostring(v))
end

-- units ------------------------------------------------------------------------------------
function R.lin(db) return db <= -150 and 0 or 10 ^ (db / 20) end
function R.db(x) return x <= 1e-7 and -150 or 20 * math.log(x, 10) end
-- seconds: 12.5, "1:02.5", "b9" (bar 9), "b9.3" (beat 3), "b9.3.5" (beat 3 and a half)
function R.time(v)
  if type(v) == "number" then return v end
  local bar, rest = tostring(v):match("^[bB](%d+)%.?(.*)$")
  if bar then
    local beat = rest ~= "" and tonumber((rest:gsub("^(%d+)%.(%d+)$", "%1.%2"))) or 1
    return r.TimeMap2_beatsToTime(0, beat - 1, tonumber(bar) - 1)
  end
  local s = 0
  for part in tostring(v):gmatch("[^:]+") do s = s * 60 + (tonumber(part) or fail("bad time %q", tostring(v))) end
  return s
end
local PC = {C = 0, D = 2, E = 4, F = 5, G = 7, A = 9, B = 11}
function R.pitch(n)
  if type(n) == "number" then return math.floor(n) end
  if tonumber(n) then return math.floor(tonumber(n)) end
  local l, a, o = tostring(n):match("^(%a)([#b]?)(%-?%d+)$")
  if not l or not PC[l:upper()] then fail("bad note %q", tostring(n)) end
  return PC[l:upper()] + (a == "#" and 1 or a == "b" and -1 or 0) + (tonumber(o) + 1) * 12 -- C4 = 60
end

-- tracks -----------------------------------------------------------------------------------
function R.name(tr)
  if tr == r.GetMasterTrack(0) then return "MASTER" end
  return select(2, r.GetSetMediaTrackInfo_String(tr, "P_NAME", "", false))
end
function R.tracks() local t = {} for i = 0, r.CountTracks(0) - 1 do t[#t + 1] = r.GetTrack(0, i) end return t end
function R.find(name)
  if type(name) == "number" then return r.GetTrack(0, name - 1) end
  if name == "MASTER" then return r.GetMasterTrack(0) end
  local hit, n = nil, 0
  for _, tr in ipairs(R.tracks()) do
    if R.name(tr) == name then hit = hit or tr; n = n + 1 end
  end
  if not hit then
    for _, tr in ipairs(R.tracks()) do
      if R.name(tr):lower() == tostring(name):lower() then hit = hit or tr; n = n + 1 end
    end
  end
  if n > 1 then R.warn("%d tracks are called %q, used the first", n, name) end
  return hit
end
function R.track(name)
  local tr = R.find(name)
  if tr then return tr end
  local all = {}
  for _, t in ipairs(R.tracks()) do all[#all + 1] = R.name(t) end
  fail("no track %q; the project has: %s", tostring(name), table.concat(all, ", "))
end
function R.items(tr)
  local t = {}
  if tr then for i = 0, r.CountTrackMediaItems(tr) - 1 do t[#t + 1] = r.GetTrackMediaItem(tr, i) end
  else for i = 0, r.CountMediaItems(0) - 1 do t[#t + 1] = r.GetMediaItem(0, i) end end
  return t
end
-- depth list <-> I_FOLDERDEPTH
local function layout()
  local o, d = {}, 0
  for _, tr in ipairs(R.tracks()) do
    o[#o + 1] = {tr = tr, d = d}
    d = math.max(0, d + math.floor(r.GetMediaTrackInfo_Value(tr, "I_FOLDERDEPTH")))
  end
  return o
end
local function relayout(o)
  for i, e in ipairs(o) do
    r.SetMediaTrackInfo_Value(e.tr, "I_FOLDERDEPTH", (o[i + 1] and o[i + 1].d or 0) - e.d)
  end
end
function R.new_track(name, parent)
  local o, at, d = layout(), nil, 0
  at = #o + 1
  if parent then
    for i, e in ipairs(o) do
      if e.tr == parent then
        d, at = e.d + 1, i + 1
        while o[at] and o[at].d >= d do at = at + 1 end
      end
    end
  end
  r.InsertTrackAtIndex(at - 1, false)
  local tr = r.GetTrack(0, at - 1)
  table.insert(o, at, {tr = tr, d = d})
  relayout(o)
  r.GetSetMediaTrackInfo_String(tr, "P_NAME", name or "", true)
  return tr
end

-- FX ---------------------------------------------------------------------------------------
function R.fxname(tr, i)
  local _, n = r.TrackFX_GetFXName(tr, i, "")
  return n
end
local function short(n) return (n:gsub("^%w+: ", ""):gsub(" %(.*$", "")) end
function R.find_fx(tr, name)
  if type(name) == "number" then return name - 1 end
  local w = short(name):lower()
  for i = 0, r.TrackFX_GetCount(tr) - 1 do
    local n = R.fxname(tr, i)
    if n:lower() == name:lower() or short(n):lower() == w then return i end
  end
  local hit, n = nil, 0 -- else an unambiguous start of the name
  for i = 0, r.TrackFX_GetCount(tr) - 1 do
    if short(R.fxname(tr, i)):lower():sub(1, #w) == w then hit, n = i, n + 1 end
  end
  return n == 1 and hit or nil
end
local function fxlist(tr)
  local t = {}
  for i = 0, r.TrackFX_GetCount(tr) - 1 do t[#t + 1] = R.fxname(tr, i) end
  return #t > 0 and table.concat(t, ", ") or "none"
end
function R.add_fx(tr, name, at)
  local i = r.TrackFX_AddByName(tr, name, false, at and -1000 - at or -1)
  if i < 0 then fail("no FX %q (see: rpr.py fx WORDS)", name) end
  return i
end
function R.params(tr, fx)
  local t = {}
  for p = 0, r.TrackFX_GetNumParams(tr, fx) - 1 do
    local _, n = r.TrackFX_GetParamName(tr, fx, p, "")
    local _, s = r.TrackFX_GetFormattedParamValue(tr, fx, p, "")
    t[#t + 1] = {name = n, shown = s}
  end
  return t
end
local function num(s)
  s = tostring(s):lower()
  if s:find("%-inf") then return -150 elseif s:find("^%+?inf") then return 1e9 end
  local v, k = s:match("([%+%-]?%d*%.?%d+)%s*(k?)")
  return v and tonumber(v) * (k == "k" and 1000 or 1)
end
function R.param_index(tr, fx, key)
  if type(key) == "number" then return key end
  local k, pre = key:lower(), {}
  for i, p in ipairs(R.params(tr, fx)) do
    local n = p.name:lower()
    if n == k then return i - 1 end
    if n:sub(1, #k) == k then pre[#pre + 1] = i - 1 end
  end
  if #pre == 1 then return pre[1] end
  local all = {}
  for _, p in ipairs(R.params(tr, fx)) do all[#all + 1] = p.name end
  fail("%s parameter %q on %s; it has: %s", #pre > 1 and "ambiguous" or "no", key, R.fxname(tr, fx), table.concat(all, ", "))
end
-- Set a parameter to the value REAPER *shows* (-18, "ON", "2:1"), or {norm = 0..1}.
function R.set_param(tr, fx, key, want)
  local p = R.param_index(tr, fx, key)
  local function put(x) r.TrackFX_SetParamNormalized(tr, fx, p, x) end
  local function shown() return select(2, r.TrackFX_GetFormattedParamValue(tr, fx, p, "")) end
  if type(want) == "table" then put(want.norm) return shown() end
  if type(want) == "boolean" then put(want and 1 or 0) return shown() end
  local goal = type(want) == "number" and want or nil
  local before = r.TrackFX_GetParamNormalized(tr, fx, p)
  local N, px, pv, best, bd = 400, nil, nil, nil, math.huge
  for i = 0, N do
    put(i / N)
    local s = shown()
    if not goal then
      if s:lower() == tostring(want):lower() then return s end
    else
      local v = num(s)
      if v then
        if math.abs(v - goal) < bd then best, bd = i / N, math.abs(v - goal) end
        if pv and (pv - goal) * (v - goal) < 0 then -- bracketed: bisect
          local lo, hi, up = px, i / N, v > pv
          for _ = 1, 40 do
            local m = (lo + hi) / 2
            put(m)
            local mv = num(shown()) or v
            if math.abs(mv - goal) < bd then best, bd = m, math.abs(mv - goal) end
            if (mv < goal) == up then lo = m else hi = m end
          end
        end
        px, pv = i / N, v
      end
    end
    if bd == 0 then break end
  end
  if not goal and num(want) then return R.set_param(tr, fx, key, num(want)) end
  if not best then
    put(before)
    fail("%s / %s cannot show %s (it shows %s)", R.fxname(tr, fx), tostring(key), tostring(want), shown())
  end
  put(best)
  if bd > math.max(0.02 * math.abs(goal), 0.06) then
    R.warn("%s / %s: wanted %s, nearest is %s", R.fxname(tr, fx), tostring(key), tostring(want), shown())
  end
  return shown()
end
local BAND = {lowshelf = 0, highshelf = 1, lowpass = 3, highpass = 4, allpass = 5, notch = 6, bandpass = 7, bell = 8}
-- bands: {{type="highpass", freq=80, gain=0, bw=2}, ...}; ReaEQ has 5, unused ones are switched off
function R.eq(tr, fx, bands)
  if #bands > 5 then fail("ReaEQ has 5 bands here, %d given: add a second ReaEQ", #bands) end
  for i = 0, 4 do
    local b = bands[i + 1]
    if b then
      local ty = BAND[b.type or "bell"] or fail("band type %q: use lowshelf, highshelf, lowpass, highpass, allpass, notch, bandpass, bell", tostring(b.type))
      r.TrackFX_SetNamedConfigParm(tr, fx, "BANDTYPE" .. i, tostring(ty)) -- returns false even when it worked
      r.TrackFX_SetNamedConfigParm(tr, fx, "BANDENABLED" .. i, "1")
      if b.freq then R.set_param(tr, fx, i * 3, b.freq) end
      if b.gain then R.set_param(tr, fx, i * 3 + 1, b.gain) end
      if b.bw then R.set_param(tr, fx, i * 3 + 2, b.bw) end
    else r.TrackFX_SetNamedConfigParm(tr, fx, "BANDENABLED" .. i, "0") end
  end
end
-- f: {name, new, before, side, enabled, preset, params, bands, sample, note, remove}
function R.fx(tr, f)
  if type(f) == "string" then f = {name = f} end
  local i = not f.new and R.find_fx(tr, f.name) or nil
  if f.remove then
    if not i then fail("no FX %q on %s; it has: %s", f.name, R.name(tr), fxlist(tr)) end
    r.TrackFX_Delete(tr, i)
    return
  end
  i = i or R.add_fx(tr, f.name)
  if f.before then
    local b = R.find_fx(tr, f.before) or fail("no FX %q on %s to go before; it has: %s", f.before, R.name(tr), fxlist(tr))
    if b < i then
      r.TrackFX_CopyToTrack(tr, i, tr, b, true)
      i = b
    end
  end
  if f.preset then r.TrackFX_GetPresetIndex(tr, i) end -- loads the list; without it SetPreset fails
  if f.preset and not r.TrackFX_SetPreset(tr, i, f.preset) then
    fail("no preset %q for %s (see: rpr.py fx NAME --presets)", f.preset, f.name)
  end
  if f.bands then R.eq(tr, i, f.bands) end
  if f.sample then
    r.TrackFX_SetNamedConfigParm(tr, i, "FILE0", f.sample)
    r.TrackFX_SetNamedConfigParm(tr, i, "DONE", "")
    if f.note then
      local n = R.pitch(f.note)
      R.set_param(tr, i, "Note range start", {norm = n / 127})
      R.set_param(tr, i, "Note range end", {norm = n / 127})
    end
  end
  for k, v in pairs(f.params or {}) do R.set_param(tr, i, tonumber(k) or k, v) end
  if f.side then -- both outputs to one channel: two mono synths, one on each side, give width
    local bit = ({left = 1, right = 2})[f.side] or fail("side %q: use left or right", tostring(f.side))
    r.TrackFX_SetPinMappings(tr, i, 1, 0, bit, 0)
    r.TrackFX_SetPinMappings(tr, i, 1, 1, 0, 0)
  end
  if f.enabled ~= nil then r.TrackFX_SetEnabled(tr, i, f.enabled) end
  return i
end

-- routing ----------------------------------------------------------------------------------
function R.send(from, to, o)
  o = o or {}
  local s
  for i = 0, r.GetTrackNumSends(from, 0) - 1 do
    if r.GetTrackSendInfo_Value(from, 0, i, "P_DESTTRACK") == to
      and r.GetTrackSendInfo_Value(from, 0, i, "I_DSTCHAN") == (o.channel or 0) then s = i end
  end
  s = s or r.CreateTrackSend(from, to)
  r.SetTrackSendInfo_Value(from, 0, s, "D_VOL", R.lin(o.db or 0))
  r.SetTrackSendInfo_Value(from, 0, s, "I_SENDMODE", o.pre and 3 or 0) -- 3 = pre-fader, post-FX
  r.SetTrackSendInfo_Value(from, 0, s, "I_DSTCHAN", o.channel or 0)
  -- a send carries MIDI too unless told otherwise (31): drums keyed into a synth's ducker would play the synth
  r.SetTrackSendInfo_Value(from, 0, s, "I_MIDIFLAGS", o.midi and 0 or 31)
  return s
end
-- music ducked by voices: ReaComp on the music, keyed from channels 3/4
function R.duck(tr, d)
  if r.GetMediaTrackInfo_Value(tr, "I_NCHAN") < 4 then r.SetMediaTrackInfo_Value(tr, "I_NCHAN", 4) end
  for _, n in ipairs(d.by) do R.send(R.track(n), tr, {channel = 2}) end
  local i = R.add_fx(tr, "ReaComp")
  r.TrackFX_SetNamedConfigParm(tr, i, "renamed_name", "Ducker")
  r.TrackFX_SetParam(tr, i, R.param_index(tr, i, "SignIn"), 2 / 1084) -- detector: auxiliary input L+R
  R.set_param(tr, i, "Threshold", d.threshold or -40)
  R.set_param(tr, i, "Ratio", d.ratio or 4)
  R.set_param(tr, i, "Attack", d.attack or 50)
  R.set_param(tr, i, "Release", d.release or 500)
  R.set_param(tr, i, "RMS size", d.rms or 50)
  R.set_param(tr, i, "Knee", d.knee or 6)
  if d.lowpass then R.set_param(tr, i, "Lowpass", d.lowpass) end -- of the detector, e.g. 130 to hear only the kick
  return i
end

-- envelopes --------------------------------------------------------------------------------
local SHAPE = {linear = 0, square = 1, slow = 2, fast_start = 3, fast_end = 4, bezier = 5}
local ENV = {volume = {"Volume", 40406}, pan = {"Pan", 40407}, mute = {"Mute", 40867}}
function R.envelope(tr, key)
  local e = ENV[key:lower()]
  if e then
    local env = r.GetTrackEnvelopeByName(tr, e[1])
    if not env then
      r.SetOnlyTrackSelected(tr)
      local vol, pan = r.GetMediaTrackInfo_Value(tr, "D_VOL"), r.GetMediaTrackInfo_Value(tr, "D_PAN")
      r.Main_OnCommand(e[2], 0) -- moves the fader into the envelope and zeroes it: put it back
      r.SetMediaTrackInfo_Value(tr, "D_VOL", vol)
      r.SetMediaTrackInfo_Value(tr, "D_PAN", pan)
      env = r.GetTrackEnvelopeByName(tr, e[1])
    end
    return env or fail("could not create the %s envelope", key)
  end
  local f, p = key:match("^(.-)/(.+)$")
  if not f then fail("envelope %q: use volume, pan, mute or \"FX name/parameter\"", key) end
  local fx = R.find_fx(tr, f) or fail("no FX %q on %s; it has: %s", f, R.name(tr), fxlist(tr))
  local pi = R.param_index(tr, fx, p)
  return r.GetFXEnvelope(tr, fx, pi, true), fx, pi
end
-- points: {{time, value, shape}, ...}; value in dB for volume, as shown by REAPER for FX
function R.automate(tr, key, points)
  local env, fx, pi = R.envelope(tr, key)
  r.DeleteEnvelopePointRange(env, -1, 1e9)
  local mode, keep = r.GetEnvelopeScalingMode(env), fx and r.TrackFX_GetParamNormalized(tr, fx, pi)
  for _, p in ipairs(points) do
    local v = p[2]
    if key:lower() == "volume" then v = r.ScaleToEnvelopeMode(mode, R.lin(v))
    elseif key:lower() == "pan" then v = -v -- envelopes store left as positive
    elseif key:lower() == "mute" then v = (v == true or v == 1) and 0 or 1
    elseif fx then
      R.set_param(tr, fx, pi, v)
      v = r.TrackFX_GetParam(tr, fx, pi)
    end
    r.InsertEnvelopePoint(env, R.time(p[1]), v, SHAPE[p[3] or "linear"] or 0, 0, false, true)
  end
  if fx then r.TrackFX_SetParamNormalized(tr, fx, pi, keep) end
  r.Envelope_SortPoints(env)
  return env
end

-- items ------------------------------------------------------------------------------------
local function set(it, k, v) r.SetMediaItemInfo_Value(it, k, v) end
-- o: file, at, offset, length, loop, fade_in, fade_out, gain_db, rate, pitch, name, mute
function R.audio(tr, o)
  local src = r.PCM_Source_CreateFromFile(o.file)
  if not src then fail("cannot read %s", o.file) end
  local slen, isqn = r.GetMediaSourceLength(src)
  if isqn then slen = r.TimeMap2_QNToTime(0, slen) end
  if slen <= 0 then fail("no audio in %s", o.file) end
  local it = r.AddMediaItemToTrack(tr)
  local tk = r.AddTakeToMediaItem(it)
  r.SetMediaItemTake_Source(tk, src)
  local rate, off = o.rate or 1, R.time(o.offset or 0)
  local len = o.length and R.time(o.length) or (slen - off) / rate
  if not o.loop and len > (slen - off) / rate + 0.001 then
    R.warn("%s: only %.2f s left after the offset, item shortened (use loop)", o.file, (slen - off) / rate)
    len = (slen - off) / rate
  end
  set(it, "D_POSITION", R.time(o.at or 0))
  set(it, "D_LENGTH", len)
  set(it, "B_LOOPSRC", o.loop and 1 or 0)
  set(it, "D_FADEINLEN", 0) -- REAPER's default is 10 ms
  set(it, "D_FADEOUTLEN", 0)
  r.SetMediaItemTakeInfo_Value(tk, "D_STARTOFFS", off)
  r.SetMediaItemTakeInfo_Value(tk, "D_PLAYRATE", rate)
  r.SetMediaItemTakeInfo_Value(tk, "D_PITCH", o.pitch or 0)
  r.GetSetMediaItemTakeInfo_String(tk, "P_NAME", o.name or o.file:match("[^/]+$"), true)
  return it
end
local VEL = {x = 100, X = 120, o = 60}
-- o: at, bars or beats, repeat, notes {{pitch or {pitches}, beat, length, velocity}}, steps, channel, program, cc, name
function R.midi(tr, o)
  local at, out = R.time(o.at or 0), {}
  local qn0 = r.TimeMap2_timeToQN(0, at)
  local num_, den = r.TimeMap_GetTimeSigAtTime(0, at)
  local perbar = num_ * 4 / den
  local notes, last = {}, 0
  for _, n in ipairs(o.notes or {}) do
    for _, p in ipairs(type(n[1]) == "table" and n[1] or {n[1]}) do
      notes[#notes + 1] = {R.pitch(p), n[2], n[3], n[4] or 96}
      last = math.max(last, n[2] + n[3])
    end
  end
  for p, pat in pairs(o.steps or {}) do
    pat = pat:gsub("[%s|]", "")
    for i = 1, #pat do
      local v = VEL[pat:sub(i, i)]
      if v then notes[#notes + 1] = {R.pitch(p), (i - 1) / 4, 0.25, v} end
    end
    last = math.max(last, #pat / 4)
  end
  local len = o.bars and o.bars * perbar or o.beats or math.ceil(last / perbar - 1e-9) * perbar
  if len <= 0 then fail("MIDI item on %s has no notes and no length", R.name(tr)) end
  if last > len + 1e-6 then R.warn("%s: notes run past the item (%g beats, item %g)", R.name(tr), last, len) end
  for k = 0, (o["repeat"] or 1) - 1 do
    local s = qn0 + k * len
    local it = r.CreateNewMIDIItemInProj(tr, s, s + len, true)
    local tk = r.GetActiveTake(it)
    for _, n in ipairs(notes) do
      r.MIDI_InsertNote(tk, false, false, r.MIDI_GetPPQPosFromProjQN(tk, s + n[2]),
        r.MIDI_GetPPQPosFromProjQN(tk, s + n[2] + n[3]), (o.channel or 1) - 1, n[1], n[4], true)
    end
    local ch = (o.channel or 1) - 1
    if o.program then r.MIDI_InsertCC(tk, false, false, 0, 0xC0, ch, o.program - 1, 0) end -- General MIDI, 1-128
    for cc, v in pairs(o.cc or {}) do r.MIDI_InsertCC(tk, false, false, 0, 0xB0, ch, tonumber(cc), v) end
    r.MIDI_Sort(tk)
    r.GetSetMediaItemTakeInfo_String(tk, "P_NAME", o.name or R.name(tr), true)
    out[#out + 1] = it
  end
  return out
end
function R.item(tr, o)
  local its = o.file and {R.audio(tr, o)} or R.midi(tr, o)
  for _, it in ipairs(its) do
    set(it, "D_FADEINLEN", o.fade_in or 0)
    set(it, "D_FADEOUTLEN", o.fade_out or 0)
    set(it, "D_VOL", R.lin(o.gain_db or 0))
    set(it, "B_MUTE", o.mute and 1 or 0)
  end
  return its
end

-- General MIDI through macOS's own synth. One shared instance: two or more of them crash REAPER
-- (it processes tracks in parallel and Apple's synth does not stand that).
local GM, DLS = "GM Synth", "AUi: DLSMusicDevice (Apple)"
function R.gm(tr, t)
  local synth = R.find(GM)
  if not synth then
    synth = R.new_track(GM)
    R.add_fx(synth, DLS)
  end
  local ch = 10
  if t.gm ~= "drums" then
    local used = {[10] = true}
    for i = 0, r.GetTrackNumSends(synth, -1) - 1 do
      local src = r.GetTrackSendInfo_Value(synth, -1, i, "P_SRCTRACK")
      local _, v = r.GetSetMediaTrackInfo_String(src, "P_EXT:gm_channel", "", false)
      used[tonumber(v) or 0] = true
    end
    ch = 1
    while used[ch] do ch = ch + 1 end
    if ch > 16 then fail("more than 15 melodic gm tracks") end
  end
  r.GetSetMediaTrackInfo_String(tr, "P_EXT:gm_channel", tostring(ch), true)
  r.SetMediaTrackInfo_Value(tr, "B_MAINSEND", 0)
  R.send(tr, synth, {midi = true})
  -- the track has no audio of its own, so level and pan go out as MIDI controllers
  local cc = {["7"] = math.floor(math.min(127, 100 * 10 ^ ((t.volume_db or 0) / 40)) + 0.5), ["10"] = math.floor(64 + 63 * (t.pan or 0) + 0.5)}
  for _, it in ipairs(t.items or {}) do
    it.channel, it.cc = ch, cc
    if t.gm ~= "drums" then it.program = t.gm end
  end
  t.volume_db, t.pan = nil, nil
end

-- spec -------------------------------------------------------------------------------------
local function color(c)
  local a, b, d = c:match("^#(%x%x)(%x%x)(%x%x)$")
  if not a then fail("color %q: use #rrggbb", c) end
  return r.ColorToNative(tonumber(a, 16), tonumber(b, 16), tonumber(d, 16)) | 0x1000000
end
local function make_tracks(list, parent, todo)
  for _, t in ipairs(list or {}) do
    local tr = R.find(t.name)
    if t.remove then
      r.DeleteTrack(R.track(t.name))
    else
      tr = tr or R.new_track(t.name, parent)
      if t.rename then r.GetSetMediaTrackInfo_String(tr, "P_NAME", t.rename, true) end
      todo[#todo + 1] = {tr, t}
      make_tracks(t.tracks, tr, todo)
    end
  end
end
local function dress(tr, t)
  local function s(k, v) if v ~= nil then r.SetMediaTrackInfo_Value(tr, k, v) end end
  local function b(k, v) if v ~= nil then s(k, v and 1 or 0) end end
  s("D_VOL", t.volume_db and R.lin(t.volume_db))
  s("D_PAN", t.pan)
  s("I_NCHAN", t.channels)
  s("I_CUSTOMCOLOR", t.color and color(t.color))
  b("B_MUTE", t.mute)
  b("B_PHASE", t.phase)
  b("B_MAINSEND", t.main_send)
  if t.solo ~= nil then s("I_SOLO", t.solo and 2 or 0) end
  for _, f in ipairs(t.fx or {}) do R.fx(tr, f) end
  if t.clear_items then for _, it in ipairs(R.items(tr)) do r.DeleteTrackMediaItem(tr, it) end end
  for _, it in ipairs(t.items or {}) do R.item(tr, it) end
end
function R.apply(s)
  for k, id in pairs{title = "PROJECT_TITLE", author = "PROJECT_AUTHOR"} do
    if s[k] then r.GetSetProjectInfo_String(0, id, s[k], true) end
  end
  if s.sample_rate then
    r.GetSetProjectInfo(0, "PROJECT_SRATE", s.sample_rate, true)
    r.GetSetProjectInfo(0, "PROJECT_SRATE_USE", 1, true)
  end
  if s.bpm then r.SetCurrentBPM(0, s.bpm, false) end
  if s.time_signature then
    local n, d = s.time_signature:match("^(%d+)/(%d+)$")
    r.SetTempoTimeSigMarker(0, -1, 0, -1, -1, s.bpm or r.Master_GetTempo(), tonumber(n), tonumber(d), false)
  end
  for _, t in ipairs(s.tempo or {}) do -- {at, bpm, ramp}
    r.SetTempoTimeSigMarker(0, -1, R.time(t[1]), -1, -1, t[2], 0, 0, t[3] and true or false)
  end
  r.UpdateTimeline()
  local todo = {}
  make_tracks(s.tracks, nil, todo)
  for _, x in ipairs(todo) do if x[2].gm then R.gm(x[1], x[2]) end end
  for _, x in ipairs(todo) do dress(x[1], x[2]) end
  for _, x in ipairs(todo) do -- needs all tracks
    for _, snd in ipairs(x[2].sends or {}) do R.send(x[1], R.track(snd.to), snd) end
    if x[2].duck then R.duck(x[1], x[2].duck) end
    for k, pts in pairs(x[2].envelopes or {}) do R.automate(x[1], k, pts) end
  end
  if s.master then dress(r.GetMasterTrack(0), s.master) end
  for _, m in ipairs(s.markers or {}) do
    r.AddProjectMarker2(0, false, R.time(m.at), 0, m.name or "", -1, m.color and color(m.color) or 0)
  end
  for _, m in ipairs(s.regions or {}) do
    r.AddProjectMarker2(0, true, R.time(m.from), R.time(m.to), m.name or "", -1, m.color and color(m.color) or 0)
  end
  r.SelectAllMediaItems(0, false)
  local n = 0
  for _, tr in ipairs(R.tracks()) do
    r.SetTrackSelected(tr, false)
    if R.find_fx(tr, DLS) then n = n + 1 end
  end
  if n > 1 then R.warn("%d Apple synths in one project crash REAPER at random; use \"gm\" on the tracks, which shares one", n) end
end

-- read-back --------------------------------------------------------------------------------
local function val(tr, k) return r.GetMediaTrackInfo_Value(tr, k) end
function R.track_state(tr, d)
  local parent = r.GetParentTrack(tr)
  local t = {name = R.name(tr), guid = r.GetTrackGUID(tr), depth = d or 0, parent = parent and R.name(parent), volume_db = R.db(val(tr, "D_VOL")),
    pan = val(tr, "D_PAN"), mute = val(tr, "B_MUTE") > 0, solo = val(tr, "I_SOLO") > 0, channels = val(tr, "I_NCHAN"),
    main_send = val(tr, "B_MAINSEND") > 0, fx = {}, sends = {}, items = {}, envelopes = {}}
  for i = 0, r.TrackFX_GetCount(tr) - 1 do
    local ps, all = {}, R.params(tr, i)
    local _, orig = r.TrackFX_GetNamedConfigParm(tr, i, "original_name")
    local eq = (orig ~= "" and orig or R.fxname(tr, i)):find("ReaEQ")
    for k = 1, math.min(#all, 200) do
      local n = all[k].name
      if n == "" or ps[n] then n = k - 1 .. ":" .. n end
      -- ReaEQ: three parameters per band; leave out the bands that are switched off
      local off = eq and k <= 15 and select(2, r.TrackFX_GetNamedConfigParm(tr, i, "BANDENABLED" .. (k - 1) // 3)) == "0"
      if not off then ps[n] = all[k].shown end
    end
    local _, ni, no = r.TrackFX_GetIOSize(tr, i)
    local pins = {}
    for o = 0, 1 do
      for k = 0, math.min(o == 0 and ni or no, 8) - 1 do pins[#pins + 1] = string.format("%x", (r.TrackFX_GetPinMappings(tr, i, o, k))) end
    end
    local has, pr = r.TrackFX_GetPreset(tr, i, "")
    t.fx[#t.fx + 1] = {name = R.fxname(tr, i), type = orig ~= R.fxname(tr, i) and orig or nil, enabled = r.TrackFX_GetEnabled(tr, i), offline = r.TrackFX_GetOffline(tr, i),
      preset = pr ~= "" and pr or nil, params = ps, pins = table.concat(pins, " ")}
  end
  for i = 0, r.GetTrackNumSends(tr, 0) - 1 do
    local function sv(k) return r.GetTrackSendInfo_Value(tr, 0, i, k) end
    t.sends[#t.sends + 1] = {to = R.name(sv("P_DESTTRACK")), db = R.db(sv("D_VOL")), pre = sv("I_SENDMODE") ~= 0,
      channel = math.floor(sv("I_DSTCHAN")), midi = math.floor(sv("I_MIDIFLAGS")) & 31 ~= 31, mute = sv("B_MUTE") > 0}
  end
  for i = 0, r.CountTrackEnvelopes(tr) - 1 do
    local e = r.GetTrackEnvelope(tr, i)
    local _, n = r.GetEnvelopeName(e)
    local pts, mode = {}, r.GetEnvelopeScalingMode(e)
    for k = 0, math.min(r.CountEnvelopePoints(e), 2000) - 1 do
      local _, tm, v = r.GetEnvelopePoint(e, k)
      pts[#pts + 1] = {tm, n == "Volume" and R.db(r.ScaleFromEnvelopeMode(mode, v)) or v}
    end
    t.envelopes[#t.envelopes + 1] = {name = n, points = pts}
  end
  if tr == r.GetMasterTrack(0) then return t end
  for _, it in ipairs(R.items(tr)) do
    local function iv(k) return r.GetMediaItemInfo_Value(it, k) end
    local o = {guid = select(2, r.GetSetMediaItemInfo_String(it, "GUID", "", false)), at = iv("D_POSITION"), length = iv("D_LENGTH"), gain_db = R.db(iv("D_VOL")), mute = iv("B_MUTE") > 0,
      fade_in = iv("D_FADEINLEN"), fade_out = iv("D_FADEOUTLEN"), loop = iv("B_LOOPSRC") > 0}
    local tk = r.GetActiveTake(it)
    if tk then
      o.name = r.GetTakeName(tk)
      o.takes = r.CountTakes(it)
      o.take_gain_db = R.db(math.abs(r.GetMediaItemTakeInfo_Value(tk, "D_VOL"))) -- negative = flipped phase
      o.offset = r.GetMediaItemTakeInfo_Value(tk, "D_STARTOFFS")
      o.rate = r.GetMediaItemTakeInfo_Value(tk, "D_PLAYRATE")
      if r.TakeIsMIDI(tk) then
        o.midi, o.notes = true, {}
        local _, n = r.MIDI_CountEvts(tk)
        for k = 0, n - 1 do
          local _, _, mu, s, e, ch, p, v = r.MIDI_GetNote(tk, k)
          s, e = r.MIDI_GetProjQNFromPPQPos(tk, s), r.MIDI_GetProjQNFromPPQPos(tk, e)
          o.notes[#o.notes + 1] = {p, s, e - s, v, ch + 1}
        end
      else
        local src = r.GetMediaItemTake_Source(tk)
        while src and r.GetMediaSourceParent(src) do src = r.GetMediaSourceParent(src) end
        o.file = src and r.GetMediaSourceFileName(src, "") or ""
        if o.file ~= "" and not r.file_exists(o.file) then o.missing = true end
      end
    end
    t.items[#t.items + 1] = o
  end
  return t
end
function R.state()
  local s = {length = r.GetProjectLength(0), bpm = r.Master_GetTempo(), tracks = {}, markers = {}, regions = {}, tempo = {}}
  local n, d = r.TimeMap_GetTimeSigAtTime(0, 0)
  s.time_signature = math.floor(n) .. "/" .. math.floor(d)
  s.title = select(2, r.GetSetProjectInfo_String(0, "PROJECT_TITLE", "", false))
  if r.GetSetProjectInfo(0, "PROJECT_SRATE_USE", 0, false) > 0 then
    s.sample_rate = math.floor(r.GetSetProjectInfo(0, "PROJECT_SRATE", 0, false))
  end
  for _, e in ipairs(layout()) do s.tracks[#s.tracks + 1] = R.track_state(e.tr, e.d) end
  s.master = R.track_state(r.GetMasterTrack(0))
  local i = 0
  while true do
    local more, reg, a, b, nm, id = r.EnumProjectMarkers3(0, i)
    if more == 0 then break end
    if reg then s.regions[#s.regions + 1] = {from = a, to = b, name = nm, id = id}
    else s.markers[#s.markers + 1] = {at = a, name = nm, id = id} end
    i = i + 1
  end
  for k = 0, r.CountTempoTimeSigMarkers(0) - 1 do
    local _, t, _, _, bpm, a, b, l = r.GetTempoTimeSigMarker(0, k)
    s.tempo[#s.tempo + 1] = {at = t, bpm = bpm, sig = a > 0 and (a .. "/" .. b) or nil, ramp = l}
  end
  return s
end

-- silence ----------------------------------------------------------------------------------
-- {{from, to}, ...} where every given track stays under db for at least min seconds (before FX and fader)
function R.silences(tracks, db, min)
  local SR, BL, len, limit = 8000, 160, r.GetProjectLength(0), R.lin(db)
  local n = math.ceil(len * SR / BL)
  local loud, acc = {}, {}
  for _, tr in ipairs(tracks) do
    local a, CH = r.CreateTrackAudioAccessor(tr), 2
    local buf = r.new_array(BL * 50 * CH)
    for c = 0, n - 1, 50 do
      buf.clear()
      if r.GetAudioAccessorSamples(a, SR, CH, c * BL / SR, BL * 50, buf) > 0 then
        local t = buf.table()
        for b = 0, 49 do
          local m = 0
          for k = b * BL * CH + 1, (b + 1) * BL * CH do local v = math.abs(t[k]) if v > m then m = v end end
          if m > limit then loud[c + b] = true end
        end
      end
    end
    r.DestroyAudioAccessor(a)
  end
  local out, st = {}, nil
  for b = 0, n do
    if b < n and not loud[b] then st = st or b
    elseif st then
      local a, e = st * BL / SR, math.min(b * BL / SR, len)
      if e - a >= min then out[#out + 1] = {a, e} end
      st = nil
    end
  end
  return out
end
-- remove a time range from the whole project: items, automation, markers, regions and tempo move along
function R.cut(from, to)
  r.GetSet_LoopTimeRange(true, false, from, to, false)
  r.Main_OnCommand(40201, 0)
  r.GetSet_LoopTimeRange(true, false, 0, 0, false)
  for _, it in ipairs(R.items()) do
    local p = r.GetMediaItemInfo_Value(it, "D_POSITION")
    local e = p + r.GetMediaItemInfo_Value(it, "D_LENGTH")
    if math.abs(e - from) < 1e-4 and r.GetMediaItemInfo_Value(it, "D_FADEOUTLEN") < 0.005 then set(it, "D_FADEOUTLEN", 0.005) end
    if math.abs(p - from) < 1e-4 and r.GetMediaItemInfo_Value(it, "D_FADEINLEN") < 0.005 then set(it, "D_FADEINLEN", 0.005) end
  end
end
