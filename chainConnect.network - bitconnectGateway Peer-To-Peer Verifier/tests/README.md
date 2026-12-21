# Headless Tests

Stdlib-only smoke tests for `mesh_verify.py` (`test_mesh_verify_headless.py`). They verify address parsing, port normalization, clock-skew outlier filtering, `SessionMeshMemory` anchor expiry/reset guards, and `stop_event` handling without opening a Tkinter window or making live outbound connections.

## Run Locally

```powershell
python -m unittest discover -s tests -v
