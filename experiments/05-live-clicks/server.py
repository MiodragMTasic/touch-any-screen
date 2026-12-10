"""Live clicks: serves ctl.html and turns the page's tap events into real macOS mouse events.
Run with /usr/bin/python3 (ships the Quartz bindings). Needs Accessibility permission."""
import http.server, os, urllib.parse, threading, json, time
import Quartz, AppKit
from PyObjCTools import AppHelper
D = os.path.dirname(os.path.abspath(__file__))
W = Quartz.CGDisplayPixelsWide(Quartz.CGMainDisplayID()); Hh = Quartz.CGDisplayPixelsHigh(Quartz.CGMainDisplayID())
state = {'down': False, 't': 0.0, 'pos': (0.0, 0.0), 'count': 1}
lock = threading.Lock()
def send(typ, pos, count=1):
    ev = Quartz.CGEventCreateMouseEvent(None, typ, pos, Quartz.kCGMouseButtonLeft)
    Quartz.CGEventSetIntegerValueField(ev, Quartz.kCGMouseEventClickState, count)
    Quartz.CGEventPost(Quartz.kCGHIDEventTap, ev)
# ---- hover loupe: a small magnified view of the screen under the fingertip, floating above the finger.
# The finger hides exactly the thing being tapped, so the loupe shows it, with a ring where the tap will land.
LW, LH, ZOOM = 260.0, 160.0, 2.0
loupe = {'win': None, 'layer': None, 'ring': None, 't': 0.0}
def make_loupe():
    win = AppKit.NSWindow.alloc().initWithContentRect_styleMask_backing_defer_(((0, 0), (LW, LH)), AppKit.NSWindowStyleMaskBorderless, AppKit.NSBackingStoreBuffered, False)
    win.setOpaque_(False); win.setBackgroundColor_(AppKit.NSColor.clearColor()); win.setIgnoresMouseEvents_(True); win.setHasShadow_(True)
    win.setLevel_(AppKit.NSScreenSaverWindowLevel)
    win.setCollectionBehavior_(AppKit.NSWindowCollectionBehaviorCanJoinAllSpaces | AppKit.NSWindowCollectionBehaviorFullScreenAuxiliary | AppKit.NSWindowCollectionBehaviorStationary)
    v = win.contentView(); v.setWantsLayer_(True); lay = v.layer()
    lay.setCornerRadius_(18); lay.setMasksToBounds_(True); lay.setBorderWidth_(2.5)
    lay.setBorderColor_(Quartz.CGColorCreateGenericRGB(1, 1, 1, 0.95)); lay.setBackgroundColor_(Quartz.CGColorCreateGenericRGB(0, 0, 0, 1))
    lay.setContentsGravity_('resizeAspectFill')
    ring = Quartz.CALayer.layer(); ring.setFrame_(((LW / 2 - 13, LH / 2 - 13), (26, 26))); ring.setCornerRadius_(13); ring.setBorderWidth_(3)
    lay.addSublayer_(ring)
    loupe.update(win=win, layer=lay, ring=ring)
def show_loupe(x, y, pressed):
    win = loupe['win']
    if win is None: return
    cw, ch = LW / ZOOM, LH / ZOOM
    img = Quartz.CGWindowListCreateImage(Quartz.CGRectMake(x - cw / 2, y - ch / 2, cw, ch), Quartz.kCGWindowListOptionOnScreenBelowWindow, win.windowNumber(), Quartz.kCGWindowImageDefault)
    # above the finger; if there is no room at the top, beside it
    lx, ly = x - LW / 2, y - LH - 90
    if ly < 8: ly = y - LH / 2; lx = x - LW - 120 if x > W / 2 else x + 120
    lx = max(8, min(W - LW - 8, lx)); ly = max(8, min(Hh - LH - 8, ly))
    Quartz.CATransaction.begin(); Quartz.CATransaction.setDisableActions_(True)
    if img is not None: loupe['layer'].setContents_(img)
    loupe['ring'].setBorderColor_(Quartz.CGColorCreateGenericRGB(0.2, 1, 0.4, 1) if pressed else Quartz.CGColorCreateGenericRGB(1, 0.25, 0.3, 1))
    Quartz.CATransaction.commit()
    win.setFrameOrigin_((lx, Hh - ly - LH)); win.orderFrontRegardless(); loupe['t'] = time.time()
def loupe_tick():
    if loupe['win'] is not None and loupe['t'] and time.time() - loupe['t'] > 0.6: loupe['win'].orderOut_(None); loupe['t'] = 0.0
    AppHelper.callLater(0.2, loupe_tick)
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
    AppHelper.callAfter(show_loupe, pos[0], pos[1], state['down'] or typ in ('down', 'click'))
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
            AppHelper.callAfter(AppHelper.stopEventLoop)
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 8769), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
app = AppKit.NSApplication.sharedApplication(); app.setActivationPolicy_(AppKit.NSApplicationActivationPolicyAccessory)
make_loupe(); AppHelper.callLater(0.2, loupe_tick)
AppHelper.runEventLoop()
