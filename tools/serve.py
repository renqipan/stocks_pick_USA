"""Local preview of clean URLs. Live SEC and MCP functions require Vercel."""
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit


class Preview(SimpleHTTPRequestHandler):
    def translate_path(self, path):
        local = super().translate_path(urlsplit(path).path)
        return local + '.html' if Path(local + '.html').is_file() else local


if __name__ == '__main__':
    print('Preview at http://127.0.0.1:4173')
    ThreadingHTTPServer(('127.0.0.1', 4173), Preview).serve_forever()
