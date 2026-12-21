"""Compare saved browser PNGs with the actual grating-compose HTTP response frames."""
import argparse
from contextlib import contextmanager
import http.client
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from threading import Thread

import numpy as np
from PIL import Image


@contextmanager
def http_backend(workspace):
    from discprobe import webui

    backend = webui.Backend(workspace, drive_provider=lambda: [])
    with webui.Server(backend, 0) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        connection = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=30)

        def request(route, payload=None, content_type="application/json"):
            body = payload if isinstance(payload, bytes) else json.dumps(payload).encode("utf-8")
            headers = {"Content-Type": content_type, "X-Discprobe-Token": server.token or ""}
            connection.request("GET" if payload is None else "POST", route, body if payload is not None else None, headers)
            response = connection.getresponse()
            data = json.loads(response.read())
            assert response.status in (200, 202), (route, response.status, data)
            return data

        try:
            yield request
        finally:
            connection.close()
            backend.close()
            server.shutdown()
            thread.join()


def pixels(path):
    with Image.open(path) as image:
        return np.array(image.convert("RGBA"), dtype=np.int16)


def metrics(before, after, writable):
    diff = np.abs(before - after)
    b_alpha, a_alpha = before[..., 3], after[..., 3]
    b_rgb = before[..., :3].astype(np.int32) * b_alpha[..., None] // 255
    a_rgb = after[..., :3].astype(np.int32) * a_alpha[..., None] // 255
    rgb_diff = np.abs(b_rgb - a_rgb)
    switched = (b_alpha >= 128) != (a_alpha >= 128)
    return dict(pixels=int(diff.shape[0] * diff.shape[1]), different=int(np.any(diff, axis=-1).sum()),
                max_rgba=diff.max(axis=(0, 1)).tolist(), mean_rgba=diff.mean(axis=(0, 1)).round(5).tolist(),
                max_premultiplied_rgb=int(rgb_diff.max()), mean_premultiplied_rgb=round(float(rgb_diff.mean()), 5),
                alpha_coverage_changed=int(switched.sum()), writable_alpha_coverage_changed=int((switched & writable).sum()),
                writable_pixels=int(writable.sum()))


def compare(captures):
    from discprobe.webui import GRATING_DIR

    browser = json.loads((captures / "browser.json").read_text(encoding="utf-8"))
    results = []
    with TemporaryDirectory(prefix="raster-http-") as scratch:
        workspace = Path(scratch)
        with http_backend(workspace) as request:
            for name in browser.pop("cases"):
                folder = captures / name
                before = json.loads((folder / "legacy.json").read_text(encoding="utf-8"))
                after = request("/api/grating-compose", (folder / "work.json").read_bytes())
                for field in ("axis", "titles", "angles"):
                    assert before[field] == after[field], (name, field, before[field], after[field])
                for field in ("centre", "width"):
                    np.testing.assert_allclose(before[field], after[field], rtol=0, atol=1e-12, err_msg=name)
                frames = []
                old_union = new_union = False
                for i, image_id in enumerate(after["pictures"]):
                    old = pixels(folder / f"legacy-{i}.png")
                    new = pixels(workspace / GRATING_DIR / f"{image_id}.png")
                    assert old.shape == new.shape, (name, old.shape, new.shape)
                    rows, cols = old.shape[:2]
                    x, y = after["centre"]
                    radius = np.hypot(x + (np.arange(cols)[None, :] + .5 - cols/2)*.06,
                                      y - (np.arange(rows)[:, None] + .5 - rows/2)*.06)
                    writable = (radius >= 25.75) & (radius <= 53.99)
                    old_union = old_union | (old[..., 3] >= 128)
                    new_union = new_union | (new[..., 3] >= 128)
                    frames.append(dict(title=after["titles"][i], angle=after["angles"][i],
                                       **metrics(old, new, writable)))
                union_diff = int(((old_union != new_union) & writable).sum())
                results.append(dict(work=name, size=[cols, rows], width_mm=after["width"], centre_mm=after["centre"],
                                    writable_union_coverage_changed=union_diff, frames=frames))
    return dict(browser=browser, numpy=np.__version__, pillow=Image.__version__, groups=results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("captures", type=Path)
    parser.add_argument("result", type=Path)
    args = parser.parse_args()
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    args.result.write_text(json.dumps(compare(args.captures), indent=2) + "\n", encoding="utf-8")
