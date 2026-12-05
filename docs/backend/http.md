---
title: HTTP views
feature: http
---

# HTTP views

Source: [_kit/http.py][] · tests: [tests/kit/test_http.py][]

Serve what a WebSocket message cannot carry, such as a picture an `<img>` shows. You write what
the view answers. The kit does the parts Home Assistant leaves to each integration, from
checking the query to signed URLs.

!!! when "When to use it"
    **Use it** for what WebSocket cannot carry, such as a file to download.

    **Not for** data a panel or card asks for: that is a [WebSocket command](websocket.md),
    which is authenticated, typed and pushes updates.

## A view

```python
from aiohttp import web
import probatio

from ._kit.http import View, async_register_views, cached, handler

class PictureView(View):
    url = f"/api/{DOMAIN}/picture"
    name = f"api:{DOMAIN}:picture"

    @handler({probatio.Required("id"): str}, access=PICTURE_READ)
    async def get(self, request: web.Request, data: dict[str, Any]) -> web.StreamResponse:
        picture = await store.async_picture(data["id"])          # raises NotFound when gone
        headers = cached(request, picture.etag, max_age=3600)    # 304 when the browser has it
        return web.Response(body=picture.data, content_type="image/jpeg", headers=headers)


async_register_views(hass, PictureView())                        # in async_setup
```

A view reaches Home Assistant through `request.app[KEY_HASS]`, from
`homeassistant.components.http`. `access=` needs the [grants](grants.md) feature.

`@handler` is `@command` for a view. Each method of the view goes through it:

