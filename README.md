# genesis-wp

A Python library and device emulator for heat pumps on the Thermia **Genesis** controller platform, over Modbus TCP: Thermia Diplomat Inverter, Mega and Calibra RXT, and the Stiebel Eltron WPE-I 07.1 Plus (internal WPM-G controller). Install it as `genesis-wp` and import it as `genesis_wp`.

> **Pre-1.0: the current version is in `VERSION` and on the [releases page](https://github.com/ulrichwi/genesis-wp/releases).** Modbus I/O is async on Home Assistant's [`modbus-connection`](https://github.com/home-assistant-libs/modbus-connection), and the client is **read-only by default**.

> **This is the `ulrichwi/genesis-wp` fork (formerly `ulrichwi/pythermiagenesis17`). Almost all of this library is the work of [@david-aggeler](https://github.com/david-aggeler) (David Aggeler), built on the original [CJNE/pythermiagenesis](https://github.com/CJNE/pythermiagenesis) by [@CJNE](https://github.com/CJNE) (Johan Isacsson).** Its `main` branch carries [david-aggeler/genesis-wp](https://github.com/david-aggeler/genesis-wp) unchanged, plus an opt-in [write guard](#write-access-at-your-own-risk-ulrichwi-fork) for deliberate, manual changes of selected settings, with the Stiebel Eltron WPE-I 07.1 setting limits. The pre-merge library (module `pythermiagenesis`, PyPI `pythermiagenesis17` 0.3.0) remains on the `master` branch. Install this branch with `pip install "git+https://github.com/ulrichwi/genesis-wp@main"`.
>
> Not affiliated with or endorsed by Stiebel Eltron or Thermia; product names only describe compatibility.
### Partial reads

An update reads registers in chunks of up to 16 per request. If the heat pump refuses one chunk (a Modbus exception response), only that chunk's registers are missing from the result; they are listed in `client.unread` and never kept from an earlier update. A lost connection or a timeout still fails the whole update with `ThermiaConnectionError`.

### Sensors that are not fitted

The Stiebel WPE-I reports an unwired sensor with a fixed raw value (20000 at scale 100, 2000 for the room sensor at scale 10), which would otherwise decode as 200.0 °C. For registers where the Stiebel documentation declares this value, the library reports `None` instead. Declarations are per model (`KEY_NOT_FITTED` in `genesis_wp/const.py`); other models keep reporting the number, because Thermia's documents declare no such value.

A register the documentation declares valid only while another register selects it reports `None` unless that selector is in the same update and reads the documented value. On the WPE-I this is the building-management outdoor temperature (holding 118), valid only while holding 117 is 1; with the PT1000 sensor selected it is `None` instead of a stale 200.0 °C. Declarations are per model (`KEY_VALID_WHEN` in `genesis_wp/const.py`).

### Register sources

Every register the WPE-I model reads declares where it comes from, per model (`KEY_SOURCE` in `genesis_wp/const.py`): `model_doc` when Stiebel's WPE-I Modbus document lists it, `platform_doc` when only Thermia's Genesis 17.1 platform document does, and `probe` when only a recorded read-only probe backs it (`KEY_SOURCE_REF` names the capture). A `platform_doc` register may not be supported by the WPE-I, for example the hot-gas recovery and external electricity meter groups. The library still reads and reports it, so a consumer can label it rather than hide it.

### Units and value kinds

Every register the WPE-I model reads also declares, per model, the unit of its scaled value (`KEY_UNIT`: one of `UNITS`, `°C`, `K`, `bar`, `%`, `W`, `kW`, `kWh`, `A`, `V`, `h`, `s`, `rpm`, or `None`) and its value kind (`KEY_KIND`: one of `KINDS`, such as `temperature`, `pressure`, `percent`, `power`, `energy`, `count` or `state`). The unit is the one its declared source gives for the address; `None` means the source states no physical unit, and is never a guess. A bit, a status word or an enumerated register is a `state`; other unitless registers are a `count` or a `state`. A consumer such as a Home Assistant integration maps unit and kind mechanically instead of keeping its own unit table. The single source correction is holding 63 (gear shift delay cooling), declared `s` where Thermia's document says `min`.

A register may also declare, per model, an English display name (`KEY_NAME`) translated from its source row, and for a Stiebel row the German row text (`KEY_NAME_DE`, `name_de`); the WPE-I declares them where the upstream identifier misleads, for example most of the `*mix_valve_1*` registers, which are heating circuit 2. The register identifiers stay unchanged. A temperature register may declare, per model, the terminal tag of its sensor (`KEY_SENSOR`, e.g. `'T31'`) and that sensor's location (`KEY_LOCATION`, one of `LOCATIONS`: buffer tank, system supply, heating circuit 2 supply, room, outdoor, hot water tank top or bottom); the WPE-I declares them on inputs 12, 13, 15, 16, 40, 41 and 121. The location is the role the Stiebel documents assign, not where a given installation placed the sensor.

### Groups and categories

Every register a model enables has a group (the vendor document section, for example `heating_circuit_2`, `brine_circuit`, `power_consumption_control`) and a category (the reference code printed on the register's document row, for example `cooling` for the HC2 cooling settings; registers without a Genesis 17 document row take their group's category). Read them with `register_group(name)` and `register_category(name)`; an alarm also names the group it concerns, `register_concerns(name)`. The tables are in `genesis_wp/groups.py`. `register_role(name)` returns `measurement`, `setting` (holding registers and coils) or `alarm`. For Home Assistant the intended mapping is one sub-device per category, linked to the heat pump's main device, with the role as entity category: measurement → none, alarm → diagnostic, setting → diagnostic (or none) while it is a read-only sensor, and config only once it is a writable entity (Home Assistant refuses config on sensor and binary_sensor).

### Plant capabilities

The controller has no "installed modules" register. After each update, `client.capabilities` maps each module the model has registers for (`hot_water`, `heating_circuit_2`, `buffer_tank`, `pool`, `active_cooling`, `passive_cooling`, `hot_gas_recovery`, `room_sensor`, `internal_heater` (the electric emergency/auxiliary heater, built into every WPE-I), `external_heater` (enable coil 5), `electric_meter`, `smart_grid`, `ksm`, `heating_circuit_3`/`_4`, `cooling`, which is present when active or passive cooling is present and gates the whole cooling category, and `additional_heater`, present when either heater is and gating exactly their registers) to a `Capability` with a `state` (installed: `present`, `absent` or `unknown`), `enabled` (switched on: the module's enable coil, `None` where there is none), the `evidence` that decided it, the evidence `rule` (`built_in` and `any_of` capabilities are not the owner's to choose) and the registers it `gates`. Installed and switched on are separate: a module whose enable coil is off is switched off, not missing. Detection uses only values the update read: "not fitted" sensors (decide installed or missing), an enable coil that is on, a running signal seen earlier (passive cooling), electric-meter phase voltages (all 0 = no meter), and for `smart_grid` the SG Ready input DI22 or mode register, unknown until one is seen non-zero. A switched-off module without such evidence, such as passive cooling in winter, is `unknown`. `client.capability_state(name)` also answers for modules the model lacks (absent). Override a detection with `capability_overrides={"pool": "present"}` or `client.override_capability(name, state)`. A running signal or smart-grid signal seen once keeps its module present for the client's lifetime; to carry that across restarts, persist `client.capabilities_seen` (a frozenset) after each update and pass it back as `capabilities_seen=` to the next client. A seeded name decides exactly like one seen in this client and is not an override; names whose rule has nothing to be seen are rejected. The rules are in `genesis_wp/capabilities.py`.

### SG Ready labels

`client.data` keeps raw values. For enumerated registers with documented values, `client.labels[name]` is an `EnumValue(raw, label)`: the SG Ready mode (holding 124: `normal`, `load_up`, `utility_block`, `maximum`) and the smart-grid state (input 82: `utility_block`, `normal`, `comfort`, `maximum`). On the WPE-I also the operational mode (holding 0: `off`, `standby`, `on_auto`), the outdoor temperature source (holding 117: `sensor`, `bms`), the heating circuit 2 mode (holding 298: `heat`, `cool`, `auto`), the immersion heater enable (holding 321: `disabled`, `internal`) and the KSM fan test status (input 413: `no_test_recorded`, `not_initialized`, `running`, `passed`, `failed`). A value without a documented label has `label=None` and is logged, never mapped to a neighbor.

The demand registers (inputs 1, 55, 56, 62-66) decode to strings such as `Heat` or `No demand`. On the Genesis 17 models (WPE-I, Calibra RXT) they follow the documents' value table, including `Passive cooling` (8) and `OFF` (100), and carry a `client.labels` entry; an undocumented value is reported as its raw number. Legacy models keep the upstream decoding.

### Derived flows

No register reports a flow. `genesis_wp.derived` estimates the condenser loop and the brine loop from update dicts by an energy balance over a sliding window: flow [L/min] = 60 × Σ P·dt / (ρ · cp · Σ ΔT·dt). The condenser loop uses heat output (input 157) over condenser out − in with water (cp 4.18 kJ/(kg·K), ρ 1.00 kg/L); the brine loop uses heat output − electric power (input 158) over brine in − out with 25 % ethylene glycol (cp 3.80, ρ 1.04, per the WPE-I installation manual section 7.7.3). The estimator does no Modbus I/O; you feed it and keep it:

```python
from genesis_wp.derived import BRINE, CONDENSER, FlowEstimator

condenser = FlowEstimator(CONDENSER)  # fluid=, window_s=300, min_delta_t=2.0, max_flow=60.0, max_gap_s=120, calibration=None
estimate = condenser.add(time.monotonic(), await thermia.async_update())
estimate.value, estimate.source  # L/min or None; "calculated", "pump_speed" or "unknown"
```

Use a monotonic clock: a timestamp earlier than the previous one restarts the window, a repeated one is dropped. A value is `calculated` once the window covers `window_s` of uninterrupted running with a mean ΔT of at least `min_delta_t`. Uninterrupted means every sample has the compressor running, a loop heat above 0 and a ΔT above 0, with no more than `max_gap_s` between samples; anything else restarts the window. `max_gap_s` must be shorter than `window_s`, else the constructor raises `ValueError`. Each window calibrates a flow per pump percent (the window's flow over its mean pump speed), unless that factor × 100 % exceeds `max_flow`, in which case the window is skipped; without one, a calibrated estimator reports factor × pump speed (`pump_speed`), otherwise `None` (`unknown`). To skip relearning after a restart, persist `estimator.calibration` and pass it back as `calibration=`: the seeded estimator reports `pump_speed` at once and its first window blends into the seed; a seed that is not finite, not positive or whose value at 100 % exceeds `max_flow` raises `ValueError`. A value that is not finite or lies outside 0 … `max_flow` is never reported, and bad data never raises. Assumptions: the brine fill is not documented, so its fluid is a parameter; input 157 is probably computed by the controller from its own flow sensor, so the condenser estimate largely mirrors that sensor. The flows of the room loop (heating circuit 2) and into the buffer cannot be derived: there is no room return sensor. The room loop's return temperature can be estimated (next section). With dynamics on, the emulator serves the inlet temperatures (inputs 8 and 10) from a configured flow per pump percent (`heating.CONDENSER_FLOW_PER_PERCENT`, `heating.BRINE_FLOW_PER_PERCENT`).

### Derived heating circuit 2 return temperature

No sensor measures the heating circuit 2 return. `HeatingCircuit2ReturnEstimator` estimates it from a buffer energy balance over a sliding window. The room loop gets the condenser heat minus what the buffer stores:

```
Q_hc2 [kW] = Q_condenser − V · ρ · cp · d mean(T31, T33)/dt
T_return   = mean T32 − Q_hc2 / (flow / 60 · ρ · cp)
```

The balance only holds for a plant where every bit of condenser heat goes into the buffer or to heating circuit 2: no hot water and no other consumer. The buffer volume [L] and the circuit flow [L/min] are this plant's constants. No register reports them, so they have no defaults:

```python
from genesis_wp.derived import CONDENSER, FlowEstimator, HeatingCircuit2ReturnEstimator

condenser = FlowEstimator(CONDENSER)
hc2 = HeatingCircuit2ReturnEstimator(300.0, 18.3)  # fluid=WATER, window_s=1800, edge_s=180, max_gap_s=120
data = await thermia.async_update()
now = time.monotonic()
estimate = hc2.add(now, data, condenser.add(now, data).value)
estimate.value, estimate.heat  # °C and kW, or None and None
```

- **Condenser heat:** condenser flow × ρ · cp × (T9 − T8) while discrete input 199 (compressor control signal) is on, and 0 while it is off. Each interval is weighted by its time.
- **Buffer slope:** the change of mean(T31, T33) between the means of the window's first and last `edge_s`.
- **T32:** the time-weighted window mean.
- **Window restart:** one sample restarts the window if any of these hold:
  - discrete input 209 (circuit 2 pump signal) is off;
  - coil 33 (passive cooling enabled) or discrete input 245 (passive cooling active) is on;
  - any of those signals is unknown;
  - T31, T33 or T32 is missing;
  - the compressor is running and T8, T9 or the condenser flow is missing.

  So do a gap above `max_gap_s` and a clock step back.
- **No value:** until `window_s` is covered, and whenever the result is not finite or Q_hc2 is negative, the estimate is `None`.
- **Errors:** bad data never raises. Invalid constructor arguments raise `ValueError`.
- **Accuracy:** the result is only as good as the circuit flow you configure.

#### Mixer leg flows

No register reports the mixing valve's position (input 43 is a control output, not the position). The mixing energy balance gives the hot share anyway, so each estimate also carries the flows of the mixer legs in L/min:

| Field | Leg | Formula |
|---|---|---|
| `hot_port_flow` | T-piece → TR9 port B → mixing valve | 60 · Q_hc2 / (ρ · cp · (mean T33 − T_return)) |
| `bypass_flow` | circuit return → mixing valve | circuit flow − hot port |
| `buffer_return_flow` | circuit return → buffer | hot port |
| `heat_pump_return_flow` | buffer bottom → heat pump | condenser flow |
| `either_way_flow` | T-piece ↔ buffer top | condenser flow − hot port; positive into the buffer, negative out of it |

- **T33:** it stands for the hot inlet temperature. It sits at the T-piece, so while the compressor runs it is the mixed value of condenser output and buffer top water.
- **Condenser flow:** the value passed to `add`. With the compressor off it is still used when known (buffer circulation). It counts as 0 only while discrete input 210 (condenser pump) is off.
- **Fail closed per leg:** the hot port, bypass, buffer return and either-way flows are `None` in three cases, and a DEBUG line names the reason:
  - the return estimate is `None`;
  - mean T33 − T_return is below `min_mixer_delta_t` (default 2 K);
  - the hot-port flow falls outside 0 … circuit flow.
- **Accuracy:** the legs inherit every uncertainty of the return estimate and scale with the configured circuit flow.

### Read-only by default

A client refuses every write (`async_set`) with `GenesisReadOnlyError` before anything is sent to the heat pump. To write, construct it with `read_only=False`; the setting cannot be changed afterwards.

Before connecting, a write-enabled client refuses with `GenesisInvalidWriteError` a register name that is unknown or not defined for its model, a coil value other than 0, 1, `True` or `False`, and a holding value that is not a finite number, is not exact at the register scale, or scales outside the 16-bit range of its datatype. It also refuses a holding value whose scaled value is not in the register's declared enum table for its model (for example `holding_operational_mode`), and a write to a register with a declared valid-when condition unless the client's last read shows the selector at its required raw value: `holding_outdoor_temperature_sensor` is written only after a read in which `holding_outdoor_temperature_source` reads 1. A selector that was never read, or that the last (partial) read did not include, counts as unknown and the write is refused, so read the selector before writing the register that depends on it. An accepted holding value is sent as the rounded scaled integer (1.15 at scale 100 is sent as 115). With the opt-in write guard enabled, WPE-I user settings are also subject to the per-register limits below; without the guard, only the base register checks described here apply.

```python
thermia = ThermiaGenesis(host, kind="stiebel_wpe_i_07_1", read_only=False)
await thermia.async_set("holding_comfort_wheel_setting", 21.0)
```

The heat pump serves Modbus TCP directly. Set BMC to Modbus TCP on your heat pump (Thermia), or connect to the display unit's Ethernet port (Stiebel WPE-I).

### Write access at your own risk (ulrichwi fork)

> **⚠️ Warning — no warranty, no liability.** Writing to a heat pump changes the behavior of a real heating plant. A wrong value can switch off heating or hot water, damage the compressor, the borehole or the building, and repeated writes wear out the controller's non-volatile (flash) memory. You enable writes at your own risk and are solely responsible for any damage. The software is provided "as is", without warranty of any kind and without any liability of its authors (see `LICENSE`). Check every value against the manufacturer's documentation before writing it.

Writes need two deliberate steps, and both are off by default:

1. **Global opt-in:** construct the client with `read_only=False`.
2. **Per-register opt-in:** list the registers that may be written in `writable_registers`. Any other register is refused with `GenesisWriteNotEnabledError` (a `GenesisReadOnlyError`) before a connection is made.

`genesis_wp.write_guard.RECOMMENDED_WRITABLE_REGISTERS` names the settings a user typically changes by hand. For the Stiebel Eltron WPE-I these are the room set point (`holding_comfort_wheel_setting`, holding 5) and the hot water start and stop temperatures (`holding_start_temperature_tap_water` / `holding_stop_temperature_tap_water`, holding 22 and 23), all listed in Stiebel's WPE-I Modbus document. Nothing is enabled until you pass it.

With `writable_registers` the client also protects the flash memory against automatic or repeated writes, using `WritePolicy`. A custom `write_policy` requires an explicit `writable_registers` allowlist:

| Field | Default | Effect |
|---|---|---|
| `skip_unchanged` | `True` | A write whose value the last read shows, or that was just written without a read since, is dropped and not sent. |
| `min_interval_s` | `60` | Shortest time between two writes of the same register; a faster write raises `GenesisWriteLimitError`. |
| `max_writes_per_day` | `24` | Writes of the client in any rolling 24 hours, over all registers; one more raises `GenesisWriteLimitError`. |

These are the library defaults for a client constructed without `write_policy`. A consumer can pass its own policy: the Home Assistant integration [ulrichwi/genesis-wp-ha](https://github.com/ulrichwi/genesis-wp-ha) uses `min_interval_s=1` and `max_writes_per_day=100`, because its users change one setting at a time by hand and each write is debounced.

`skip_unchanged` must be a boolean. After an attempted write fails, the older read is no longer evidence that the device still holds that value: only a new read or a confirmed write can enable skipping again. If a replacement client uses a stricter daily policy than the shared history already consumed, `writes_remaining` is zero and further writes are refused.

While the guard is on, the values of these settings are also limited for the Stiebel Eltron WPE-I 07.1 Plus (`genesis_wp.setting_limits.SETTING_LIMITS`; source: the manufacturer's app, as recorded by the plant owner). A value outside them raises `GenesisWriteRangeError` (a `GenesisInvalidWriteError`) before anything is sent:

| Setting | Register | Range | Step |
|---|---|---|---|
| Room set point | `holding_comfort_wheel_setting` | 10–30 °C | 0.5 K |
| Hot water start temperature | `holding_start_temperature_tap_water` | from 25 °C, at least 5 K below the stop temperature | 0.5 K |
| Hot water stop temperature | `holding_stop_temperature_tap_water` | up to 65 °C (from 30 °C), at least 5 K above the start temperature | 0.5 K |

The 5 K gap needs the other temperature from the last read, or from a confirmed write since; while it is unknown, for example before the first read or after a failed write, the write is refused. `setting_bounds(model, register, partner_value)` returns the range for a consumer's input field.

```python
from genesis_wp import ThermiaGenesis, WritePolicy
from genesis_wp.write_guard import RECOMMENDED_WRITABLE_REGISTERS

thermia = ThermiaGenesis(
    host, kind="stiebel_wpe_i_07_1", read_only=False,
    writable_registers=RECOMMENDED_WRITABLE_REGISTERS["stiebel_wpe_i_07_1"],
    write_policy=WritePolicy(min_interval_s=300, max_writes_per_day=12),  # optional, stricter
)
await thermia.async_update()  # lets the guard see the current values
await thermia.async_set("holding_start_temperature_tap_water", 45.0)
thermia.writes_remaining  # writes left in the current 24 hours
```

All upstream checks (value, scale, range, enum, valid-when) still apply. A write is counted when it is sent, even if the device then fails it; only a write the device acknowledged is taken as the value it holds, and it stays newer than the last read until the next read. The counters live in memory only. A consumer that replaces its client, for example on a Home Assistant config-entry reload, passes `write_history=old_client.write_history` to the new client so the limits keep counting; a process restart resets them. The library cannot tell a user from an automation: a consumer such as a Home Assistant integration must itself send only explicit user actions, debounced to the final value, and never write from a polling loop or an automation. Without `writable_registers` and `write_policy` the client behaves exactly like upstream genesis-wp.

### Lineage and license

David's genesis-wp started as a fork of the earlier `ulrichwi/pythermiagenesis17` library (Genesis 17.1 and the Stiebel WPE-I model), which was itself a fork of [CJNE/pythermiagenesis](https://github.com/CJNE/pythermiagenesis). Thanks to both authors. Both upstream libraries install the module `pythermiagenesis`; genesis-wp uses its own module name, so it can be installed next to either of them, for example in a Home Assistant environment. MIT licensed, like its sources (see `LICENSE`).

In `ulrichwi/genesis-wp` (formerly `ulrichwi/pythermiagenesis17`), this library is the work of [@david-aggeler](https://github.com/david-aggeler) (David Aggeler), merged unchanged from [david-aggeler/genesis-wp](https://github.com/david-aggeler/genesis-wp): the async client, read-only default, register metadata, capabilities, derived values, emulator and test suite. The repository is maintained by [@ulrichwi](https://github.com/ulrichwi) (Ulrich Wirleitner), who added Genesis 17.1 and the Stiebel WPE-I model before the fork, and the opt-in write guard with its setting limits after the merge (`genesis_wp/write_guard.py`, `genesis_wp/setting_limits.py`). The original library is by [@CJNE](https://github.com/CJNE) (Johan Isacsson). The copyright notices of all three authors are kept in `LICENSE`.

## documentation
Supports Thermia Modbus protocol up to V17.1

Thermia Modbus TCP documentation: 
- V10:    [Modbus-protocol-for-Genesis-platform-V10.pdf](https://www.tcmadmin.thermia.se/docroot/dokumentbank/Modbus%20protocol%20for%20Genesis%20platform%2010.pdf)
- V17.1:  [Modbus-protocol-for-Genesis-platform-17.1-Calibra.pdf](https://www.geotherma.be/wp-content/uploads/2026/02/Modbus-protocol-for-Genesis-platform-17.1-Calibra.pdf)

Stiebel Eltron Modbus TCP documentation:
- V2025/11: [Stiebel Eltron Modbus_WPE-I_07.1-17.1_Plus_de.pdf](https://www.stiebel-eltron.at/toolbox/content/docs/anleitungen/bedienung/WPE_07.1_17.1_Plus_HW/372257-47978-0071_Modbus_WPE-I_07.1-17.1_Plus_de.pdf)

## notes

1. Be aware that some registers such for example "Compressor operating hours" will require a 32 bit read from two registers if the value is larger than 65535. This library does not handle this automatically, you will have to do this manually. This is explained in the manufacturer documentation.

## Models

- `mega`: Thermia Mega
- `inverter`: Thermia Diplomat Inverter
- `calibra_rxt`: Thermia Calibra RXT
- `stiebel_wpe_i_07_1`: Stiebel-Eltron WPE-I 07.1

Legacy `mega` and `inverter` identifiers remain unchanged.

```python
from genesis_wp import ThermiaGenesis

thermia = ThermiaGenesis("192.168.1.111", kind="calibra_rxt")   # opens its own connection
await thermia.async_update()
await thermia.close()
```

Inside Home Assistant, pass a unit from a shared `modbus-connection` connection instead of a host, so several integrations can use one link to the heat pump:

```python
thermia = ThermiaGenesis(unit=connection.for_unit(1), kind="stiebel_wpe_i_07_1")
```

The device host never appears in the library's log records or exception text. pymodbus writes the address into its own records (logger `pymodbus.logging`); while the client owns its connection, it replaces its host and the host's resolved addresses there with `<device>`. The caller owns an injected unit, so the caller registers that host:

```python
from genesis_wp import redact_transport_host

redaction = redact_transport_host(host)  # names or addresses; handle.add(...) for more
...
redaction.remove()
```

## Emulator

`genesis_wp.emulator` serves a captured heat pump over Modbus TCP, so you can develop and test without touching a real heating plant. Each firmware profile (`genesis_wp/emulator/profiles/`) holds the address ranges a real unit answered and the raw values read from it, captured by a read-only probe. Addresses outside those ranges get Modbus exception 2, like on the device.

```sh
pip install -e ".[emulator]"
genesis-wp-emulator --list-profiles
genesis-wp-emulator                                    # stiebel-wpe-i-07.1-plus-6.1.5 on 127.0.0.1:5020, unit 1
genesis-wp-emulator -i stiebel-wpe-i-07.1-plus-6.0.6@5021 -i stiebel-wpe-i-07.1-plus-6.1.5@5022
genesis-wp-emulator --dynamics --interval 5 -v         # drifting temperatures and compressor speed, log requests
genesis-wp-emulator --ignore-writes                    # record writes without applying them
```

In tests, use it in-process:

```python
from genesis_wp.emulator import Emulator, get_profile

async with Emulator(get_profile("stiebel-wpe-i-07.1-plus-6.1.5"), port=0) as emu:
    ...                     # connect to emu.host:emu.port, unit 1
    emu.inject_fault("input_registers", 8, 11)   # requests touching input 8-11 now fail
    emu.step()                                   # advance plant dynamics (dynamics=True)
    emu.requests, emu.writes                     # every request / every write received
```

Each profile names the library model of the device it was captured from, so a client can be paired with it without asking: `ThermiaGenesis(emu.host, port=emu.port, kind=emu.profile.model)`. A profile without a known `model` is rejected on load.

To test a state the probes did not capture, pass raw values by `(block, address)`, for example `Emulator(profile, port=0, overrides={("coils", 41): 1, ("holding_registers", 116): 350})`. An address outside the profile's ranges is served on its own; the profile file is not changed.

To present a plant with or without a module, switch library capabilities on or off: `--capability hot_water=on --capability heating_circuit_2=off` on the command line, or `Emulator(profile, port=0, capabilities={"hot_water": True})`. The emulator sets the module's enable coil and fitted or "not fitted" sensor values so the library's capability detection reports exactly the selection. Values the capture does not contain are synthetic and listed in `emu.profile.source["notes"]`. A selection the plant cannot present (an unknown name, a module the model has no registers for, switching off a built-in module (KSM, and the internal heater on the WPE-I), switching off `smart_grid`, whose all-zero signals read as unknown, or `external_heater`, whose enable coil off reads as unknown) is rejected; the CLI exits with status 2.

With dynamics on, the emulator also runs a heating model: the HC1 set point (input 18) and the HC2 set point (input 147) follow their seven curve points (holding 6-12, 109-115) over the outdoor temperature (input 13), linearly and clamped to the supply limits; T33, the buffer and T32 follow with a lag, and T32 never rises above T33, the supply line the mixer draws from. The compressor is stopped while its speed (input 5) and the condenser pump (input 39) are both 0, for example with `overrides={("input_registers", 5): 0, ("input_registers", 39): 0}`; then T33 holds and the buffer cools toward T32. Heat output (input 157) follows the compressor speed and electric power (input 158) the heat output and the lift (input 9 − input 11), with coefficients fitted to a 20 h series of a real WPE-I; both are 0 while stopped. The mixing-valve register (input 43) is the valve's control signal and is served as captured. Curve points written to the emulator take effect on the next step. A sensor served as not fitted, for example by a capability switched off, is never ticked. The emulator does not start or stop the compressor by itself. `--outdoor-temperature -5` (or `outdoor_temperature=-5.0`) holds the outdoor temperature instead of letting it drift.

The heating model also covers HC2's passive cooling, for testing a heat/cool switch against the emulator only (the real plant is never written). With coil 33 on and holding 298 at 1 (cool), or at 2 (auto) with the outdoor temperature at or above holding 303, HC2 cools toward holding 302: input 1 reports passive cooling and discrete input 245 turns on. A write-enabled test client changes these registers, and the emulator applies them on its next step.

Room set points shift the heating curves as the plant does, with or without dynamics (formal_review-3). Writing HC1's room set point (holding 5) moves holding 6-12 by 2 K per K. HC2's room set point has no register on the WPE-I, so the emulator offers it only through its API (`emu.set_room_set_point_hc2(22.5)`, `emu.room_set_point_hc2`) and `--room-set-point-hc2 22.5`; it moves holding 109-115 by 1 K per K. Both keep the plant's reference rule: the curve moves by (new − reference) rounded to whole kelvin, halves to even, and the reference follows only when the curve moved, so half steps add up. The rules are observations of firmware 6.1.5 in `genesis_wp/emulator/observations/`; a profile without them shifts nothing and rejects the HC2 call.

A climate profile is the typical outdoor temperature of a location: for each month (or week) of the year, the mean at every local hour of the day over the last 5 full years, from the hourly archive of the [Open-Meteo historical weather API](https://open-meteo.com) (ERA5, CC BY 4.0), without interpolation. Build one once; this is the only step that uses the network:

```sh
genesis-wp-climate build --latitude 47.37 --longitude 8.54 -o climate.json            # 12 x 24 values
genesis-wp-climate build --latitude 47.37 --longitude 8.54 --bucket week -o climate.json   # 52 x 24
```

The file carries the coordinates, so keep the one for your home out of version control; nothing logs them.

Play it back with dynamics on: the emulator keeps a simulated clock that advances by the playback speed (simulated seconds per real second) and serves the profile value of the simulated month (or week) and hour as the outdoor temperature (input 13), held for the whole hour. One model step is one simulated minute, so the plant responds the same at any speed. A held outdoor temperature still wins.

```sh
genesis-wp-emulator --dynamics --interval 1 --climate climate.json --start 2026-01-15T06:00 --speed 60   # 1 h per minute
```

In Python: `Emulator(..., dynamics=True, climate=ClimateProfile.load("climate.json"), start_time=..., playback_speed=60)`, then `emu.simulated_time`, `emu.set_playback_speed(3600)`, and `emu.advance(seconds)` to jump ahead.

### Control channel

The emulator's Modbus surface is the plant's, so emulator-only controls get their own TCP port: the control channel. Plant values stay on Modbus. That includes set points the plant has registers for, such as HC1's room set point in holding 5. The channel has no operation for a value the real unit has no register for, such as HC2's room set point.

```sh
genesis-wp-emulator --dynamics --interval 1 --climate climate.json --control-port 5520
genesis-wp-emulator ctl 127.0.0.1:5520 identify
genesis-wp-emulator ctl 127.0.0.1:5520 speed 3600          # 1 h per second
genesis-wp-emulator ctl 127.0.0.1:5520 pause               # resume
genesis-wp-emulator ctl 127.0.0.1:5520 time 2026-07-15T14:00
genesis-wp-emulator ctl 127.0.0.1:5520 hold -5             # release
genesis-wp-emulator ctl 127.0.0.1:5520 state
```

The client, `genesis_wp.emulator.control.EmulatorControl`, is plain asyncio and imports without pymodbus, so tests and integrations use it without the `emulator` extra:

```python
from genesis_wp.emulator.control import EmulatorControl, NotAnEmulator

async with EmulatorControl(host, control_port) as control:
    identity = await control.identify()   # raises NotAnEmulator for anything but this emulator
    await control.set_playback_speed(60)
    state = await control.state()         # simulated_time, playback_speed, paused, outdoor_temperature, ...
```

`identify()` is the check against a wrong host: a real heat pump has no control endpoint, so it raises `NotAnEmulator`. Invalid values are rejected with `ControlError(code="invalid_value")` and change nothing. Clock operations without a climate profile, and outdoor operations without dynamics, raise `ControlError(code="unavailable")`. In-process, `Emulator(..., control_port=0)` binds a free port and reports it in `emu.control_port` after `start()`.

The wire format is one JSON object per line, protocol version 1, described in `genesis_wp/emulator/control.py`. The port binds the emulator's host, loopback by default, and has no authentication.

New firmware: capture a read-only probe, then convert it with `scripts/probe_to_profile.py`.

## Version

The version is `MAJOR.MINOR.PATCH.BUILD`, for example `0.5.0.204`. `MAJOR.MINOR.PATCH` is the repo-root `VERSION` file; `BUILD` is the number of commits since the repository's first commit (`git rev-list --count HEAD`), never reset by a tag. A build stamps the value into the package, so `importlib.metadata.version("genesis-wp")`, `genesis_wp.__version__`, `genesis-wp-emulator --version` and `genesis-wp-climate --version` report the same string without git. Releases are annotated `vX.Y.Z` tags with a GitHub release on origin. Install a release with `pip install "git+https://github.com/ulrichwi/genesis-wp@v0.5.0"`; there is no package-index upload.

## Development

```sh
sudo scripts/setup-as-root.sh     # once per machine: python3-venv, python3-pip
scripts/setup-as-user.sh          # .venv with dev dependencies pinned to Home Assistant's versions
.venv/bin/python -m pytest
```

The suite runs against the emulator and opens no connection beyond loopback. Every test
module declares its class with a marker:

| Marker | Meaning |
|---|---|
| `plant_read` | Invariants that hold on any healthy plant (decoding, types, plausible temperatures, documented enum values, the supply set point following the clamped heat curve) |
| `fixture` | Compares against captured profile values or uses an emulator scenario |
| `writes` | Writes registers |
| `dynamics` | Needs emulator dynamics or the simulated clock |
| `emulator` | Tests the emulator itself |
| `emulator_control` | Uses the emulator control channel |
| `unit` | Needs no device |

### Coverage and complexity

Plain `pytest` does not measure coverage. Two checks guard the tree, and the gate runner runs
them, not the session that wrote the code (`transition_gates` in `openbrain-client.yaml`):

```sh
.venv/bin/python scripts/check_complexity.py   # every function ≤ 15 cyclomatic (radon) and cognitive (complexipy)
.venv/bin/python scripts/check_coverage.py     # full suite; genesis_wp line+branch coverage ≥ 90 % (.coveragerc)
```

Both exit non-zero on a failure. The complexity check also fails on a file it cannot parse,
such as one that starts with a byte order mark.

[Library CI](.github/workflows/ci.yml) also runs both checks on GitHub-hosted Ubuntu
with Python 3.14 for pull requests targeting `main`, pushes to `main`, and manual
dispatch. The coverage check runs the full suite once against the loopback emulator.
GitHub Actions supplements the local gates; it does not replace them.

### Running the tests against the real heat pump

The plant read tests also run, read-only, against the real heat pump. A plant read test is
trusted once it passes there; then the emulator has to pass it too. A live run is an
owner-approved act every time, never automated:

```sh
GENESIS_WP_TEST_TARGET=live GENESIS_WP_LIVE_HOST=<host> .venv/bin/python -m pytest
```

`GENESIS_WP_LIVE_PORT` defaults to 502. On the live target:

- Only `plant_read` tests run. Every other test is skipped and the reason names its class.
- The plant is read once per run, one full update of about 36 requests.
- Reads go through a unit that has no write methods, under the library's own read-only
  client, so a write fails before a connection is made.
- The network guard allows exactly the host's address and port. Log records have the host
  replaced, and the report names the target only as `live`.

A failing plant read test is a finding. Either the test asserts something the plant does not
guarantee, or the profile or the library is wrong. File it as an issue.
