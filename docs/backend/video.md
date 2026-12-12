---
title: Video
feature: video
---

# Video

Source: [_kit/video.py][] · tests: [tests/kit/test_video.py][]

Read a video's metadata and a Live Photo's hero-frame time from the file's boxes — with the
standard library only, no ffmpeg and no Home Assistant — and **derive** bytes from the frames with
ffmpeg: a still `poster()`, a browser `transcode()` at a caller-chosen long edge and quality, and
a run of sampled `motion()` frames. The reading half parses the ISO base-media / QuickTime box
tree (`ftyp`, `moov` and the track tables); the deriving half runs Home Assistant's ffmpeg
integration binary and keeps every output in the shared [`VariantCache`](imaging.md#the-variant-cache).

The ffmpeg half holds only generic, parameterized mechanisms — the caller passes sizes, bitrates
and sampling rates (clamped to cost guards, never to a single consumer's policy). `TIERS` are
shared named presets both consumers reference through `transcode_tier()`.

!!! when "When to use it"
    **Use it** to read what a video is (its type, size, duration and time) on upload and to find a
    Live Photo's hero frame; and to derive a poster still, a browser-playable transcode, or a run
    of motion frames for a small display, all cached and version-stamped.

    **Not for** the original bytes — serve those as they are; and the reading half is standard
    library only, so keep those functions off the ffmpeg path.

## Reading metadata

`inspect()` returns a `VideoInfo` read from the boxes, without decoding a single frame:

```python
from ._kit.video import inspect

info = inspect(path)
info.content_type   # "video/quicktime" or "video/mp4"
info.brand          # the ftyp major brand, e.g. "qt  ", "mp42"
info.codec          # the video sample format: "avc1" (H.264), "hvc1"/"hev1" (HEVC)
info.width, info.height   # display pixels (swapped for a 90/270 rotation)
info.duration       # seconds
info.created        # a timezone-aware datetime (UTC), or None
info.rotation       # display rotation in degrees: 0, 90, 180 or 270
```

It reads the movie header (`mvhd`) for the duration and creation time, the video track's header
(`tkhd`) for the display size and the display matrix, and its sample description (`stsd`) for the
codec. The matrix gives `rotation` (0/90/180/270; a non-quarter-turn matrix reads as 0), and a
90/270 turn swaps the reported `width`/`height` to the displayed shape — a portrait iPhone clip,
encoded landscape with a 90° matrix, reports its portrait dimensions. A file that is not a readable
video is a `video_unreadable`; one larger than `MAX_BYTES` (2 GiB) is a `video_too_large` before any
boxes are read.

## The Live Photo hero frame

A Live Photo is a `.mov` with a timed-metadata track. One of its samples marks the **hero frame** —
the still the phone shows. The mark is **not** the sample's value (that is a `0xFF` sentinel): it is
the sample's **position**, the presentation time on the metadata track's timeline of the sample
that carries the `com.apple.quicktime.still-image-time` key.

`still_image_time()` returns that time, in seconds, or `None`:

```python
from ._kit.video import still_image_time

t = still_image_time(path)   # e.g. 0.5 — hero frame half a second in
if t is None:
    ...                      # a plain clip, or a layout this does not recognise
```

It finds the key's local id in the metadata sample description (`mebx` → `keys`), finds the sample
that carries that key (through the sample tables — `stts`, `stsz`, `stsc`, `stco`/`co64`), and
returns that sample's **presentation** time: its media (decode) time mapped through the track's edit
list (`edts` → `elst`) onto the movie timeline. That mapping matters for a real iPhone Live Photo,
whose single metadata sample sits at media time 0 and is positioned by a leading empty (dwell) edit
— the hero time is the dwell's duration, not 0. A track with no edit list falls back to the plain
media time (its cumulative `stts` duration over the media timescale).

It **never guesses**: a clip with no such track, or a metadata track laid out in a way it does not
recognise, is `None`, not an approximation. It does not raise — `None` is the only "no answer".
Shoebox builds the hero-frame editor (writing `still-image-time`) on top of this read side, as its
picture editor is built on imaging's read side.

## Posters, transcodes and motion (the ffmpeg half)

These run ffmpeg, so they are given its binary and a cache. The binary is Home Assistant's: the
`video` feature declares `ffmpeg` in the manifest's dependencies, so Home Assistant sets its ffmpeg
integration up first, and `ffmpeg_binary(hass)` returns the path (the one Home Assistant import in
the module — the reading half stays standard-library only):

```python
from ._kit.video import ffmpeg_binary, motion, poster, transcode

binary = ffmpeg_binary(hass)   # homeassistant.components.ffmpeg.get_ffmpeg_manager(hass).binary
```

They are blocking (they spawn ffmpeg), so a Home Assistant caller runs them in the executor
(`hass.async_add_executor_job`). Every output goes through the shared cache, single-flight (a
concurrent burst for one key runs ffmpeg once) and stamped with `VIDEO_VERSION`.

### `poster()` — a still

```python
variant = poster(cache, source, binary, 320, 180)   # at=None -> hero frame, else midpoint
variant.data      # a baseline JPEG, exactly 320 x 180 (cover)
```

`at` is the time to grab (seconds). It defaults to the Live Photo hero-frame time
(`still_image_time()`) when the clip has one, else the clip midpoint. The time and size are in the
key, so stills at different times or sizes never collide; a size that is not positive is a
`video_invalid_size`. A poster is a single frame, so its size is free (like a rendered picture) —
only the transcode **tiers** below are a fixed menu.

### `transcode()` — a browser copy, at a size you choose

```python
variant = transcode(cache, source, binary, long_edge=720, crf=23)   # any size/quality
variant = transcode_tier(cache, source, binary, "preview")          # or a shared preset
variant.data      # a faststart H.264 / MP4 (set the video/mp4 content type from the Variant)
```

`transcode()` is a generic mechanism: the caller chooses `long_edge` (the long edge is scaled down
to at most this, never up), `crf` (libx264 quality, lower is better/larger) and an optional
`maxrate` cap (e.g. `"700k"`). Each is a full, expensive re-encode, so `long_edge` and `crf` are
clamped to generic **cost guards** (roughly 144..2160 px and x264's 0..51) — a guard on the key
space, not a policy. The size, quality and cap are all in the key, so different settings never
collide. The output is faststart H.264/MP4 (the `moov` atom before `mdat`, so a browser can start
playing before the whole file arrives), `yuv420p` with even dimensions.

`TIERS` are shared **named presets** both consumers reference (the same preview/full numbers, so
they are shared values, not single-consumer policy); `transcode_tier()` looks one up and spreads it
into `transcode()`. A preset name not in `TIERS` is a `video_invalid_tier`:

| Preset | Long edge | Quality | For |
|---|---|---|---|
| `preview` | ≤ 480 px | CRF 30, ~0.7 Mbit/s cap | a small, low-bitrate proxy (scrub, placeholder) |
| `full` | ≤ 1080 px | CRF 23 | a faithful browser copy |

### `motion()` — sampled frames

```python
m = motion(cache, source, binary, width=240, height=240, fps=12)   # a real-time loop
m = motion(cache, source, binary, width=160, height=90, count=24)  # an evenly-spaced filmstrip
m.count           # how many frames
m.frame(0)        # the first frame, a baseline JPEG at the size you asked for
```

A run of **baseline-JPEG frames** sampled from the clip, at the `width` × `height` the caller gives
(cover). Give **exactly one** of `fps` (sample at that rate over `[start, start+duration]` — a
real-time loop, e.g. a small-display motion widget) or `count` (that many frames evenly spaced
across the window — a filmstrip/scrubber); `duration` defaults to the rest of the clip. Giving both
or neither is a `video_invalid_motion`. Every argument is clamped to generic **cost guards**
(width/height ~16..640, fps (0, 30], count 1..240, duration (0, 30] s, and an overall cap on frames
per run) so an edge caller cannot blow up the cache or a transcode.

It is a frame **sequence**, never a single container (GIF/MJPEG/sprite-sheet): a consumer such as
the fz18 Waveshare ESP32-P4 panel has a hardware JPEG decoder and pulls JPEG frames one at a time
(ESPHome's `online_image` decodes BMP/JPEG/PNG/QOI, not GIF). The whole sequence is one cache entry
(keyed on the size, rate, window and `VIDEO_VERSION`, so a burst runs ffmpeg once), and the frames
stay individually addressable (`m.frame(i)`). The panel geometry (its tile size and fps) lives at
the edge that knows it, not in the kit.

## The shared variant cache

Posters, transcodes and motion frames are kept in the same on-disk cache as rendered pictures:
[`VariantCache`](imaging.md#the-variant-cache) in [_kit/variants.py][], brought by the `imaging`
**or** the `video` feature. Each producer folds its own `VERSION` into the key (video's is
`VIDEO_VERSION`), so a change to how videos are derived ages out only video variants and leaves
imaging's untouched (and the other way round), even when one cache holds both. The cache stores
opaque bytes, so a transcode's MP4 lives there as readily as a poster's JPEG; the caller sets the
content type from the returned `Variant`.

## Errors

`inspect()` raises `VideoError(key, **placeholders)` — a translation `key`, not a message, like the
imaging feature's `ImageError`. Map it to a translated Home Assistant error in the integration's
runtime:

| `key` | When | Placeholders |
|---|---|---|
| `video_unreadable` | the file is missing, or not a video the box parser can read | `name`, `error` |
| `video_too_large` | over `MAX_BYTES` (2 GiB) | `name`, `limit` |
| `video_transcode_failed` | ffmpeg failed for a poster, transcode or motion run | `name`, `error` |
| `video_invalid_tier` | a `transcode_tier` preset name not in `TIERS` | `tier`, `allowed` |
| `video_invalid_size` | a poster width or height that is not positive | `width`, `height` |
| `video_invalid_motion` | `motion` not given exactly one of `fps`/`count` (or a bad window) | `reason` |

Give each key an `exceptions` entry in `translations/en.json` (and the other languages).
`still_image_time()` raises nothing: it returns `None` when it cannot find the hero frame.

## Trying it

`inspect()` and `still_image_time()` read real files on `tmp_path` — no network, no ffmpeg. The
kit's own tests ([tests/kit/test_video.py][]) build synthetic `.mov`/`.mp4` box trees (including a
Live Photo's metadata track) for those, and make tiny clips with ffmpeg on the fly (skipped when
ffmpeg is missing) to check the poster, the parameterized transcode and its presets (faststart,
bounded, clamped), the motion sampler (fps and count modes, the exactly-one-of guard, clamping),
the single-flight, and that bumping `VIDEO_VERSION` ages out only video variants.

<!-- agents -->
- `_kit/video.py` is the `video` feature. The reading half (`inspect`, `still_image_time`) is
  standard library only — no ffmpeg, no Home Assistant, no dependency. The deriving half (`poster`,
  `transcode`, `motion`) runs ffmpeg; the feature adds `ffmpeg` to the manifest's dependencies.
- `inspect(path)` returns a `VideoInfo(content_type, brand, codec, width, height, duration,
  created, rotation)`, read from `ftyp`/`mvhd`/`tkhd`/`stsd` without decoding a frame. `content_type`
  is `video/quicktime` or `video/mp4`; `codec` is the sample format (`avc1` H.264, `hvc1`/`hev1`
  HEVC); `width`/`height` are display pixels (swapped for a 90/270 rotation); `created` is a UTC
  datetime or `None`; `rotation` is the track-header matrix's quarter-turn (0/90/180/270, else 0).
- `inspect` raises `VideoError(key, **placeholders)` — a translation key, like imaging's
  `ImageError`: `video_unreadable` (name, error) for a file that is not a readable video,
  `video_too_large` (name, limit) over `MAX_BYTES` (2 GiB). Put each key under `exceptions` in
  `translations/en.json`.
- `still_image_time(path)` returns the Live Photo hero-frame time in seconds, or `None`. The hero
  frame is marked by the sample POSITION (presentation time) of the metadata sample carrying
  `com.apple.quicktime.still-image-time`, not by its value (a `0xFF` sentinel). It reads the key
  from the `mebx`/`keys` sample description and the sample's time from `stts`/`stsz`/`stsc`/`stco`,
  then maps that media time through the track's edit list (`edts`/`elst`) onto the movie timeline —
  so a real iPhone Live Photo, whose single sample is positioned by a leading empty (dwell) edit,
  reads the dwell's duration as the hero time, not 0.
- `still_image_time` never guesses and never raises: a plain clip or a metadata-track layout it
  does not recognise is `None`. Writing `still-image-time` (the hero-frame editor) is the
  integration's, built on top of this read side.
- `ffmpeg_binary(hass)` returns the ffmpeg binary from Home Assistant's ffmpeg integration
  (`get_ffmpeg_manager(hass).binary`); it is the only Home Assistant import, lazy, so the reading
  half imports without Home Assistant. Pass it to `poster`/`transcode`/`motion`. They block (they
  run ffmpeg), so a Home Assistant caller runs them in the executor.
- `poster(cache, source, ffmpeg, width, height, *, at=None, store=True, ignore_editlist=False)`
  renders a baseline-JPEG still at `width`x`height` (cover), `at` defaulting to `still_image_time()`
  else the clip midpoint; a non-positive size is `video_invalid_size`. `ignore_editlist=True` grabs
  on the media timeline, so a trimmed clip's frames outside its presented window are reachable (an
  editor's scrubber); it is a distinct cache key from the default.
- `transcode(cache, source, ffmpeg, *, long_edge, crf, maxrate=None, store=True)` makes a faststart
  H.264/MP4 at a caller-chosen long edge and CRF (clamped to generic cost guards ~144..2160 px and
  0..51), optional bitrate cap; size/quality/cap are in the key. The caller sets the `video/mp4`
  content type from the `Variant`.
- `transcode_tier(cache, source, ffmpeg, tier="preview", *, store=True)` is the thin convenience
  over `transcode` for a shared `TIERS` preset — `preview` (≤ 480, low bitrate) or `full` (≤ 1080).
  A name not in `TIERS` is `video_invalid_tier`. Presets are shared values, not single-consumer
  policy; a one-off size goes to `transcode` directly.
- `motion(cache, source, ffmpeg, *, width, height, fps=None, count=None, start=0.0, duration=None,
  store=True, ignore_editlist=False)` returns a `Motion` of baseline-JPEG frames sampled from the
  clip at the caller's size. Give exactly one of `fps` (a real-time loop) or `count` (an
  evenly-spaced filmstrip); both or neither is `video_invalid_motion`. All args clamped to cost
  guards. `ignore_editlist=True` samples on the media timeline (a trimmed clip's full range), a
  distinct cache key. `Motion.frame(i)` is one frame; it is a SEQUENCE, never a container. Panel
  geometry (tile size, fps) lives at the edge.
- An ffmpeg failure is `video_transcode_failed` (name, error). Put `video_transcode_failed`,
  `video_invalid_tier`, `video_invalid_size` and `video_invalid_motion` under `exceptions` in
  `translations/en.json`.
- Posters, transcodes and motion frames share imaging's on-disk `VariantCache` (`_kit/variants.py`,
  brought by imaging or video), single-flight (a burst for one key runs ffmpeg once); each producer
  folds its own `VERSION` (video's is `VIDEO_VERSION`), so one producer's change never evicts
  another's variants.
<!-- /agents -->