| Argument | What it does |
|---|---|
| `schema` | validates the query: a bad one is a 400 with the error |
| no `schema` | the view takes no query |
| `admin=True` | refuses non-admins with **403** |
| `access=Need(...)` | refuses anyone without a [grant](grants.md) with **403** |
| `tokens=` | lets a device in with a token: see [Devices with a token](#devices-with-a-token) |

The method gets the validated query as `data`, and the URL's parts as keyword arguments. The
Need's data is the query and the URL's parts: `{id}` in the URL is `data["id"]` to it.

Register views once, in `async_setup`. Home Assistant cannot take a view away.

Refusals are a 403, never a 401. Home Assistant counts every 401 as a failed login. The user
gets a "Login attempt failed" notification, and enough of them ban the IP address.

## Errors and translations

Raise errors as anywhere else in the integration, with `translation_domain`, `translation_key`
and placeholders:

| Raise | Status |
|---|---|
| `ServiceValidationError` | 400 |
| `NotFound`, from the kit | 404 |
| `HomeAssistantError` | 500 |
| `HttpError(413, "...")` | the status you give |

The answer is JSON:

```json
{"message": "No picture 7", "code": "picture_missing", "placeholders": {"id": "7"}}
```

`message` is English. The frontend shows the user's language with
`hass.localize(\`component.${domain}.exceptions.${code}.message\`, placeholders)`, after
`hass.loadBackendTranslation("exceptions", domain)`.

`HttpError` is for what is not for people, such as a bad upload. Its message is not translated.

## Signed URLs, for `<img>` and downloads

An `<img>` or a download link cannot send the Authorization header. Hand the page a signed URL
instead, from a WebSocket command:

```python
url = signed_url(hass, f"/api/{DOMAIN}/picture?id={pid}&v={picture.version}")
```

It is signed for the asker's login and works for GET and HEAD. Put the content's version in
the query, so a change is a new URL.

A signed URL expires while a page stays open. Set `requires_auth = False` on the view, and an
expired signature is a 403 instead of a 401.

## Devices with a token

A device outside Home Assistant, such as an e-paper frame, fetches a picture without a login of
its own. The view takes a token, the way Home Assistant's image entities hand theirs out:

```python
class FrameView(View):
    url = f"/api/{DOMAIN}/frame/{{entity_id}}"
    name = f"api:{DOMAIN}:frame"
    requires_auth = False

    @handler(tokens=lambda request: tokens_of(request.match_info["entity_id"]))
    async def get(self, request, data, entity_id): ...
```

`tokens` returns the tokens that open this request, given as `?token=`. It returns None when
what the request names is not there. A logged-in request opens it too.

| Request | Answer |
|---|---|
| a right token, or logged in | the view's answer |
| a missing or old token | 403 |
| something that is not there, logged in | 404 |
| something that is not there, not logged in | 403 |
| an `Authorization` header that failed | 401 |

`tokens=` does not go with `access=`. A token has no user, so no grant could let it in, and the
decorator raises `ValueError`. Check what a token opens in `tokens=` itself.

Keep the token out of logs: it is in the URL.

## Files and caching

```python
return file_response(path, name="report.pdf")              # download (attachment)
return file_response(path, download=False)                  # shown in the browser
```

Which files a request may name is the integration's own check. Resolve paths inside its own
folder, and refuse `..` and links.

`file_response` sends the file as it is. It answers Range requests with 206, so a video can
seek. The file's name can hold any character.

`cached(request, etag, max_age=..., private=True)` gives a generated response its ETag and
Cache-Control. It raises 304 when the browser already has it. With `max_age=0` the browser asks
every time and mostly gets a 304.

## Uploads

```python
@handler(access=FOLDER_CHANGE)
async def post(self, request, data):
    folder = await store.async_upload_folder(...)              # the integration's path checks
    got = await receive_file(request, "file", folder, max_bytes=200 * 1024 * 1024)
    await hass.async_add_executor_job(os.replace, got.path, folder / safe_name(got.filename))
```

`receive_file` streams the upload into a temporary file in the target folder. Move it to its
name from there. An upload over `max_bytes` is a 413.

`got.filename` is what the browser sent. Never use it as a path as it is.

A view's `max_body_size` does not limit `receive_file`. It only limits `request.post()` and
`request.json()`.

## Trying it

Test a view with Home Assistant's test clients:

```python
async def test_picture(hass, setup_entry, hass_client, hass_client_no_auth,
                       hass_read_only_access_token):
    client = await hass_client()                               # an admin with a grant
    assert (await client.get("/api/my/picture?id=1")).status == 200
    user = await hass_client(hass_read_only_access_token)      # no grant: 403, no failed login
    assert (await user.get("/api/my/picture?id=1")).status == 403
    anonymous = await hass_client_no_auth()                    # no login: 401
    assert (await anonymous.get("/api/my/picture?id=1")).status == 401
```

| To test | Send |
|---|---|
| a signed URL | no header, with `hass_client_no_auth()` |
| an expired signed URL | the same, after `freezer.tick(...)` past its lifetime |
| caching | `If-None-Match`, for a 304 |
| a part of a file | `Range`, for a 206 |
| an upload over the limit | a 413, with no temporary file left |

The kit's own tests in [tests/kit/test_http.py][] show each.

<!-- agents -->
- HTTP views are only for what WebSocket cannot carry: files, pictures for `<img>`, uploads and
  devices. Everything else is a WebSocket command.
- `_kit/http.py` is the `http` feature. Views subclass `View`, with `url` and
  `name = "api:<domain>:<what>"`.
- Each view method is decorated with `@handler(schema, admin=..., access=Need(...))`.
- `@handler` validates the query with the schema: a bad one is a 400. Without a schema a query
  is a 400.
- `@handler` answers refusals with 403, never 401. Home Assistant answers its own
  `require_admin` and `Unauthorized` with 401 and counts a 401 as a failed login: a "Login
  attempt failed" notification, and towards an IP ban.
- `async_register_views(hass, ...)` runs once in `async_setup`. Home Assistant cannot take a view
  away.
- The `http` feature adds `http` to the manifest's dependencies.
- A `HomeAssistantError` from a handler is answered as JSON `{message, code, placeholders}`:
  `ServiceValidationError` 400, `NotFound` 404, a refusal 403, anything else 500.
- `HttpError(status, msg)` answers any other status, untranslated.
- `<img>` and downloads get `signed_url(hass, path)` from a WebSocket command.
- `signed_url` gives the same URL to the same login and `lifetime` until half that lifetime
  (one hour by default) is over. A new signature would be a new URL, and the browser would
  download every picture again on each listing.
- The content's version goes in a signed URL's query.
- With `requires_auth = False`, `@handler` checks the login itself. An expired signature is a
  403, as in Home Assistant's image view. A failed `Authorization` header is still a 401.
- A view with `requires_auth = False` has `@handler` on every method. A kit test checks it.
- Devices use `@handler(tokens=lambda request: ...)`. A request for something that is not
  there is a 404 when logged in and a 403 otherwise.
- `tokens=` with `access=` raises `ValueError`.
- `file_response(path, name=...)` sends a file with Range requests (206), ETag and
  Last-Modified from aiohttp, and a `Content-Disposition` with `filename*=UTF-8''...`.
- `cached(request, etag, max_age=..., private=True)` returns ETag and Cache-Control headers and
  raises 304 when the request's `If-None-Match` has the ETag.
- `receive_file(request, field, folder, max_bytes=...)` streams a multipart part into a hidden
  temporary file in the target folder, on the same file system. The integration moves or
  deletes `.path`.
- `receive_file` answers 413 beyond `max_bytes`, also before reading when Content-Length says
  so. It removes the temporary file when anything fails.
- Path checks stay in the integration: which files a request may name, the names uploads get,
  what a device token opens, and what to log.
<!-- /agents -->
