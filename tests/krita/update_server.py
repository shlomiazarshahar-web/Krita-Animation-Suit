"""A stand-in for GitHub, for test_update.py. Run it as: python3 update_server.py

/h6/api/<branch> is /work/h6/update/<branch>.json, a branch's newest commit, and
/h6/zip/<commit> is /work/h6/update/<commit>.zip. h5 is the same for the Qt 5 Krita.
A missing file is a 404. An empty one is a 403.
"""
import http.server
import os


class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        home, kind, name = self.path.strip("/").split("/")
        path = "/work/%s/update/%s%s" % (home, name, {"api": ".json", "zip": ".zip"}[kind])
        data = open(path, "rb").read() if os.path.exists(path) else None
        self.send_response(404 if data is None else 200 if data else 403)
        self.send_header("Content-Length", str(len(data or b"")))
        self.end_headers()
        self.wfile.write(data or b"")

    def log_message(self, *args):
        pass


http.server.ThreadingHTTPServer(("127.0.0.1", 8099), Handler).serve_forever()
