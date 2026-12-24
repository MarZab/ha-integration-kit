---
title: Pictures
feature: imaging
---

# Pictures

Source: [_kit/imaging.py][] · tests: [tests/kit/test_imaging.py][]

Your integration stores a photo the user uploaded. It is often huge, and often an iPhone HEIC that
no browser shows. This feature makes a JPEG of it at the size you ask for: a thumbnail for a list,
a full view for a page, a frame for a small display. Results are cached on disk.

!!! when "When to use it"
    **Use it** to serve a thumbnail or a sized view of a picture the integration stores, or to
    render one for a device such as an ESPHome display.

    **Not for** the original bytes: serve those as they are. A format the browser shows (JPEG,
    PNG, WebP, GIF) needs no rendering for its full view.

## Rendering a size

`render()` returns the JPEG bytes:

```python
from ._kit.imaging import render

jpeg = render(path, 480, 480, "contain")        # a 480 px thumbnail, aspect kept
full = render(path, 2048, 2048, "contain")       # at most 2048 px on the long edge
```

| Argument | What it does |
|---|---|
| `path` | the original picture, which you keep |
| `width`, `height` | the size you ask for |
| `fit` | `"cover"` (the default) or `"contain"`, see below |
| `use_crop=True` | applies a crop stored in the picture's XMP metadata (Adobe Camera Raw) |
| `progressive=True` | a progressive JPEG instead of a baseline one |

| `fit` | What you get |
|---|---|
| `"cover"` | exactly `width` × `height`, scaled to cover, the overhang cut evenly |
| `"contain"` | scaled to fit inside `width` × `height`, aspect kept; a small picture is scaled up |

The picture's EXIF orientation is always applied. A stored crop is not, unless you pass
`use_crop=True`. Leave it off when you show the picture as the file holds it, or when an editor
draws a new crop.

The JPEG is baseline by default. Every decoder reads baseline, and some small displays, such as
ESPHome's, read nothing else.

`prepare()` takes the same arguments but `progressive`, and returns the fitted RGB
`Image.Image`. Use it when you encode the picture yourself, such as with a display palette or in
another format.

A picture over `MAX_PIXELS` (50 megapixels) raises `picture_too_large`.

## The variant cache

`render_variant()` renders through a `VariantCache` from [_kit/variants.py][]. The first request
renders. Every later one reads the file:

```python
from ._kit.imaging import render_variant
from ._kit.variants import VariantCache

cache = VariantCache(hass.config.path(".cache", DOMAIN, "pictures"), 256 * 1024 * 1024)

variant = render_variant(cache, path, 480, 480, "contain")   # rendered once, then a file read
response = web.Response(body=variant.data, content_type="image/jpeg")
```

`render_variant()` takes `render()`'s arguments after the cache. A variant has:

| Field | What it is |
|---|---|
| `.data` | the bytes |
| `.key` | changes when the original or the arguments change, so it can serve as an ETag |
| `.hit` | whether it came from the cache |
| `.path` | its file in the cache, for serving a video in parts; `None` when it is not stored. The cache can remove the file at any time: fall back to `.data` |

| Call | What it does |
|---|---|
| `VariantCache(directory, limit_bytes)` | the cache, in a folder, within a byte budget |
| `render_variant(cache, source, w, h, fit="cover", *, use_crop=False, progressive=False, extra="", store=True)` | the rendered JPEG, from the cache or rendered now |
| `cache.get(source, w, h, fit, make, extra="", *, store=True, version="1")` | the variant, from the cache or made by your `make()` now |
| `cache.key(source, w, h, fit, extra="", *, version="1")` | the key a variant would have, without making it |
| `cache.usage()` | `(number of variants, bytes)`, for diagnostics |
| `cache.evict(keep=...)` | removes the least recently used variants until the cache fits its budget |
| `cache.clear()` | removes every variant |

| Argument | What it does |
|---|---|
| `store=False` | makes the variant without storing it, for a one-off that would push useful ones out |
| `extra="..."` | a further part of the key, when one size can look different, such as with a palette |
| `version="..."` | your own version for what `make()` produces; raise it when its output changes |
| a budget of `0` | turns the cache off: it always makes, never stores |

Use `cache.get()` with a `make` callable only when the variant is not `render()`'s output, such
as another format.

Hold one `VariantCache` per folder. The `imaging` and [`video`](video.md) features share it.

Make the budget larger than the pictures in use at one time. A smaller budget drops a picture
before it is asked for again, and every request renders.

