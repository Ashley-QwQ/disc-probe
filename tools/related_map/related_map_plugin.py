"""pytest plugin for tools/related_tests.py --build-map: tell the recorder which test file is running."""
import os
import sys


def pytest_runtest_protocol(item, nextitem):
    name = item.path.name
    if os.environ.get("DP_RELATED_TEST") != name:
        os.environ["DP_RELATED_TEST"] = name
        recorder = sys.modules.get("sitecustomize")
        if recorder is not None and hasattr(recorder, "restart"):
            recorder.restart()
