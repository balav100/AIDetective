"""Read-only, loopback-only server for the independent Portal B."""
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import argparse
from urllib.parse import urlsplit

SITE = Path(__file__).resolve().parent / "site"


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(SITE), **kwargs)

    def list_directory(self, path):
        self.send_error(404)
        return None

    def end_headers(self):
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self'; frame-src 'self'; object-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'self'")
        super().end_headers()


def main():
    parser = argparse.ArgumentParser(description="Start the local, read-only research dashboard.")
    parser.add_argument("--port", type=int, default=8071)
    args = parser.parse_args()
    if not (SITE / "research-data.json").is_file():
        raise SystemExit("Research catalog is missing. Extract the complete Portal B package.")
    with ThreadingHTTPServer(("127.0.0.1", args.port), Handler) as server:
        print(f"Mr. Sherlock Portal B: http://127.0.0.1:{args.port}/", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
