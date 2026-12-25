---
title: Video
feature: video
---

# Video

Source: [_kit/video.py][] · tests: [tests/kit/test_video.py][]

Read what a video is when it is uploaded: its type, size, duration and when it was taken. Find a
Live Photo's hero frame. Make a poster still, a copy a browser plays, or a run of frames for a
small display, all kept in the [variant cache](imaging.md#the-variant-cache).

!!! when "When to use it"
    **Use it** to read a video's type, size, duration and time on upload, and to find a Live
    Photo's hero frame. Use it to make a poster still, a browser copy, or frames for a small
    display.

    **Not for** the original bytes: serve those as they are.

## Reading metadata

`inspect()` returns a `VideoInfo`. It reads the file's headers and decodes no frame:

```python
from ._kit.video import inspect

info = inspect(path)
info.content_type   # "video/quicktime" or "video/mp4"
info.brand          # the ftyp major brand, e.g. "qt  ", "mp42"
info.codec          # the video sample format: "avc1" (H.264), "hvc1"/"hev1" (HEVC), or None
info.width, info.height   # display pixels (swapped for a 90/270 rotation)
info.duration       # seconds, or 0 when the file does not say
info.created        # a timezone-aware datetime (UTC), or None
info.rotation       # display rotation in degrees: 0, 90, 180 or 270
```

`width` and `height` are the shape the video is shown in. A portrait iPhone clip is stored
landscape with a 90° rotation, and reports its portrait size.

A file that is not a readable video raises `video_unreadable`. A file over `MAX_BYTES` (2 GiB)
raises `video_too_large`.

## The Live Photo hero frame

A Live Photo is a `.mov` clip. Its **hero frame** is the still the phone shows.
`still_image_time()` returns the hero frame's time in seconds, or `None`:

```python
from ._kit.video import still_image_time

t = still_image_time(path)   # e.g. 0.5: the hero frame is half a second in
if t is None:
    ...                      # a plain clip, or a layout this does not recognise
```

`still_image_time()` never guesses and never raises. A clip without a hero frame, or with one in a
layout it does not recognise, returns `None`. Choosing a new hero frame and writing it to the file
is the integration's own code.

## Posters, transcodes and motion (the ffmpeg half)

Reading needs no ffmpeg. Making a poster, a transcode or motion frames runs Home Assistant's
ffmpeg. Get its path once, at setup:

```python
from ._kit.video import ffmpeg_binary, motion, poster, transcode

binary = ffmpeg_binary(hass)   # homeassistant.components.ffmpeg.get_ffmpeg_manager(hass).binary
```

The calls block while ffmpeg runs. Run them in the executor (`hass.async_add_executor_job`).
Every result goes through the cache, so a second request for the same output reads a file.

### `poster()`: a still

```python
variant = poster(cache, source, binary, 320, 180)   # at=None: the hero frame, else the midpoint
variant.data      # a baseline JPEG, exactly 320 x 180

poster(cache, source, binary, 1280, 1280, "contain")   # the whole picture, 1280 px on the long edge
```

| Argument | What it does |
|---|---|
| `width`, `height` | the still's size |
| `fit` | `"cover"` (the default) fills the size exactly and cuts the overhang; `"contain"` fits the whole picture inside it, in the shape the video is shown in, and scales a small video up |
| `at` | the time to grab, in seconds; by default the hero frame, else the clip's midpoint |
| `store=False` | makes the still without storing it |
| `ignore_editlist=True` | reads `at` on the untrimmed clip, so an editor reaches frames a trim hides |

A still at another time or size is another cache entry. Any positive size works.

### `transcode()`: a browser copy, at a size you choose

```python
variant = transcode(cache, source, binary, long_edge=720, crf=23)   # any size and quality
variant = transcode_tier(cache, source, binary, "720p")             # or a preset
variant.data      # a faststart H.264 MP4; serve it as video/mp4
```

| Argument | What it does | Range |
|---|---|---|
| `long_edge` | the long edge, in stored pixels, is scaled down to at most this, never up | 144 to 2160 px |
| `crf` | libx264 quality: lower is better and larger | 0 to 51 |
| `maxrate` | an optional bitrate cap in kilobits, such as `"700k"` | |
| `store=False` | makes the copy without storing it | |

A value outside its range is moved to the nearest end. Each transcode encodes the whole clip
again, so pick few sizes. The copy is faststart: a browser starts playing before the whole file
arrives.

A browser asks for a video in parts (Range requests), so serve the copy's file, `variant.path`. It
is `None` when the cache is off, and the cache can remove the file at any time, so keep the bytes as
the fallback:

```python
path = variant.path
if path and await hass.async_add_executor_job(path.is_file):
    return web.FileResponse(path, headers={"Content-Type": "video/mp4"})
return web.Response(body=variant.data, content_type="video/mp4")   # no Range: no seeking
```

`transcode_tier()` takes a preset from `TIERS` by name:

| Preset | Long edge | Quality | For |
|---|---|---|---|
| `540p` | ≤ 960 px | CRF 23, at most 2 Mbit/s | a phone, short clips, many on one page |
| `720p` | ≤ 1280 px | CRF 23, at most 3 Mbit/s | most panels |
| `1080p` | ≤ 1920 px | CRF 23, at most 6 Mbit/s | full screen on a computer or a TV |

These are the standard sizes, capped at bitrates
[Apple recommends](https://developer.apple.com/documentation/http-live-streaming/hls-authoring-specification-for-apple-devices).
Every copy is H.264 with AAC sound, which plays on iPhones and in every common browser.

### `motion()`: sampled frames

```python
m = motion(cache, source, binary, width=240, height=240, fps=12)   # a real-time loop
m = motion(cache, source, binary, width=160, height=90, count=24)  # an evenly spaced filmstrip
m.count           # how many frames
m.frame(0)        # the first frame, a baseline JPEG at the size you asked for
```

`motion()` returns a run of baseline JPEG frames, each filling `width` × `height`. Give exactly
one of `fps` or `count`:

| Argument | What it does | Range |
|---|---|---|
| `width`, `height` | each frame's size | 16 to 1280 px |
| `fps` | frames per second over the window: a real-time loop | above 0, at most 30 |
| `count` | that many frames, evenly spaced over the window: a filmstrip | 1 to 240 |
| `start` | where the window starts, in seconds | 0 or more |
| `duration` | the window's length; by default the rest of the clip | above 0; with `fps` at most 30 s |
| `store=False` | makes the frames without storing them | |
| `ignore_editlist=True` | samples the untrimmed clip | |

A run has at most 300 frames. A filmstrip can cover a clip of up to 24 hours. Each frame is the one
on show in the middle of its part of the window. There are fewer than `count` frames when the
window goes on after the picture ends.

Give `duration` for a file whose length `inspect()` cannot read, such as an MKV. Without it, the
filmstrip is the first `count` frames of the clip.

You get frames, not a GIF or one video. A small display fetches them one at a time with
`m.frame(i)`. ESPHome's `online_image`, for one, decodes JPEG but not GIF.

## The shared variant cache

Posters, transcodes and motion frames go in the same
[`VariantCache`](imaging.md#the-variant-cache) as rendered pictures. Either the `imaging` or the
`video` feature brings it. Hold one instance for both.

A new kit that changes how videos are made leaves the cached pictures alone, and the other way
round.

## Errors

The calls raise `VideoError(key, **placeholders)`, like the imaging feature's `ImageError`. `key`
names a translation, not a message. Map it to a translated Home Assistant error in the
integration's runtime:

| `key` | When | Placeholders |
|---|---|---|
| `video_unreadable` | the file is missing, or not a video the kit can read | `name`, `error` |
| `video_too_large` | over `MAX_BYTES` (2 GiB) | `name`, `limit` (in MiB) |
| `video_transcode_failed` | ffmpeg failed or timed out for a poster, transcode or motion run, or `maxrate` is not kilobits (`"700k"`) | `name`, `error` |
| `video_invalid_fit` | a `poster` fit that is not `cover` or `contain` | `fit`, `allowed` |
| `video_invalid_tier` | a `transcode_tier` preset name not in `TIERS` | `tier`, `allowed` |
| `video_invalid_size` | a poster width or height that is not positive | `width`, `height` |
| `video_invalid_motion` | `motion` not given exactly one of `fps` and `count`, or an `fps` or `duration` that is not positive | `reason` |

Give each key an `exceptions` entry in `translations/en.json`, and in the other languages.
`still_image_time()` raises nothing.

## Trying it

`inspect()` and `still_image_time()` read real files on `tmp_path`, with no network and no
ffmpeg. The kit's own tests in [tests/kit/test_video.py][] build small `.mov` and `.mp4` files
for them, including a Live Photo.

The tests of `poster()`, `transcode()` and `motion()` make tiny clips with ffmpeg, and are skipped
when ffmpeg is missing.

<!-- agents -->
- `_kit/video.py` (`video` feature): `inspect` and `still_image_time` read the box tree (standard
  library); `poster`, `transcode`, `transcode_tier` and `motion` run ffmpeg into `VariantCache`.
- All of them read files or run ffmpeg and block: call them in the executor.
- Pass `ffmpeg_binary(hass)`, ready in `async_setup_entry` (the manifest's `ffmpeg` dependency).
- ffmpeg times out after 120 s for a still and 600 s for a transcode or `motion`, holding an
  executor thread that long.
- `maxrate` is kilobits only (`"700k"`, `[1-9]\d*k`); anything else, `"2M"` too, is
  `video_transcode_failed`.
- `still_image_time` never raises: `None` means no hero frame was found, never an error.
- A transcode's MP4 sits in a file named `.jpg`: the caller sets `video/mp4`.
- Use `transcode_tier` with a `TIERS` preset (`540p`, `720p`, `1080p`); another size goes to
  `transcode`.
- `motion` takes exactly one of `fps` (a loop) or `count` (a filmstrip). A `Motion` is a frame
  sequence, never a container (GIF, MJPEG).
- In `count` mode over a window longer than 30 s, frames 2 s or more apart are each a seek of
  their own; all of them share the 600 s. A seek decodes from the keyframe before it.
- When an MP4 or MOV says its keyframes are more than two frame distances apart on average, one run
  decodes the whole window instead. A long clip in another container with few keyframes is slow,
  and can reach the 600 s.
- `poster`, `transcode` and `motion` raise only `VideoError`: each `video_*` key in the module
  docstring goes under `exceptions` in `translations/en.json`.
- Bump `VIDEO_VERSION` when a video output changes; imaging's variants in the cache stay.
<!-- /agents -->
