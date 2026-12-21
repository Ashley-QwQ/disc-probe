"""Record which discprobe source files run, for tools/related_tests.py --build-map.

Loaded only while the map is built (this folder is put on PYTHONPATH). Every Python process started by a
test, the test process itself included, notes each discprobe file whose code starts, under the test file
named in DP_RELATED_TEST, and appends that to a file in DP_RELATED_MAP_DIR when it exits.
Uses sys.monitoring: each function reports once, then is switched off until the next test file.
"""
import atexit
import json
import os
import sys

_OUT = os.environ.get("DP_RELATED_MAP_DIR")
_PKG = os.environ.get("DP_RELATED_PKG")

if _OUT and _PKG and hasattr(sys, "monitoring"):
    _M = sys.monitoring
    _TOOL = _M.COVERAGE_ID
    _seen = {}

    def _start(code, offset):
        name = code.co_filename
        if name.startswith(_PKG):
            _seen.setdefault(os.environ.get("DP_RELATED_TEST") or "?", set()).add(name)
        return _M.DISABLE

    def restart():
        """Report every function again (called when a new test file begins)."""
        _M.restart_events()

    def _flush():
        if not _seen:
            return
        path = os.path.join(_OUT, f"{os.getpid()}-{id(_seen)}.json")
        with open(path, "a", encoding="utf-8") as stream:
            json.dump({test: sorted(files) for test, files in _seen.items()}, stream)
            stream.write("\n")

    try:
        _M.use_tool_id(_TOOL, "disc-probe related tests")
        _M.register_callback(_TOOL, _M.events.PY_START, _start)
        _M.set_events(_TOOL, _M.events.PY_START)
        atexit.register(_flush)
    except ValueError:
        pass  # another tool already holds this id; the map then misses this process
