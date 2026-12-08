---
applyTo: "tests/**"
---

# Tests

- Hermetic: emulator (`start_emulator`, `tests/harness.py`) or `mock_modbus_unit`, loopback only. Never point a test at a real heat pump, except the owner-approved, read-only live run of the `plant_read` tests described in `.github/copilot-instructions.md` (hard safety rules). New tests that should also run live are marked `plant_read` and only read.
- Every module sets `pytestmark` to a class from `TEST_CLASSES` in `tests/conftest.py` (e.g. `pytest.mark.writes` for write paths).
- Do not edit firmware profiles or David's tests to make fork changes pass; fork tests live in their own files (e.g. `tests/test_write_guard.py`).
- Control time in write-guard tests by monkeypatching `genesis_wp.write_guard._monotonic`, never by sleeping.
- Assert on what reached the wire (`unit.on_write`, `emu.writes`), not only on return values.
