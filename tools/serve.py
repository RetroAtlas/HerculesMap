#!/usr/bin/env python3
"""Serve public/ for development, with caching off so a reload shows edits."""
import functools
import http.server
import sys


class Handler(http.server.SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header("Cache-Control", "no-store, must-revalidate")
        super().end_headers()

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
    handler = functools.partial(Handler, directory="public")
    http.server.ThreadingHTTPServer(("127.0.0.1", port), handler).serve_forever()
