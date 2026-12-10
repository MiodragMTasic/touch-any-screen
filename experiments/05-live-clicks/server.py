"""Live clicks: serves ctl.html and turns the page's tap events into real macOS mouse events.
Run with /usr/bin/python3 (ships the Quartz bindings). Needs Accessibility permission."""
import http.server, os, urllib.parse, threading, json, time
import Quartz
D = os.path.dirname(os.path.abspath(__file__))
W = Quartz.CGDisplayPixelsWide(Quartz.CGMainDisplayID()); Hh = Quartz.CGDisplayPixelsHigh(Quartz.CGMainDisplayID())
state = {'down': False, 't': 0.0, 'pos': (0.0, 0.0), 'count': 1}
lock = threading.Lock()
def send(typ, pos, count=1):
    ev = Quartz.CGEventCreateMouseEvent(None, typ, pos, Quartz.kCGMouseButtonLeft)
    Quartz.CGEventSetIntegerValueField(ev, Quartz.kCGMouseEventClickState, count)
    Quartz.CGEventPost(Quartz.kCGHIDEventTap, ev)
def handle(d):
    pos = (max(1.0, min(W - 2.0, float(d['x']))), max(1.0, min(Hh - 2.0, float(d['y']))))
    typ = d.get('type', 'click'); count = int(d.get('count', 1))
    with lock:
        state['t'] = time.time()
        if typ == 'down':
            if state['down']: send(Quartz.kCGEventLeftMouseUp, state['pos'], state['count'])
            send(Quartz.kCGEventMouseMoved, pos); time.sleep(0.015); send(Quartz.kCGEventLeftMouseDown, pos, count)
            state.update(down=True, pos=pos, count=count)
        elif typ == 'move':
            if not state['down']: send(Quartz.kCGEventMouseMoved, pos)
        elif typ == 'drag':
            if state['down']: send(Quartz.kCGEventLeftMouseDragged, pos, state['count']); state['pos'] = pos
        elif typ == 'up':
            if state['down']: send(Quartz.kCGEventLeftMouseUp, pos, state['count']); state['down'] = False
        else:
            send(Quartz.kCGEventMouseMoved, pos); time.sleep(0.015)
            send(Quartz.kCGEventLeftMouseDown, pos, count); time.sleep(0.02); send(Quartz.kCGEventLeftMouseUp, pos, count)
    return typ, pos
def watchdog():
    # never leave the mouse button stuck down if the page stops sending events
    while True:
        time.sleep(0.5)
        with lock:
            if state['down'] and time.time() - state['t'] > 3:
                send(Quartz.kCGEventLeftMouseUp, state['pos'], state['count']); state['down'] = False
threading.Thread(target=watchdog, daemon=True).start()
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
                typ, pos = handle(json.loads(body))
                if typ not in ('drag', 'move'): open(os.path.join(D, 'out', 'events.log'), 'a').write('%.3f %s %d %d\n' % (time.time(), typ, pos[0], pos[1]))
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