Keep the folder under `.cache/<domain>/`. Home Assistant leaves it out of backups, and the kit's
[removal](utilities.md#when-the-integration-is-deleted) deletes it with the integration. Its
contents are safe to clear: the next request renders them again.

## HEIC and other formats

iPhones save photos as HEIC. The kit does not read HEIC on its own. An integration that takes
HEIC adds it in two steps:

1. Add `pillow-heif` to the requirements in `manifest.json`. Pin the same version in the `test`
   group of `pyproject.toml`, where a kit test checks it. Use Home Assistant's version where it
   has one.
2. Call `pillow_heif.register_heif_opener()` once, at setup, before the first render. A small
   module of the integration's that does it on import is enough.

```python
import pillow_heif

pillow_heif.register_heif_opener()  # after this, Pillow and render() open HEIC
```

After that `render()` reads a HEIC like any other format. On upload, read its size and EXIF time
and store the original. Render the JPEG for the full view and the thumbnail on demand. Without the
opener, a HEIC raises `picture_unreadable`.

## Editing a JPEG's metadata

The kit reads a picture's orientation and crop, and writes neither. An editor that turns or crops
a JPEG without encoding it again is your own code. It takes the file apart with these, changes a
metadata segment, and copies the image data as it is:

```python
from ._kit.imaging import EXIF_HEADER, is_exif, jpeg_segments

segments, start = jpeg_segments(data)   # [(marker, payload), ...], and where the image data starts
exif = [payload[len(EXIF_HEADER):] for marker, payload in segments if is_exif((marker, payload))]
image_data = data[start:]               # goes back unchanged after the segments
```

| Name | What it is |
|---|---|
| `jpeg_segments(data)` | the segments before the image data, and the offset where that starts |
| `is_exif(segment)`, `is_xmp(segment)` | whether a segment is the EXIF or the XMP one; its payload starts with `EXIF_HEADER` or `XMP_HEADER` |
| `STANDALONE_MARKERS` | the markers written without a length and a payload |
| `crs_prefix(xmp)` | the namespace prefix the XMP uses for the crop's fields (`CROP_FIELDS`), or `None`; escape it in a regular expression |
| `valid_orientation(value)` | an EXIF orientation from 1 to 8; anything else is 1 |
| `get_orientation(path)`, `get_crop(path)` | the orientation, and the crop in fractions of the stored picture or `None` |
| `rotated(orientation, degrees)` | the orientation after a turn clockwise, by a multiple of 90 |
| `shown_point(orientation, x, y)`, `stored_point(orientation, x, y)` | a point of the stored picture in the shown one, and back |
| `picture_unreadable(path, err)` | the `ImageError` for a file you cannot read, without its full path (in [_kit/variants.py][]) |

## Errors

`render()`, `prepare()` and the cache raise `ImageError(key, **placeholders)`. `key` names a
translation, not a message. Map it to a translated Home Assistant error in the runtime, where the
integration's own errors are caught:

| `key` | When | Placeholders |
|---|---|---|
| `picture_unreadable` | the file is missing, not an image, or a format Pillow cannot read, such as a HEIC without the opener | `name`, `error` |
| `picture_too_large` | over `MAX_PIXELS` | `name`, `megapixels`, `limit` |
| `picture_invalid_fit` | a `fit` that is not `cover` or `contain` | `fit`, `allowed` |
| `picture_invalid_size` | a width or height that is not positive | `width`, `height` |
| `not_jpeg`, `damaged_jpeg` | only from `jpeg_segments()`: not a JPEG, or one cut short | |
| `rotate_by_90` | only from `rotated()`: a turn that is not a multiple of 90 | |

Give each key an `exceptions` entry in `translations/en.json`, and in the other languages.

## Trying it

Render real images on `tmp_path`, with no network and no mocked Pillow:

```python
from custom_components.my._kit.imaging import render, render_variant
from custom_components.my._kit.variants import ImageError
from custom_components.my._kit.variants import VariantCache

def test_render_fits_and_caches(tmp_path):
    src = tmp_path / "a.jpg"
    Image.new("RGB", (1200, 800)).save(src, "JPEG")
    assert Image.open(io.BytesIO(render(src, 100, 100, "cover"))).size == (100, 100)

    cache = VariantCache(tmp_path / "c", 1 << 20)
    once = render_variant(cache, src, 64, 64, "contain")
    again = render_variant(cache, src, 64, 64, "contain")
    assert not once.hit and again.hit and again.data == once.data
```

The kit's own tests in [tests/kit/test_imaging.py][] cover rendering, orientation, the pixel
limit and the cache.

<!-- agents -->
- `_kit/imaging.py` (`imaging` feature) renders a picture to a size; `_kit/variants.py` has
  `VariantCache` and `ImageError` (brought by `imaging` or `video`).
- `render`, `prepare`, `render_variant` and the cache's `get`, `usage`, `evict` and `clear` block:
  call them in the executor.
- Use `render_variant` for `render()`'s output; `cache.get(..., make)` only for another variant.
- Output is baseline JPEG by default, because small displays such as ESPHome's decode only
  baseline; `progressive=True` is opt-in.
- The XMP crop applies only with `use_crop=True`; the EXIF orientation always.
- `ImageError(key, **placeholders)` is a translation key: map it to a translated Home Assistant
  error, with each key it surfaces under `exceptions` in `translations/en.json`.
- Every cache file is `<64 hex>.jpg`, MP4s too: the content type comes from the caller. Take the file
  from `variant.path`, not from the folder and key; it can be `None`, or evicted before it is opened.
- Keep the cache under `.cache/<domain>/`: backups skip it and removing the integration clears it.
- A budget below the working set makes a repeating scan all misses; a budget of 0 turns it off.
- Bump imaging's `VERSION` when `render()` output changes; video's variants in the cache stay.
- Public for an editor of JPEG metadata: `jpeg_segments`, `is_exif`, `is_xmp`,
  `STANDALONE_MARKERS`, `crs_prefix`, `valid_orientation` and `picture_unreadable`. A `_kit` name
  that starts with an underscore can change in any release.
- `crs_prefix` returns the prefix as the packet has it: a pattern needs `re.escape` around it.
- HEIC: add `pillow-heif` to the manifest (pinned in the `test` group) and call
  `pillow_heif.register_heif_opener()` once at setup, or a HEIC is `picture_unreadable`.
<!-- /agents -->
