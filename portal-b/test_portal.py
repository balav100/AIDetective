"""Verify original artifact integrity, data and HTTP routes without training any model."""
import hashlib
import json
from pathlib import Path
from threading import Thread
from urllib.parse import unquote
from urllib.request import urlopen
from http.server import ThreadingHTTPServer
from serve import Handler, SITE


def main():
    catalog = json.loads((SITE / "research-data.json").read_text(encoding="utf-8"))
    for f in catalog["catalog"]:
        path = SITE / unquote(f["path"])
        assert path.stat().st_size == f["bytes"], path
        with path.open("rb") as stream:
            assert hashlib.file_digest(stream, "sha256").hexdigest() == f["sha256"], path
    for f in catalog["figures"]:
        for key in ("png", "svg"):
            assert (SITE / f[key]).is_file()
    assert len(catalog["metrics"]) == 11 and len(catalog["figures"]) == 14
    assert all(v["status"] == "PASS" for v in catalog["audit"].values())
    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        worker = Thread(target=server.serve_forever, daemon=True)
        worker.start()
        base = f"http://127.0.0.1:{server.server_port}/"
        try:
            for name in ("", "app.js", "style.css", "research-data.json", catalog["paper"], catalog["figures"][0]["png"]):
                with urlopen(base + name, timeout=5) as response:
                    assert response.status == 200
                    assert response.read(20)
        finally:
            server.shutdown()
            worker.join()
    print("PASS: all archived SHA-256 checks, original metrics/figures, and HTTP resources verified.")


if __name__ == "__main__":
    main()
