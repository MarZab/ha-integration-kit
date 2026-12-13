---
title: Video
feature: video
---

# Video

Source: [_kit/video.py][] · tests: [tests/kit/test_video.py][]

This feature does two things with a video file.

**It reads.** `inspect()` tells you what the video is: its type, size, duration and when it was
taken. `still_image_time()` finds a Live Photo's hero frame. Both read the file's boxes directly,
with the standard library only — no ffmpeg, no Home Assistant, no dependency. This half parses the
ISO base-media / QuickTime box tree: `ftyp`, `moov` and the track tables.

**It derives.** `poster()` grabs a still, `transcode()` makes a browser-playable copy, and
`motion()` samples a run of frames. This half runs ffmpeg — Home Assistant's own binary — and keeps
every output in the shared [`VariantCache`](imaging.md#the-variant-cache).

The deriving half holds only generic, parameterized mechanisms. The caller passes the sizes,
bitrates and sampling rates; the kit clamps them to cost guards, never to one consumer's policy.
`TIERS` are shared named presets, which both consumers reach through `transcode_tier()`.

!!! when "When to use it"
    **Use it** to read what a video is on upload — its type, size, duration and time — and to find
    a Live Photo's hero frame. And to derive a poster still, a browser-playable transcode, or a run
    of motion frames for a small display, all cached and version-stamped.

    **Not for** the original bytes: serve those as they are. The reading half is standard library
    only, so keep those functions off the ffmpeg path.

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

It reads three headers. The movie header (`mvhd`) gives the duration and creation time. The video
track's header (`tkhd`) gives the display size and the display matrix. Its sample description
(`stsd`) gives the codec.

The matrix gives `rotation`: 0, 90, 180 or 270, where a non-quarter-turn matrix reads as 0. A 90 or
270 turn swaps the reported `width`/`height` to the displayed shape, so a portrait iPhone clip —
encoded landscape with a 90° matrix — reports its portrait dimensions.

A file that is not a readable video raises `video_unreadable`. One larger than `MAX_BYTES` (2 GiB)
raises `video_too_large` before any boxes are read.

## The Live Photo hero frame

A Live Photo is a `.mov` with a timed-metadata track. One of its samples marks the **hero frame**,
the still the phone shows. The mark is **not** the sample's value — that is a `0xFF` sentinel. It
is the sample's **position**: the presentation time, on the metadata track's timeline, of the
sample that carries the `com.apple.quicktime.still-image-time` key.

`still_image_time()` returns that time in seconds, or `None`:

```python
from ._kit.video import still_image_time

t = still_image_time(path)   # e.g. 0.5 — hero frame half a second in
if t is None:
    ...                      # a plain clip, or a layout this does not recognise
```

It works in three steps. It finds the key's local id in the metadata sample description
(`mebx` → `keys`). It finds the sample that carries that key, through the sample tables (`stts`,
`stsz`, `stsc`, `stco`/`co64`). Then it returns that sample's **presentation** time: its media
(decode) time mapped through the track's edit list (`edts` → `elst`) onto the movie timeline.

That mapping matters for a real iPhone Live Photo. Its single metadata sample sits at media time 0
and is positioned by a leading empty (dwell) edit, so the hero time is the dwell's duration, not 0.
A track with no edit list falls back to the plain media time — its cumulative `stts` duration over
the media timescale.

`still_image_time()` **never guesses**. A clip with no such track, or a metadata track laid out in
a way it does not recognise, returns `None`, not an approximation. It does not raise; `None` is the
only "no answer". Shoebox builds the hero-frame editor (writing `still-image-time`) on top of this
read side, the way its picture editor is built on imaging's read side.

## Posters, transcodes and motion (the ffmpeg half)

These run ffmpeg, so you give them its binary and a cache. The binary is Home Assistant's. The
`video` feature declares `ffmpeg` in the manifest's dependencies, so Home Assistant sets its ffmpeg
integration up first, and `ffmpeg_binary(hass)` returns the path. This is the one Home Assistant
import in the module; the reading half stays standard-library only:

```python
from ._kit.video import ffmpeg_binary, motion, poster, transcode

binary = ffmpeg_binary(hass)   # homeassistant.components.ffmpeg.get_ffmpeg_manager(hass).binary
```

They block, since they spawn ffmpeg, so a Home Assistant caller runs them in the executor
(`hass.async_add_executor_job`). Every output goes through the shared cache. Each is single-flight
— a concurrent burst for one key runs ffmpeg once — and stamped with `VIDEO_VERSION`.

### `poster()` — a still

```python
variant = poster(cache, source, binary, 320, 180)   # at=None -> hero frame, else midpoint
variant.data      # a baseline JPEG, exactly 320 x 180 (cover)
```

`at` is the time to grab, in seconds. It defaults to the Live Photo hero-frame time
(`still_image_time()`) when the clip has one, and the clip midpoint otherwise. The time and size
are both in the key, so stills at different times or sizes never collide. A size that is not
positive raises `video_invalid_size`. A poster is a single frame, so its size is free, like a
rendered picture; only the transcode **tiers** below are a fixed menu.

### `transcode()` — a browser copy, at a size you choose

```python
variant = transcode(cache, source, binary, long_edge=720, crf=23)   # any size/quality
variant = transcode_tier(cache, source, binary, "preview")          # or a shared preset
variant.data      # a faststart H.264 / MP4 (set the video/mp4 content type from the Variant)
```

`transcode()` is a generic mechanism. The caller chooses `long_edge` (the long edge scales down to
at most this, never up), `crf` (libx264 quality, lower is better and larger) and an optional
`maxrate` cap such as `"700k"`. Each call is a full, expensive re-encode, so `long_edge` and `crf`
are clamped to generic **cost guards** — roughly 144..2160 px and x264's 0..51. That is a guard on
the key space, not a policy. Size, quality and cap are all in the key, so different settings never
collide.

The output is a faststart H.264/MP4: the `moov` atom sits before `mdat`, so a browser can start
playing before the whole file arrives. It is `yuv420p` with even dimensions.

`TIERS` are shared **named presets** that both consumers reference — the same preview/full numbers,
shared values rather than one consumer's policy. `transcode_tier()` looks a preset up and spreads
it into `transcode()`. A name not in `TIERS` raises `video_invalid_tier`:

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

`motion()` samples a run of **baseline-JPEG frames** from the clip, at the `width` × `height` the
caller gives (cover). Give **exactly one** of two sampling modes:

- `fps` samples at that rate over `[start, start+duration]` — a real-time loop, for a small-display
  motion widget.
- `count` gives that many frames evenly spaced across the window — a filmstrip or scrubber.

`duration` defaults to the rest of the clip. Giving both modes, or neither, raises
`video_invalid_motion`. Every argument is clamped to generic **cost guards**, so an edge caller
cannot blow up the cache or a transcode:

| Argument | Clamp |
|---|---|
| `width`, `height` | ~16..640 px |
| `fps` | (0, 30] |
| `count` | 1..240 |
| `duration` | (0, 30] s |
| per run | an overall cap on frames |

The result is a frame **sequence**, never a single container such as GIF, MJPEG or a sprite sheet.
A consumer such as the fz18 Waveshare ESP32-P4 panel has a hardware JPEG decoder and pulls frames
one at a time — ESPHome's `online_image` decodes BMP, JPEG, PNG and QOI, not GIF. The whole
sequence is one cache entry, keyed on the size, rate, window and `VIDEO_VERSION`, so a burst runs
ffmpeg once; the frames stay individually addressable with `m.frame(i)`. The panel geometry — its
tile size and fps — lives at the edge that knows it, not in the kit.

## The shared variant cache

Posters, transcodes and motion frames share the same on-disk cache as rendered pictures:
[`VariantCache`](imaging.md#the-variant-cache) in [_kit/variants.py][], brought by the `imaging`
**or** the `video` feature. Each producer folds its own `VERSION` into the key — video's is
`VIDEO_VERSION`. So a change to how videos are derived ages out only video variants and leaves
imaging's untouched, and the other way round, even when one cache holds both. The cache stores
opaque bytes, so a transcode's MP4 lives there as readily as a poster's JPEG. The caller sets the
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

Give each key an `exceptions` entry in `translations/en.json`, and in the other languages.
`still_image_time()` raises nothing; it returns `None` when it cannot find the hero frame.

## Trying it

`inspect()` and `still_image_time()` read real files on `tmp_path` — no network, no ffmpeg. The
kit's own tests ([tests/kit/test_video.py][]) build synthetic `.mov`/`.mp4` box trees for those,
including a Live Photo's metadata track.

For the ffmpeg half they make tiny clips with ffmpeg on the fly, skipped when ffmpeg is missing.
Those cover the poster; the parameterized transcode and its presets (faststart, bounded, clamped);
the motion sampler (fps and count modes, the exactly-one-of guard, clamping); the single-flight;
and that bumping `VIDEO_VERSION` ages out only video variants.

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
