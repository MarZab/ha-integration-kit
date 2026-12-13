---
title: Pictures
feature: imaging
---

# Pictures

Source: [_kit/imaging.py][] · tests: [tests/kit/test_imaging.py][]

Prepare a picture at the size a page or a device asks for, and keep the prepared ones in a cache
on disk. You keep the original the user sent; the kit reads its crop and orientation, fits it to
the size, encodes a JPEG, and remembers the result so the next request is a file read. Pillow
ships with Home Assistant, so this feature adds no dependency of its own.

!!! when "When to use it"
    **Use it** to serve a thumbnail or a sized view of a picture the integration stores, or to
    render one for a device such as an ESPHome display.

    **Not for** the original bytes: serve those as they are. A format the browser shows (JPEG,
    PNG, WebP, GIF) needs no rendering for its full view.

## Rendering a size

`render()` gives the JPEG bytes; `prepare()` gives the fitted RGB image, for a caller that encodes
it itself (a display palette, another format).

```python
from ._kit.imaging import render

jpeg = render(path, 480, 480, "contain")        # a 480 px thumbnail, aspect kept
full = render(path, 2048, 2048, "contain")       # down to 2048 px on the long edge
```

It applies the picture's crop when asked (`use_crop`, off by default), its EXIF orientation, fits it
to the size, and encodes a JPEG — **baseline** by default (the widely decodable default; some small
displays, such as ESPHome's, decode only baseline), or progressive with `progressive=True`. For a
palette or another format a caller uses `prepare()` and encodes the image itself.

| `fit` | What you get |
|---|---|
| `"cover"` | exactly `width` × `height`, scaled to cover, the overhang cut evenly |
| `"contain"` | scaled to fit inside `width` × `height`, aspect kept |

`prepare(path, w, h, fit, *, use_crop=False)` returns the `Image.Image`. `use_crop=True` reads and
applies a stored crop (an Adobe Camera Raw XMP convention); it is off by default, so a consumer with
no such crop is left uncropped and an editor can draw a new one on. Writing metadata (lossless
rotate and crop) is not here; only the read side is, so a render is faithful.

A picture larger than `MAX_PIXELS` (50 megapixels) is a `picture_too_large` before it is fully
decoded — a JPEG is first drafted down at a reduced size, so an oversized one is refused cheaply.

## The variant cache

`VariantCache` keeps the rendered JPEGs: one per `(source, size, fit)`, named by a hash of the
source's real path, size and mtime, aged out least-recently-used within a byte budget. It lives in
[_kit/variants.py][] — the shared cache, brought by the `imaging` **or** the
[`video`](video.md) feature, so both derive onto one cache. Hold one instance (its lock and
eviction order are shared). `render_variant()` is the one call for the common case — it computes
the key (folding imaging's `VERSION`) and renders for you, so you never repeat `(path, w, h, fit)`:

```python
from ._kit.imaging import render_variant
from ._kit.variants import VariantCache

cache = VariantCache(hass.config.path(".cache", DOMAIN, "pictures"), 256 * 1024 * 1024)

variant = render_variant(cache, path, 480, 480, "contain")   # rendered once, then a file read
response = web.Response(body=variant.data, content_type="image/jpeg")
```

Use `cache.get(...)` with a `make` callable only when the variant is not `render()`'s plain output
(a different format, a palette). A burst of concurrent requests for one variant makes it once (the
rest wait and read the result); a missing source is an `ImageError`, as with `render()`.

| Call | What it does |
|---|---|
| `render_variant(cache, source, w, h, fit="cover", *, use_crop=False, progressive=False, extra="", store=True)` | the rendered JPEG through the cache, in one call; `use_crop` and `progressive` are part of the key, imaging's `VERSION` is folded in |
| `cache.get(source, w, h, fit, make, extra="", *, store=True, version="1")` | the variant, from the cache or made by `make` now; `.data`, `.key`, `.hit` |
| `store=False` | make it now, keep it out of the cache — for one-off pictures (trying display options) that would only push useful ones out |
| `extra="..."` | a further part of the key, when the same size can look different (a palette, a mode) |
| `version="..."` | the producer's own version, folded first (imaging passes its `VERSION`); defaults to imaging's original value |
| `cache.key(source, w, h, fit, extra="", *, version="1")` | the key a variant would have, without making it |
| `cache.usage()` | `(number of variants, bytes)`, for diagnostics |
| `cache.evict(keep=...)`, `cache.clear()` | trim to the budget, or empty the folder |
| a budget of `0` | turns the cache off: it always makes, never stores |

Size the budget above the working set: a budget smaller than the pictures in play makes every store
evict one the next request renders again, so a repeating scan is all misses.

The cache **removes only files named like its own** (a 64-hex `.jpg`) and its own leftover temp
files. Keep it under `.cache/<domain>/` so Home Assistant leaves it out of backups and the kit's
[removal](utilities.md#when-the-integration-is-deleted) clears it with the integration. It is
derived data: safe to clear, rebuilt on the next request.

Each producer folds its own `VERSION` into the key through `version=`. When a new kit changes what
`render()` produces, imaging's `VERSION` bumps, its old variants stop matching and are aged out, and
browsers get the new picture at a new key — while another producer's variants (the `video`
feature's posters and motion frames) are untouched, even in one shared cache.

## HEIC and other formats

iPhones save photos as HEIC, which browsers cannot show. This module stays HEIC-free — it does not
import `pillow-heif`, so the kit carries no binary wheel a component may not need. A component that
takes HEIC opts in:

1. Add `pillow-heif` to `manifest.json` requirements (and pin the same version in the `test` group
   of `pyproject.toml`, which a kit test checks). Match Home Assistant's version where it has one.
2. Call `pillow_heif.register_heif_opener()` once, at setup — import a small module of the
   integration's that does it, so it runs before the first render.

```python
import pillow_heif

pillow_heif.register_heif_opener()  # after this, Pillow — and so render() — opens HEIC
```

After that a HEIC is just another format to `render()`: read its size and EXIF time on upload,
store the original, and render a JPEG for the full view (browsers cannot show HEIC) and the
thumbnail on demand. Without the opener a HEIC file is a `picture_unreadable`, like any other
format Pillow cannot read.

## Errors

`render()` and `prepare()` raise `ImageError(key, **placeholders)`. It carries a translation `key`,
not a message — the integration owns the text. Map it to a translated Home Assistant error in the
runtime (the layer that already catches the integration's own errors):

| `key` | When | Placeholders |
|---|---|---|
| `picture_unreadable` | the file is missing, not an image, or a format Pillow cannot read (a HEIC without the opener) | `name`, `error` |
| `picture_too_large` | over `MAX_PIXELS` | `name`, `megapixels`, `limit` |
| `picture_invalid_fit` | a `fit` that is not `cover` or `contain` | `fit`, `allowed` |
| `picture_invalid_size` | a width or height that is not positive | `width`, `height` |

Give each key an `exceptions` entry in `translations/en.json` (and the other languages).

Two edges to know when you rely on the errors: a JPEG is decoded reduced *before* the `MAX_PIXELS`
check, so an oversized JPEG that scales down renders rather than raising `picture_too_large` (only
the pixels actually decoded are bounded); and a crop's straightening angle (XMP `crs:CropAngle`) is
read but not applied.

## Trying it

Render real images on `tmp_path` — no network, no mocking Pillow:

```python
from custom_components.my._kit.imaging import ImageError, render, render_variant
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

The kit's own tests in [tests/kit/test_imaging.py][] show rendering, orientation, the pixel limit
and the whole cache.

<!-- agents -->
- `_kit/imaging.py` is the `imaging` feature: render a picture to a size and keep the results in an
  on-disk cache. Pillow ships with Home Assistant, so it adds no dependency.
- `render(path, width, height, fit="cover", *, use_crop=False, progressive=False)` returns JPEG
  bytes — baseline by default (the widely decodable default; some small displays, such as ESPHome's,
  decode only baseline), progressive with `progressive=True`. For a palette or another format a
  caller encodes `prepare()`'s image itself.
- `prepare(...)` returns the fitted RGB `Image.Image`, for a caller that encodes it itself (a
  display palette, another format, a progressive JPEG). `use_crop=True` reads and applies a stored
  crop (an editor convention, e.g. Adobe Camera Raw); off by default, so a consumer with no such
  crop is left uncropped and an editor can draw a new one on.
- EXIF orientation is always applied; the crop (from XMP metadata) only with `use_crop`, so a render
  is faithful. Only the read side of the metadata is here; writing it (lossless rotate and crop) is
  an editor the integration builds on top.
- `fit` is `"cover"` (exactly width x height, overhang cut) or `"contain"` (fit inside, aspect
  kept, a small source scaled up); any other value is `ImageError("picture_invalid_fit")`, and a
  width or height that is not positive is `ImageError("picture_invalid_size")`.
- A picture over `MAX_PIXELS` (50 MP) is `ImageError("picture_too_large", limit=...)`; a JPEG is
  decoded reduced before the check, so an oversized JPEG that scales down renders instead.
- `ImageError(key, **placeholders)` carries a translation key, not a message. Keys and
  placeholders: `picture_unreadable` (name, error), `picture_too_large` (name, megapixels, limit),
  `picture_invalid_fit` (fit, allowed), `picture_invalid_size` (width, height). The integration's
  runtime maps it to a translated Home Assistant error; `translations/en.json` has each key it
  surfaces under `exceptions`.
- `VariantCache(directory, limit_bytes)` (in `_kit/variants.py`, the shared cache brought by
  imaging or the video feature) keeps one JPEG per (source path, size, mtime, width, height,
  fit[, extra], version), aged out least-recently-used within the budget. A budget of 0 turns it
  off; size it above the working set or a repeating scan thrashes.
- `render_variant(cache, source, w, h, fit="cover", *, use_crop=False, progressive=False, extra="", store=True)`
  is the one call for the common case: it computes the key (folding imaging's `VERSION`) and renders
  for you (no repeating of source/size/fit), with `use_crop` and `progressive` folded into the key.
  A concurrent burst for one key renders once.
- `cache.get(source, w, h, fit, make, extra="", *, store=True, version="1")` returns a
  `Variant(data, key, hit)` from the cache or made by `make()` now; use it when the variant is not
  `render()`'s plain output. `store=False` makes it without storing (one-off pictures); `extra`
  adds to the key; `version` is the producer's own (imaging passes its `VERSION`). A missing source
  is `ImageError("picture_unreadable")`, as with `render()`.
- The cache removes only files named like its own (a 64-hex `.jpg`) and its own temp files;
  `usage()`, `evict(keep=...)` and `clear()` manage it. Keep it under `.cache/<domain>/` so backups
  skip it and the integration's removal clears it.
- Each producer folds its own `VERSION` into the key through `version=`; bump imaging's `VERSION`
  when `render()` output changes, so old imaging variants age out and browsers fetch the new picture
  at a new key, while another producer's (video's) variants in the same cache are untouched.
- The module does not import Home Assistant and does not import `pillow_heif`. For HEIC a component
  adds `pillow-heif` to the manifest (and pins it in the test group) and calls
  `pillow_heif.register_heif_opener()` once at setup; without it a HEIC is `picture_unreadable`.
<!-- /agents -->
