import http.server, os, sys, urllib.parse
D = os.path.dirname(os.path.abspath(__file__))
class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        p = urllib.parse.urlparse(self.path).path
        if p in ('/', '/guide.html'):
            b = open(os.path.join(D, 'guide.html'), 'rb').read()
            self.send_response(200); self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.send_header('Cache-Control', 'no-store'); self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b)
        else:
            self.send_response(404); self.end_headers()
    def do_POST(self):
        q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
        name = os.path.basename(q.get('name', ['blob'])[0])
        n = int(self.headers.get('Content-Length', 0)); body = self.rfile.read(n)
        open(os.path.join(D, 'out', name), 'wb').write(body)
        print('saved', name, n, flush=True)
        self.send_response(200); self.end_headers(); self.wfile.write(b'ok')
        if name == 'run.json':
            import threading; threading.Thread(target=self.server.shutdown, daemon=True).start()
http.server.ThreadingHTTPServer(('127.0.0.1', 8765), H).serve_forever()
