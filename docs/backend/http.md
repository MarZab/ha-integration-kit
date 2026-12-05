---
title: HTTP views
feature: http
---

# HTTP views

Source: [_kit/http.py][] · tests: [tests/kit/test_http.py][]

Some things do not fit a WebSocket message: a picture an `<img>` shows, a file to download, an
upload, a device outside Home Assistant fetching its picture. Those need an HTTP view, and Home
Assistant's views leave a lot to each integration: checking the query, refusing without
counting a failed login, answering errors the frontend can translate, caching, signed URLs,
streaming uploads. The `http` feature does those once.

!!! when "When to use it"
    **Use it** for files, pictures, uploads and devices.

    **Not for** data a panel or card asks for: that is a [WebSocket command](websocket.md),
    which is authenticated, typed and pushes updates.

## A view

```python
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

`@handler(schema, admin=, access=)` is `@command` for a view: the query is validated (a bad
one is a 400 with the error; no schema: no query), `admin=True` refuses non-admins and
`access=Need(...)` anyone without a [grant](grants.md), both with **403**. The Need's data is
the query and the URL's parts (`{id}` in the URL is `data["id"]` to it). The method gets the
validated query as `data`, and the URL's parts as keyword arguments. Views are registered once,
in `async_setup`: Home Assistant cannot take one away. The manifest needs `http` in its
dependencies.

**Why 403.** Home Assistant answers its own `require_admin` and `Unauthorized` with 401, and
counts every 401 as a failed login: the user gets a "Login attempt failed" notification, and
enough of them ban the IP address, for someone who did log in and only lacked a right. The
kit answers refusals with 403.

## Errors and translations

Raise as anywhere else in the integration: `ServiceValidationError` (400), `NotFound` from the
kit (404), `HomeAssistantError` (500), with `translation_domain`, `translation_key` and
placeholders. The answer is JSON:

```json
{"message": "No picture 7", "code": "picture_missing", "placeholders": {"id": "7"}}
```

`message` is English; the frontend shows the user's language with
`hass.localize(\`component.${domain}.exceptions.${code}.message\`, placeholders)` (after
`hass.loadBackendTranslation("exceptions", domain)`). For what is not for people (a bad upload),
`HttpError(413, "...")` answers with that status and message.

## Signed URLs, for `<img>` and downloads

An `<img>` or a download link cannot send the Authorization header. The integration hands the
page a signed URL instead, from a WebSocket command:

```python
url = signed_url(hass, f"/api/{DOMAIN}/picture?id={pid}&v={picture.version}")
```

It is signed for the asker's login and works for GET and HEAD. The same URL comes back for the
same login and `lifetime` until half that lifetime (one hour by default) is over: a new signature would be a new
URL, and the browser would download every picture again on each listing. Put the content's
version in the query, so a change is a new URL.

A signed URL expires while a page stays open. With `requires_auth = False` on the view,
`@handler` checks the login itself, and answers an expired signature with 403, as Home
Assistant's image view does, instead of the 401 that counts as a failed login; a wrong
Authorization header is still a 401.

## Devices with a token

A device outside Home Assistant (an e-paper frame, ESPHome) fetches a picture without a login
of its own. The view takes a token, the way Home Assistant's image entities hand theirs out:

```python
class FrameView(View):
    url = f"/api/{DOMAIN}/frame/{{entity_id}}"
    name = f"api:{DOMAIN}:frame"
    requires_auth = False

    @handler(tokens=lambda request: tokens_of(request.match_info["entity_id"]))
    async def get(self, request, data, entity_id): ...
```

`tokens` returns the tokens that open this request (`?token=`), or None when what it names is
not there. A logged-in request opens it too; a missing or old token is a 403, and so is a
request for something that is not there (404 when logged in): never a 401, which Home Assistant
would count as a failed login, unless the request sent an `Authorization` header that failed.
`tokens=` does not go with `access=` (a token has no user, so no grant could let it in: the
decorator raises `ValueError`); check what a token opens in `tokens=` itself. Keep the token out
of logs: it is in the URL. **A kit test fails** for a view with `requires_auth = False` whose methods do not go
through `@handler`.

## Files and caching

```python
return file_response(path, name="report.pdf")              # download (attachment)
return file_response(path, download=False)                  # shown in the browser
```

`file_response` sends the file as it is, with Range requests (206: video, the start of a text
file), ETag and Last-Modified from aiohttp, and a `Content-Disposition` that keeps any name
(`filename*=UTF-8''...`). `cached(request, etag, max_age=..., private=True)` gives a generated
response its ETag and Cache-Control and raises 304 when the browser already has it; with
`max_age=0` the browser asks every time and mostly gets a 304.

## Uploads

```python
@handler(access=FOLDER_CHANGE)
async def post(self, request, data):
    folder = await store.async_upload_folder(...)              # the integration's path checks
    got = await receive_file(request, "file", folder, max_bytes=200 * 1024 * 1024)
    await hass.async_add_executor_job(os.replace, got.path, folder / safe_name(got.filename))
```

`receive_file` streams the multipart part into a hidden temporary file in the target folder
(same file system: the integration moves it in place), up to `max_bytes` (413 beyond, also
before reading when Content-Length says so), and removes it when anything fails.
`got.filename` is what the browser sent: never a path as it is. A view's `max_body_size` only
limits `request.post()` and `request.json()`, not a stream.

## What stays in the integration

Which files a request may name (resolving paths inside its own folder, refusing `..` and
links), the names uploads get, what a device token opens, and what to log.

## Testing

```python
async def test_picture(hass, setup_entry, hass_client, hass_client_no_auth,
                       hass_read_only_access_token):
    client = await hass_client()                               # an admin
    assert (await client.get("/api/my/picture?id=1")).status == 200
    user = await hass_client(hass_read_only_access_token)      # no grant: 403, no failed login
    assert (await user.get("/api/my/picture?id=1")).status == 403
    anonymous = await hass_client_no_auth()                    # no login: 401
    assert (await anonymous.get("/api/my/picture?id=1")).status == 401
```

A signed URL needs no header (`hass_client_no_auth()`), and `freezer.tick(...)` past its
lifetime makes it expire; `If-None-Match` gets a 304, `Range` a 206, and an upload over the
limit a 413 with no temporary file left. The kit's own tests ([tests/kit/test_http.py][]) show
each.

<!-- agents -->
- HTTP views only for what WebSocket cannot carry (files, pictures for `<img>`, uploads,
  devices); everything else is a WebSocket command.
- `_kit/http.py` (`http` feature): views subclass `View` (`url`, `name = "api:<domain>:<what>"`)
  and decorate each method with `@handler(schema, admin=..., access=Need(...))` (query
  validated, 400; refusals 403, never 401: Home Assistant counts a 401 as a failed login);
  `async_register_views(hass, ...)` once in `async_setup`; `http` in the manifest's
  dependencies.
- Raise `ServiceValidationError` (400), `NotFound` (404) or `HomeAssistantError` (500) with a
  translation key: the answer is JSON `{message, code, placeholders}`; `HttpError(status, msg)`
  for the rest.
- `<img>` and downloads get `signed_url(hass, path)` from a WebSocket command (reused for half its
  lifetime; the content's version in the query). `requires_auth = False` only with `@handler`
  on every method (a kit test checks it); devices: `@handler(tokens=lambda request: ...)`.
- `file_response(path, name=...)`, `cached(request, etag, max_age=...)`,
  `receive_file(request, field, folder, max_bytes=...)` (then move or delete `.path`). Path
  checks stay in the integration.
<!-- /agents -->
