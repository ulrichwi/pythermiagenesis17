---
applyTo: "genesis_wp/**/*.py"
---

# Library code (`genesis_wp`)

- `genesis_wp/__init__.py`, `const.py`, `emulator/` are David Aggeler's code (upstream `david-aggeler/genesis-wp`). Change them only minimally and additively; fork features go into their own modules (e.g. `write_guard.py`) with short hooks.
- Modbus I/O only through `modbus-connection`; never call pymodbus/pyModbusTCP clients from the library (the emulator is the exception).
- Write path order in `_set_data`: read-only check → register known/writable → write guard enabled → payload validation → unchanged skip → rate limits → `valid_when` → write. Check and reserve guard slots without an `await` in between.
- Keep functions within the complexity gate (<= 15); no UTF-8 BOM in code files (it breaks `scripts/check_complexity.py`).
- Unavailable or sentinel values are `None`, never coerced numbers.
