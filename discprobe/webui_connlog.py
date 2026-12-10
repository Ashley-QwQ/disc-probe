"""Opt-in connection diagnostics for the WebUI server.

Off unless DISCPROBE_CONNECTION_LOG names a file. Each line is one JSON event about one TCP
connection: when it was accepted or refused, whether the header deadline fired, the request
method and a redacted path, the status code, and how it ended. Request bodies, queries, cookies
and headers are never written, and path segments that may carry a token are replaced by "*".
"""
from __future__ import annotations

import faulthandler
import itertools
import json
import os
import threading
import time

ENV = "DISCPROBE_CONNECTION_LOG"
# Path segments after these prefixes are tokens or device ids.
SECRET_PREFIXES = ("phone", "api/photos", "api/phone-devices")


def redact(path):
    path = path.split("?", 1)[0].split("#", 1)[0]
    parts = path.split("/")
    for prefix in SECRET_PREFIXES:
        head = prefix.split("/")
        if parts[1:1 + len(head)] == head:
            return "/".join(parts[:1 + len(head)] + ["*"] * min(1, len(parts) - 1 - len(head)))
    # Long opaque segments (ids, tokens) carry nothing the diagnosis needs.
    return "/".join("*" if len(part) >= 24 and "." not in part else part for part in parts)


class ConnectionLog:
    def __init__(self, path):
        self.path = path
        self.lock = threading.Lock()
        self.ids = itertools.count(1)
        self.start = time.monotonic()

    @classmethod
    def from_env(cls):
        path = os.environ.get(ENV)
        return cls(path) if path else None

    def next_id(self):
        return next(self.ids)

    def write(self, event, conn=None, **fields):
        row = dict(t=round(time.monotonic() - self.start, 4), event=event)
        if conn is not None:
            row["conn"] = conn
        row.update(fields)
        line = json.dumps(row, ensure_ascii=False) + "\n"
        with self.lock:
            with open(self.path, "a", encoding="utf-8") as f:
                f.write(line)

    def watch_stalls(self, beat=.25, dump_after=2.0):
        """Log pauses of this process. If no Python thread can run for dump_after seconds, faulthandler's
        own C thread writes every thread's stack to <log>.stacks.txt (code locations only, no values)."""
        stacks = open(self.path + ".stacks.txt", "a", encoding="utf-8")

        def heartbeat():
            last = time.monotonic()
            while True:
                faulthandler.dump_traceback_later(dump_after, repeat=False, file=stacks)
                time.sleep(beat)
                now = time.monotonic()
                if now - last > beat + 1:
                    stacks.flush()
                    self.write("stall", seconds=round(now - last - beat, 3))
                last = now

        threading.Thread(target=heartbeat, name="connlog-stall-watch", daemon=True).start()
