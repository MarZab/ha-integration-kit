---
feature: connection
title: Polling
---

# Polling

Source: [_kit/coordinator.py][] · tests: [tests/kit/test_coordinator.py][] · feature `connection`

An integration that asks a device or service for its state every few minutes uses Home
Assistant's `DataUpdateCoordinator`. The kit's `KitCoordinator` is that coordinator with what Home
Assistant leaves to each integration: it tries again sooner after a failure, and it can keep to
a quota of requests.

!!! when "When to use it"
    **Use it** when the integration polls: a cloud API, a device on the network.

    **Not for** a device that pushes its changes: subscribe to it and call
    `async_set_updated_data`.

## A coordinator

```python
class ExampleCoordinator(KitCoordinator[dict[str, Any]]):
    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, api: Api) -> None:
        super().__init__(hass, entry, name=DOMAIN, update_interval=timedelta(minutes=5))
        self.api = api

    async def _async_update_data(self) -> dict[str, Any]:
        try:
            return await self.api.async_status()
        except InvalidAuth as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except CannotConnect as err:
            raise UpdateFailed(str(err)) from err
```

`async_setup_entry` runs `await coordinator.async_config_entry_first_refresh()`: when it fails,
Home Assistant retries the setup later. Entities extend `CoordinatorEntity` and are unavailable
while polling fails.

| When an update | What happens | Whose |
|---|---|---|
| fails | the next try comes after 30 s, then 1, 2, 4 minutes ..., at most `Backoff.longest` (an hour), and never later than the next normal update | the kit's |
| fails with `UpdateFailed(retry_after=seconds)` | the next try comes then | Home Assistant's |
| fails with `ConfigEntryAuthFailed` | no retry; Home Assistant asks for a new token ([reauth](connection.md)) | Home Assistant's |
| fails again and again | logged once when the outage starts and once when it ends | Home Assistant's |
| succeeds | back to the normal interval | the kit's |

A coordinator without an interval, refreshed by the integration itself (a daily job), also
tries again after a failure. `backoff=None` turns the retries off; `Backoff(first=..., factor=...,
longest=..., jitter=...)` changes them. The jitter (a tenth by default) keeps many installations
from retrying at the same moment.

## A quota

A service that allows a number of requests per day takes a quota:

```python
coordinator = ExampleCoordinator(..., quota=Quota(calls=100, per=timedelta(days=1)))
```

Each update counts one call. A day starts at midnight UTC, an hour on the hour. When the calls
are used up, polling waits for the next window: the entities keep their last values, and the
log says so once per window. The count is kept in `.storage/<domain>.<entry id>.quota` across
restarts; name it in `async_remove_entry` with `quota_store_key(DOMAIN, entry.entry_id)`.
`coordinator.quota_left` says how many are left, for diagnostics.

## Trying it

Tests move the clock with `freezer.tick(...)` and `async_fire_time_changed(hass)`. A new
component's `tests/test_init.py` makes the service fail, checks that the sensor is unavailable,
and that it is back a minute later, before the next normal update.

<!-- agents -->
- `_kit/coordinator.py` (`connection` feature): `KitCoordinator[T]` is `DataUpdateCoordinator` for
  one config entry, with `Backoff` and an optional `Quota`.
- After a failure it retries sooner (30 s doubling up to an hour), never later than the normal
  update; `UpdateFailed(retry_after=...)` sets the wait itself.
- No backoff while the entry sets up (Home Assistant retries the setup), nor after
  `ConfigEntryAuthFailed` or `ConfigEntryError`.
- A quota counts the coordinator's refreshes only, not calls the integration makes itself (an
  action, the config flow).
- A spent quota pauses polling until the next window (a day starts at midnight UTC); the entities
  keep their values.
- Remove the quota's file in `async_remove_entry`: its key is `quota_store_key(domain, entry_id)`.
<!-- /agents -->
