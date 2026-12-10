import http.server, os, urllib.parse, threading, json, time
import Quartz
D = os.path.dirname(os.path.abspath(__file__))
W = Quartz.CGDisplayPixelsWide(Quartz.CGMainDisplayID()); Hh = Quartz.CGDisplayPixelsHigh(Quartz.CGMainDisplayID())
def click(x, y):
    x = max(1, min(W - 2, float(x))); y = max(1, min(Hh - 2, float(y)))
    for typ in (Quartz.kCGEventMouseMoved, Quartz.kCGEventLeftMouseDown, Quartz.kCGEventLeftMouseUp):
        ev = Quartz.CGEventCreateMouseEvent(None, typ, (x, y), Quartz.kCGMouseButtonLeft)
        Quartz.CGEventPost(Quartz.kCGHIDEventTap, ev); time.sleep(0.02)
    return x, y
class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        b = open(os.path.join(D, 'ctl.html'), 'rb').read()
        self.send_response(200); self.send_header('Content-Type', 'text/html; charset=utf-8')
        self.send_header('Cache-Control', 'no-store'); self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_POST(self):
        u = urllib.parse.urlparse(self.path); n = int(self.headers.get('Content-Length', 0)); body = self.rfile.read(n)
        if u.path == '/ev':
            try:
                d = json.loads(body); x, y = click(d['x'], d['y'])
                open(os.path.join(D, 'out', 'clicks.log'), 'a').write('%.3f %d %d\n' % (time.time(), x, y))
                self.send_response(200); self.end_headers(); self.wfile.write(b'ok')
            except Exception as e:
                self.send_response(500); self.end_headers(); self.wfile.write(str(e).encode())
            return
        q = urllib.parse.parse_qs(u.query); name = os.path.basename(q.get('name', ['blob'])[0])
        open(os.path.join(D, 'out', name), 'wb').write(body)
        print('saved', name, n, flush=True)
        self.send_response(200); self.end_headers(); self.wfile.write(b'ok')
        if name == 'result.json':
            threading.Thread(target=self.server.shutdown, daemon=True).start()
http.server.ThreadingHTTPServer(('127.0.0.1', 8769), H).serve_forever()
