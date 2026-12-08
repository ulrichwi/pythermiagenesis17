# Related repositories (analysis 2026-11-30)

## Lineage

```
Libraries                                    Home Assistant integrations
CJNE/pythermiagenesis (2020, pyModbusTCP)    CJNE/thermiagenesis (domain thermiagenesis)
  └─ ulrichwi/genesis-wp                       └─ ulrichwi/genesis-wp-ha   ── main = merge of genesis-wp-ha
     (formerly pythermiagenesis17)                (formerly thermiagenesis; master: old CJNE-based state)
       ├─ master: pythermiagenesis 0.3.0
       └─ main: merge of genesis-wp + write guard
  └─ david-aggeler/genesis-wp (fork of 37271c3) └─ david-aggeler/genesis-wp-ha (fork of thermiagenesis)
```

## CJNE/pythermiagenesis

- Original library (Johan Isacsson), module `pythermiagenesis`, `pyModbusTCP`, synchronous reads in `async` wrappers. Models `mega`, `inverter`. Active again: 0.1.10 "Fix Modbus reliability" (#12, `tests/test_reliability.py`).
- Common base with `ulrichwi/genesis-wp` `master`: `830138c`; CJNE has 6 own commits since, we 17.
- Since 2026-11-30 (`25871d3` to `74400ad`, 0.1.12): passive cooling status 8 (#15), pool temperature scale 100 (#13), write validation before connecting and decimal-exact scaling (#18, #19), multiword widths when batching (#16), register-type filter (#17), release automation. Our library already has the first three in stricter form (`_holding_payload` requires exact values within range; register 119/120 scale 100 with not-fitted sentinel); #16 and #17 target the pyModbusTCP read planner that we replaced, with no defect shown for the WPE-I.

## ulrichwi/genesis-wp (formerly ulrichwi/pythermiagenesis17)

- `master` (`37271c3`): module `pythermiagenesis`, distribution `pythermiagenesis17` on PyPI (workflow `python-publish.yml`), `pyModbusTCP==0.1.10`, Thermia protocol up to V17.1, models `mega`, `inverter`, `calibra_rxt`, `stiebel_wpe_i_07_1`, `MODEL_ALIASES`, write API `async_set` without guard. PRs #1-#4 merged, no issues.
- `main` (GitHub default since 2026-12-06): merge of `david-aggeler/genesis-wp` plus the opt-in write guard and WPE-I user-setting bounds; see `merge-genesis-wp.md`. First own release `v0.5.0` (tag on `95c095e`, issues #18 and #20). No PyPI publishing.

## david-aggeler/genesis-wp

- Fork of `ulrichwi/genesis-wp` `master` (then named pythermiagenesis17) at exactly `37271c3`; 188 own commits; `main` `05c8661` VERSION 0.4.2.
- Module `genesis_wp`, distribution `genesis-wp`, Python >= 3.12, runtime dependency `modbus-connection[pymodbus]>=4.12.3,<5`; extra `[emulator]` (pymodbus >= 3.13.1). Version = `VERSION` + commit count. No PyPI, no GitHub workflows.
- Features: fully async client on modbus-connection (injectable `unit` so HA can share a connection), read plan with chunk isolation, sentinels → `None`, enum labels, units/value kinds, groups/categories, plant capabilities (detected and overridable), derived flows and HC2 return, SG Ready labels, host redaction in logs, emulator (`genesis-wp-emulator`) with firmware profiles 6.0.6/17.2.40 and 6.1.5/17.3.145 and a control channel, probe-to-profile converter.
- Writes: `read_only=True` default; `read_only=False` enables `async_set` with checks (enum table, scale, range, `valid_when`). Exceptions `GenesisReadOnlyError`, `GenesisNotWritableError`, `GenesisInvalidWriteError`. No per-register enablement, no rate limit.
- Conventions: `CLAUDE.md` (symlink `AGENTS.md`) is openbrain-specific (records `DHF-REQ`/`DHF-TEST`); test classes in `tests/conftest.py` (`TEST_CLASSES`: plant_read, fixture, writes, dynamics, emulator, emulator_control, unit), loopback-only network guard, gates `scripts/check_complexity.py` (<= 15) and `scripts/check_coverage.py` (>= 90 %), `pytest.ini` `asyncio_mode=auto`.
- `LICENSE`: MIT with Johan Isacsson 2020, Ulrich Wirleitner 2026, David Aggeler 2026. README "Lineage and license" credits pythermiagenesis17 and CJNE.

## CJNE/thermiagenesis

- HA integration, domain `thermiagenesis`, requirement `pythermiagenesis==0.1.10`, coordinator-based. Active (`4359b6e`, 0.1.2, requires library 0.1.12). Since 2026-11-30: gear-limit numbers follow the reported number of gears (`ATTR_MAX_VALUE_REGISTER`), release workflow, dependency bumps. No `diagnostics.py`.
- Has write entities `climate.py`, `number.py`, `switch.py` via `coordinator.async_write`, without any opt-in or rate limit — useful as UI reference, not as safety model.

## david-aggeler/genesis-wp-ha

- HA integration, domain `genesis_wp`, `main` `e6bd084` (v0.4.2, 403 commits). Platforms `sensor`, `binary_sensor` only; client `read_only=True`.
- `manifest.json` pins `genesis-wp[emulator]@git+https://github.com/david-aggeler/genesis-wp@05c86610ffa1a452baba97e45a52cc728d9f7277`. HACS (`homeassistant` 2026.10.0), frontend panel and cards, config flow with capability overrides.

## ulrichwi/genesis-wp-ha (formerly ulrichwi/thermiagenesis)

- `main` = merge of genesis-wp-ha (PR #1, `fd6b04f`) + own commits (see `merge-thermiagenesis.md`). Domain `genesis_wp`, read-only by default with an explicit write opt-in; pins the library tag `v0.5.0` at `95c095e` (issue #12). First own HACS release `v0.5.0`, display name "Genesis WP (Stiebel WPE-I fork)"; same domain as David's integration, so only one of the two can be installed.
- Has `.github/copilot-instructions.md` and `.github/instructions/*` (source of this repo's rules).
- Pins the library tag `v0.5.0` (`95c095e`). `beta/0.5.2` (`8b53f3c`) adds PR #22 (DeviceInfo and climate API migration; smoke-tested on real HA Core 2026.12.0 with the loopback emulator, full suite on 2026.10 only).
- Heating circuit 3 (cooling circuit of the owner's plant) has no WPE-I registers in the library: the capability `heating_circuit_3` exists, its gated register set for the model is empty. Do not rename HC2 data; see issue #20.
