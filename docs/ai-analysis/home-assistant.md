# Home Assistant and libraries (analysis 2026-11-30, refreshed 2026-12-08)

## Home Assistant core

- Current release 2026.12.1, Python >= 3.14.2. Test harness for custom integrations: `pytest-homeassistant-custom-component` 0.13.375, which pins `homeassistant==2026.10.4`; no release for 2026.12 yet, so a full suite on 2026.12 is not possible (checked 2026-12-08 on PyPI).
- `connectivity` values are listed in `homeassistant/generated/integration_connectivity.json` (`modbus` is valid). From HA 2027.1 an integration may define `ISSUE_KEYS_TO_REDACT` in `diagnostics.py` for repair issues; the integration has no repair issues.
- Custom integration layout: `custom_components/<domain>/` with `manifest.json` (`domain`, `name`, `version`, `requirements`, `codeowners`, `config_flow`, `iot_class`, `documentation`, `issue_tracker`, optionally `"connectivity": ["modbus"]`, checked by hassfest `integration_connectivity.py`), `__init__.py` (`async_setup_entry`/`async_unload_entry`, `entry.runtime_data`), `config_flow.py` (config + options flow), `coordinator.py` (`DataUpdateCoordinator`), platform modules, `strings.json`/`translations/`. Distribution via HACS (`hacs.json`).
- Requirements from `manifest.json` are pip-installed by HA; git URLs pinned to a SHA work (`pkg@git+https://...@<sha>`). They must be compatible with the versions HA core pins.
- Blocking I/O in the event loop is detected and reported; file/profile reads go through `hass.async_add_executor_job`.

## Modbus in HA

- The core Modbus integration pins `pymodbus==3.13.1`, `modbus-connection[tmodbus]==4.12.8`, `tmodbus==1.1.0`.
- Shared connections: `homeassistant/components/modbus/connection.py` with `async_get_unit(hass, entry, params, unit_id)` and `async_get_temporary_unit(...)` (for config flows). genesis-wp accepts such a `unit`; genesis-wp-ha does not use it yet.

## Libraries

| Library | Version (latest) | License | Used by |
|---|---|---|---|
| `modbus-connection` | 4.12.8 (extras `pymodbus`, `tmodbus`) | Apache-2.0 | genesis-wp, `ulrichwi/genesis-wp` `main` |
| `pymodbus` | 3.16.2 (HA pins 3.13.1) | BSD-3 | modbus-connection backend, genesis-wp emulator |
| `pyModbusTCP` | 0.3.1 (we pin 0.1.10) | MIT | CJNE/pythermiagenesis, `ulrichwi/genesis-wp` `master` |

- modbus-connection ships a pytest plugin with fixture `mock_modbus_unit` (`load_raw`, `on_write`, `read_events`, `fail_read`).

## Entities relevant for writes (planned HA part in thermiagenesis)

- `ClimateEntityFeature.TARGET_TEMPERATURE` (+ `TARGET_TEMPERATURE_RANGE`, `TURN_ON/OFF`) for the room set point.
- `WaterHeaterEntityFeature.TARGET_TEMPERATURE`/`OPERATION_MODE` or two `number` entities (`NumberMode.BOX`/`SLIDER`) for hot water start/stop temperatures.
- `homeassistant.helpers.debounce.Debouncer` to send only the final value.
- `Context.user_id` alone does **not** prove a direct UI action: scripts can preserve their caller's context and pass it to service calls (`homeassistant/helpers/script.py`, release 2026.11.3, lines 468 and 1095). The integration must validate the origin at the service boundary and reject ambiguous or automatic calls; do not treat a non-null user id as an automation block.
- Opt-in: config/options flow step with liability notice and per-parameter checkboxes; map to the library's `read_only=False` and `writable_registers`.
