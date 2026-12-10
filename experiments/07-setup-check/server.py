import http.server, os, urllib.parse
D = os.path.dirname(os.path.abspath(__file__))
class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        b = open(os.path.join(D, 'setup.html'), 'rb').read()
        self.send_response(200); self.send_header('Content-Type', 'text/html; charset=utf-8')
        self.send_header('Cache-Control', 'no-store'); self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_POST(self):
        q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
        name = os.path.basename(q.get('name', ['blob'])[0])
        n = int(self.headers.get('Content-Length', 0)); body = self.rfile.read(n)
        tmp = os.path.join(D, 'out', name + '.tmp'); open(tmp, 'wb').write(body); os.replace(tmp, os.path.join(D, 'out', name))
        self.send_response(200); self.end_headers(); self.wfile.write(b'ok')
http.server.ThreadingHTTPServer(('127.0.0.1', 8771), H).serve_forever()
