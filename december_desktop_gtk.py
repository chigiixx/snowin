#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""December Desktop 3.2 GTK: local winter decorations for Linux X11."""
import ctypes as C
from functools import lru_cache
import math
import os
import random
import time

P = C.c_void_p
UL = C.c_ulong
I = C.c_int
U = C.c_uint


class Rect(C.Structure):
    _fields_ = [('x', C.c_short), ('y', C.c_short),
                ('width', C.c_ushort), ('height', C.c_ushort)]


class Attributes(C.Structure):
    _fields_ = [('background_pixmap', UL), ('background_pixel', UL),
                ('border_pixmap', UL), ('border_pixel', UL), ('bit_gravity', I),
                ('win_gravity', I), ('backing_store', I), ('backing_planes', UL),
                ('backing_pixel', UL), ('save_under', I), ('event_mask', C.c_long),
                ('do_not_propagate_mask', C.c_long), ('override_redirect', I),
                ('colormap', UL), ('cursor', UL)]


class Color(C.Structure):
    _fields_ = [('pixel', UL), ('red', C.c_ushort), ('green', C.c_ushort),
                ('blue', C.c_ushort), ('flags', C.c_char), ('pad', C.c_char)]


def bind(lib, name, result, *args):
    f = getattr(lib, name)
    f.restype, f.argtypes = result, list(args)
    return f


# Pixel art with a restrained, warm-white palette. No background capture.
PALETTES = {
    'Тёплый белый': ('#665747', '#9E8055', '#DFC08B', '#FFF1C7'),
    'Ледяной белый': ('#425C70', '#7299B6', '#B4D9F0', '#F2FCFF'),
    'Розовый': ('#765568', '#B67C9D', '#F2BCD5', '#FFF0F7'),
    'Рождественский': ('#725849', '#B67D65', '#F2B69A', '#FFF1CB'),
}
DUCK = ('#916024','#FFD747','#FFF4A1','#ED9237','#32272A','#D74E62')
SNOW = ('#FFFFFF', '#F4FAFF', '#E4EFF8')
TRIM = ('#CEDCE7', '#E5EFF7', '#F9FCFF', '#58666A', '#8A9B9B')


def new_flake(w, h, scattered=False):
    diameter = random.choices((1, 2, 3, 4, 5), (9, 33, 37, 17, 4))[0]
    return [random.uniform(0, w), random.uniform(0, h) if scattered else -8,
            diameter, random.uniform(14, 33) + diameter * 3,
            random.uniform(0, 6.28), random.choices((0, 1, 2), (60, 30, 10))[0]]


def advance(flakes, count, w, h, dt, speed):
    while len(flakes) < count:
        flakes.append(new_flake(w, h, True))
    del flakes[count:]
    for i, f in enumerate(flakes):
        f[4] += dt * .65
        f[0] = (f[0] + (math.sin(f[4]) * 9 + 3) * dt) % max(w, 1)
        f[1] += f[3] * dt * speed
        if f[1] > h + 8:
            flakes[i] = new_flake(w, h)


def circle_rows(d):
    rows = []
    for y in range(d):
        xs = [x for x in range(d) if (x + .5 - d/2)**2 + (y + .5 - d/2)**2 <= (d/2)**2]
        if xs:
            rows.append((min(xs), y, len(xs)))
    return rows


CIRCLES = {d: circle_rows(d) for d in range(1, 15)}


# Static geometry is cached; neighboring same-height strips are merged.
@lru_cache(maxsize=12)
def scenery(w, h, bank, lights, panel, miniature):
    groups = [[] for _ in range(18)]
    edge, start, end, side = panel
    def line(c, points):
        last = None
        for x,y,hh in points:
            if last is not None and last[1] == y and last[3] == hh and last[0]+last[2] == x:
                last[2] += 1
            else:
                if last is not None: groups[c].append(Rect(*last))
                last = [x,y,1,hh]
        if last is not None: groups[c].append(Rect(*last))
    if bank:
        heights = [(x,max(3,round((7+3*math.sin(x/39)+2.4*math.sin(x/16+.6)+2*math.cos(x/87))*(.55 if miniature else 1)))) for x in range(max(0,start),min(w,end))]
        for c,off in ((3,0),(4,2),(5,4)):
            line(c, ((x, max(0,edge-v) if side=='bottom' else edge+off, min(h-(max(0,edge-v) if side=='bottom' else edge+off),max(1,v-off))) for x,v in heights if (max(0,edge-v) if side=='bottom' else edge+off)<h))
    bulbs=[]
    if lights:
        base=edge+19 if side=='top' else 5
        span,sag,step=(78,8,24) if miniature else (138,13,34)
        wire=lambda x: round(base+sag*math.sin(math.pi*(x%span)/span)**2)
        line(6,((x,wire(x),1) for x in range(w) if 0<=wire(x)<h))
        for i,x in enumerate(range(step//2,w,step)):
            y=wire(x)
            if y+10<h:
                groups[7].append(Rect(x-1,y,2,3)); bulbs.append((i,x,y+6))
    return groups,bulbs

# Original 22 x 15 pixel sprite. All art is embedded in the source.
# 1 outline, 2 yellow, 3 highlight, 4 orange, 5 eye, 6 red scarf.
DUCK_BODY = tuple(row.ljust(22, '.') for row in (
    '.............1111',
    '............133321',
    '...........13322221',
    '...........12222521',
    '...........1222222144',
    '...........1222222444',
    '...........1666661',
    '..1........1666661',
    '.121......1226621',
    '.12211111122266221',
    '122222222222262221',
    '123333222222222221',
    '.1223333222222221',
    '..12222222222221',
    '...111111111111',
))
DUCK_WIDTH = 22
DUCK_HEIGHT = len(DUCK_BODY)


@lru_cache(maxsize=2)
def duck_runs(reverse):
    """Merge consecutive same-color pixels to reduce X11 draw calls."""
    runs = []
    for y, row in enumerate(DUCK_BODY):
        if reverse:
            row = row[::-1]
        x = 0
        while x < len(row):
            end = x + 1
            while end < len(row) and row[end] == row[x]:
                end += 1
            if row[x] != '.':
                runs.append((11 + int(row[x]), x, y, end-x))
            x = end
    return tuple(runs)


def decorations(w,h,flakes,bank,lights,panel,t,miniature=False,duck=True,sparkles=True,light_mode='Мягкое мерцание'):
    static, bulbs=scenery(w,h,bank,lights,panel,miniature)
    groups=[list(g) for g in static]
    def rect(c,x,y,ww=1,hh=1):
        x,y,ww,hh=int(x),int(y),int(ww),int(hh)
        x1,y1=max(0,x),max(0,y); x2,y2=min(w,x+ww),min(h,y+hh)
        if x2>x1 and y2>y1: groups[c].append(Rect(x1,y1,x2-x1,y2-y1))
    def dot(c,x,y,d):
        x,y=round(x-d/2),round(y-d/2)
        for dx,dy,n in CIRCLES[d]: rect(c,x+dx,y+dy,n,1)
    edge,start,end,side=panel
    for x,y,d,_,_,c in flakes:
        if start-d<=x<=end+d and ((side=='bottom' and y+d/2>=edge) or (side=='top' and y-d/2<=edge)):
            continue
        dot(c,x,y,d)
    for i,x,y in bulbs:
        if light_mode=='Постоянный свет': strength=1
        elif light_mode=='Бегущая волна': strength=(1+math.sin(i*.62-t*1.7))/2
        else: strength=(1+math.sin(t*.85+i*2.39))/2
        shade=8+min(3,int(strength*4))
        dot(8,x,y,7 if not miniature else 6)
        dot(shade,x,y,5 if not miniature else 4)
        if strength>.7: dot(11,x,y-1,2)
    if sparkles:
        for i in range(min(9,max(1,w//180))):
            phase=(t*.35+i*.41)%1
            if .28<phase<.67:
                x=(83+i*211)%max(1,w); y=45+(i*137)%max(1,h-90)
                rect(1,x-1,y,3,1); rect(1,x,y-1,1,3)
                if .43<phase<.53: rect(0,x-2,y,5,1); rect(0,x,y-2,1,5)
    if duck and w>40 and h>45:
        scale=1 if miniature else 2
        dw=DUCK_WIDTH*scale
        left=max(2,start+2) if side=='bottom' else 2
        right=max(left+1,(end if side=='bottom' else w)-dw-2)
        travel=(right-left)/(22 if not miniature else 14)
        cycle=2*(travel+1.6); phase=t%cycle
        reverse=phase>=travel+1.6
        local=phase%(travel+1.6); walking=local<travel
        x=round(left+(right-left)*(1-min(1,local/travel) if reverse else min(1,local/travel)))
        floor=(edge-(9 if bank else 1)) if side=='bottom' else h-3
        step=int(t*5)%2 if walking else 0
        bob=step*scale if walking else 0
        y=floor-(DUCK_HEIGHT+2)*scale-bob
        for color,xx,yy,n in duck_runs(reverse):
            rect(color,x+xx*scale,y+yy*scale,n*scale,scale)
        for foot,offset in ((6,step),(12,1-step)):
            xx=DUCK_WIDTH-foot-3 if reverse else foot
            lift=offset if walking else 0
            # The planted foot stays on the ground while the other lifts.
            rect(15,x+xx*scale,floor-(2+lift)*scale,scale,scale)
            rect(15,x+xx*scale,floor-(1+lift)*scale,3*scale,scale)
        if not walking:
            # a tiny heart during the pause at each end
            for dx,dy in ((0,0),(2,0),(0,1),(1,1),(2,1),(1,2)):
                rect(17,x+8*scale+dx*scale,y-5*scale+dy*scale,scale,scale)
    return groups


class SnowX11:
    def __init__(self):
        self.d = None
        self.win = 0
        self.gc = None
        self.visible = False
        self.flakes = []
        self.last_raise = 0
        self.last_check = 0
        self.last_panel_check = 0
        self.desktop = False
        self.panel = (0, 0, 0, 'bottom')
        self.colors = []
        self.palette = None
        if os.environ.get('XDG_SESSION_TYPE', '').lower() == 'wayland' or os.environ.get('WAYLAND_DISPLAY'):
            raise RuntimeError('Сеанс Wayland: глобальное наложение не поддерживается.')
        if not os.environ.get('DISPLAY'):
            raise RuntimeError('Нет доступного графического сеанса X11.')
        try:
            self.x = C.CDLL('libX11.so.6')
            self.s = C.CDLL('libXext.so.6')
            x, s = self.x, self.s
            self.open = bind(x, 'XOpenDisplay', P, C.c_char_p)
            self.close_display = bind(x, 'XCloseDisplay', I, P)
            self.default_screen = bind(x, 'XDefaultScreen', I, P)
            self.root_window = bind(x, 'XRootWindow', UL, P, I)
            self.width = bind(x, 'XDisplayWidth', I, P, I)
            self.height = bind(x, 'XDisplayHeight', I, P, I)
            self.cmap = bind(x, 'XDefaultColormap', UL, P, I)
            self.create = bind(x, 'XCreateSimpleWindow', UL, P, UL, I, I, U, U, U, UL, UL)
            self.attrs = bind(x, 'XChangeWindowAttributes', I, P, UL, UL, C.POINTER(Attributes))
            self.create_gc = bind(x, 'XCreateGC', P, P, UL, UL, P)
            self.free_gc = bind(x, 'XFreeGC', I, P, P)
            self.destroy = bind(x, 'XDestroyWindow', I, P, UL)
            self.map = bind(x, 'XMapRaised', I, P, UL)
            self.unmap = bind(x, 'XUnmapWindow', I, P, UL)
            self.raise_win = bind(x, 'XRaiseWindow', I, P, UL)
            self.resize = bind(x, 'XResizeWindow', I, P, UL, U, U)
            self.flush = bind(x, 'XFlush', I, P)
            self.fg = bind(x, 'XSetForeground', I, P, P, UL)
            self.fill = bind(x, 'XFillRectangles', I, P, UL, P, C.POINTER(Rect), I)
            self.alloc = bind(x, 'XAllocNamedColor', I, P, UL, C.c_char_p, C.POINTER(Color), C.POINTER(Color))
            self.free_colors = bind(x, 'XFreeColors', I, P, UL, C.POINTER(UL), I, UL)
            self.atom = bind(x, 'XInternAtom', UL, P, C.c_char_p, I)
            self.prop = bind(x, 'XGetWindowProperty', I, P, UL, UL, C.c_long, C.c_long, I, UL,
                             C.POINTER(UL), C.POINTER(I), C.POINTER(UL), C.POINTER(UL), C.POINTER(P))
            self.free = bind(x, 'XFree', I, P)
            self.query_shape = bind(s, 'XShapeQueryVersion', I, P, C.POINTER(I), C.POINTER(I))
            self.shape = bind(s, 'XShapeCombineRectangles', None, P, UL, I, I, I, C.POINTER(Rect), I, I, I)
            self.d = self.open(None)
            if not self.d:
                raise RuntimeError('Не удалось открыть X11.')
            major, minor = I(), I()
            if not self.query_shape(self.d, C.byref(major), C.byref(minor)) or (major.value, minor.value) < (1, 1):
                raise RuntimeError('X11 Shape 1.1 недоступен. Наложение не запущено.')
            self.screen = self.default_screen(self.d)
            self.root = self.root_window(self.d, self.screen)
            self.w, self.h = self.width(self.d, self.screen), self.height(self.d, self.screen)
            if max(self.w, self.h) > 32760:
                raise RuntimeError('Неподдерживаемый размер рабочего стола.')
            # A transient active window can disappear during a property request.
            # Xlib otherwise terminates the program on BadWindow.
            self.error_cb_type = C.CFUNCTYPE(I, P, P)
            self.set_error = bind(x, 'XSetErrorHandler', P, P)
            def handle_error(display, event):
                if display == self.d:
                    return 0
                if self.old_error_handler:
                    return self.error_cb_type(self.old_error_handler)(display, event)
                return 0
            self.error_cb = self.error_cb_type(handle_error)
            self.old_error_handler = self.set_error(C.cast(self.error_cb, P))
            self.win = self.create(self.d, self.root, 0, 0, self.w, self.h, 0, 0, 0)
            attrs = Attributes()
            attrs.override_redirect = 1
            self.attrs(self.d, self.win, 1 << 9, C.byref(attrs))
            self.gc = self.create_gc(self.d, self.win, 0, None)
            # Empty input shape: no mouse clicks or keyboard focus captured.
            self.shape(self.d, self.win, 2, 0, 0, None, 0, 0, 0)
            self.shape(self.d, self.win, 0, 0, 0, None, 0, 0, 0)
            self.atoms = {n: self.atom(self.d, n.encode(), 0) for n in (
                '_NET_ACTIVE_WINDOW', '_NET_SHOWING_DESKTOP', '_NET_WM_WINDOW_TYPE',
                '_NET_WM_WINDOW_TYPE_DESKTOP', '_NET_SUPPORTED', '_NET_CLIENT_LIST',
                '_NET_WM_WINDOW_TYPE_DOCK', '_NET_WM_STRUT_PARTIAL', '_NET_WM_STRUT')}
            self.flush(self.d)
        except Exception:
            self.close()
            raise

    def property(self, window, name):
        typ, fmt, n, remaining, data = UL(), I(), UL(), UL(), P()
        status = self.prop(self.d, window, self.atoms[name], 0, 4096, 0, 0,
                           C.byref(typ), C.byref(fmt), C.byref(n), C.byref(remaining), C.byref(data))
        try:
            if status == 0 and typ.value and fmt.value == 32 and data:
                values = C.cast(data, C.POINTER(UL))
                return [values[i] for i in range(n.value)]
            return None
        finally:
            if data:
                self.free(data)

    def is_desktop(self):
        if self.property(self.root, '_NET_SHOWING_DESKTOP') == [1]:
            return True
        active = self.property(self.root, '_NET_ACTIVE_WINDOW')
        if active is None:
            return False  # fail closed on unsupported window managers
        if not active or active[0] in (0, self.root):
            return True
        types = self.property(active[0], '_NET_WM_WINDOW_TYPE') or []
        return self.atoms['_NET_WM_WINDOW_TYPE_DESKTOP'] in types

    def find_panel(self):
        candidates = []
        for window in self.property(self.root, '_NET_CLIENT_LIST') or []:
            types = self.property(window, '_NET_WM_WINDOW_TYPE') or []
            if self.atoms['_NET_WM_WINDOW_TYPE_DOCK'] not in types:
                continue
            partial = self.property(window, '_NET_WM_STRUT_PARTIAL') or []
            strut = partial if len(partial) >= 12 else self.property(window, '_NET_WM_STRUT') or []
            if len(strut) < 4:
                continue
            for side, index, range_index in [('bottom', 3, 10), ('top', 2, 8)]:
                amount = strut[index]
                if not 0 < amount < min(self.h//3, 250):
                    continue
                start, end = (strut[range_index], strut[range_index+1]+1) if len(strut) >= 12 else (0,self.w)
                start, end = max(0,start), min(self.w,end)
                if end-start >= 80:
                    candidates.append((side == 'bottom', end-start, (self.h-amount if side=='bottom' else amount, start, end, side)))
        return max(candidates)[2] if candidates else None

    def set_palette(self, palette):
        if palette == self.palette:
            return
        self.release_colors()
        self.colors = []
        for color in SNOW + TRIM + PALETTES[palette] + DUCK:
            exact, screen = Color(), Color()
            if not self.alloc(self.d, self.cmap(self.d, self.screen), color.encode(), C.byref(screen), C.byref(exact)):
                raise RuntimeError('Не удалось создать цвет снежинок.')
            self.colors.append(screen.pixel)
        self.palette = palette

    def release_colors(self):
        if self.d and self.colors:
            arr = (UL * len(self.colors))(*self.colors)
            self.free_colors(self.d, self.cmap(self.d, self.screen), arr, len(arr), 0)
            self.colors = []

    def hide(self):
        if self.visible:
            self.unmap(self.d, self.win)
            self.flush(self.d)
            self.visible = False

    def frame(self, count, speed, palette, desktop_only, dt, snow, bank, lights, panel_mode, duck, sparkles, light_mode):
        now = time.monotonic()
        if now - self.last_check > .2:
            self.desktop = self.is_desktop()
            w, h = self.width(self.d, self.screen), self.height(self.d, self.screen)
            if (w, h) != (self.w, self.h) and 0 < w < 32761 and 0 < h < 32761:
                self.w, self.h = w, h
                self.resize(self.d, self.win, w, h)
            if now - self.last_panel_check >= 2 or not self.last_panel_check:
                self.panel = self.find_panel()
                self.last_panel_check = now
            self.last_check = now
        if desktop_only and not self.desktop:
            self.hide()
            return
        self.set_palette(palette)
        advance(self.flakes, count if snow else 0, self.w, self.h, dt, speed)
        panel = self.panel if panel_mode == 'Авто' else None
        if panel is None:
            if panel_mode == 'Панель сверху':
                panel = (min(40,self.h),0,self.w,'top')
            elif panel_mode == 'Панель снизу':
                panel = (max(0,self.h-40),0,self.w,'bottom')
            else:
                panel = (self.h,0,self.w,'bottom')
        groups = decorations(self.w,self.h,self.flakes,bank,lights,panel,now,False,duck,sparkles,light_mode)
        all_rects = [r for g in groups for r in g]
        arr = (Rect * len(all_rects))(*all_rects)
        self.shape(self.d, self.win, 0, 0, 0, arr, len(arr), 0, 0)
        if not self.visible:
            self.map(self.d, self.win)
            self.visible = True
            self.last_raise = now
        elif now - self.last_raise > .7:
            self.raise_win(self.d, self.win)
            self.last_raise = now
        for color, group in zip(self.colors, groups):
            if group:
                buf = (Rect * len(group))(*group)
                self.fg(self.d, self.gc, color)
                self.fill(self.d, self.win, self.gc, buf, len(buf))
        self.flush(self.d)

    def close(self):
        if self.d:
            self.release_colors()
            if self.gc:
                self.free_gc(self.d, self.gc)
            if self.win:
                self.destroy(self.d, self.win)
            self.close_display(self.d)
            self.d = None
            if hasattr(self, 'old_error_handler'):
                self.set_error(self.old_error_handler)



def main():
    try:
        import gi
        gi.require_version('Gtk', '3.0')
        from gi.repository import Gtk, Gdk, GLib
    except (ImportError, ValueError) as exc:
        raise SystemExit('GTK 3 / PyGObject недоступен: ' + str(exc))
    if not Gtk.init_check()[0]:
        raise SystemExit('Не удалось открыть графический сеанс GTK.')

    class App:
        def __init__(self):
            self.overlay = None
            self.enabled = False
            self.last = time.monotonic()
            self.timer = 0
            self.preview_flakes = []
            self.window = Gtk.Window(title='December 3.2 • Pixel Duck')
            self.window.set_default_size(480, 650)
            self.window.connect('destroy', self.close)
            scroll = Gtk.ScrolledWindow()
            scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
            self.window.add(scroll)
            self.outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
            self.outer.set_border_width(18)
            scroll.add(self.outer)
            title = Gtk.Label()
            title.set_markup('<span size="xx-large" weight="bold">D E C E M B E R</span>')
            title.set_xalign(0)
            self.outer.pack_start(title, False, False, 0)
            subtitle = Gtk.Label(label='Тихая зима • Pixel Duck • GTK')
            subtitle.set_xalign(0)
            self.outer.pack_start(subtitle, False, False, 0)
            self.preview = None
            try:
                gi.require_foreign('cairo')
                import cairo
                self.preview = Gtk.DrawingArea()
                self.preview.set_size_request(-1, 125)
                self.preview.connect('draw', self.draw_preview)
                self.outer.pack_start(self.preview, False, False, 0)
            except (ImportError, ValueError):
                # Cairo is only needed for the optional preview, not the overlay.
                note = Gtk.Label(label='❄  ·  🦆  ·  ✨  •  Winter desktop')
                self.outer.pack_start(note, False, False, 8)
            self.snow = self.check('Мелкий белый снег')
            self.bank = self.check('Сугробы у панели задач')
            self.lights = self.check('Анимированная гирлянда')
            self.duck = self.check('Жёлтая пиксельная уточка в шарфике')
            self.sparkles = self.check('Редкие искорки')
            self.palette = self.combo('Цвет огоньков', list(PALETTES))
            self.light_mode = self.combo('Анимация', ['Мягкое мерцание', 'Бегущая волна', 'Постоянный свет'])
            self.panel_mode = self.combo('Панель задач', ['Авто', 'Панель снизу', 'Панель сверху', 'Край экрана'])
            self.count = self.scale('Количество снега', 30, 260, 5, 90, 0)
            self.speed = self.scale('Скорость падения', .2, 1.5, .05, .65, 2)
            self.economy = self.check('Экорежим (8 кадров/с, до 100 частиц)')
            self.desktop_only = self.check('Скрывать декор при открытых программах')
            buttons = Gtk.Box(spacing=8)
            self.start = Gtk.Button(label='Включить оформление')
            self.start.get_style_context().add_class('suggested-action')
            self.start.connect('clicked', self.toggle)
            minimize = Gtk.Button(label='Свернуть')
            minimize.connect('clicked', lambda *_: self.window.iconify())
            buttons.pack_start(self.start, True, True, 0)
            buttons.pack_start(minimize, False, False, 0)
            self.outer.pack_start(buttons, False, False, 0)
            self.status = Gtk.Label(label='Оформление выключено')
            self.status.set_xalign(0)
            self.status.set_line_wrap(True)
            self.outer.pack_start(self.status, False, False, 0)
            self.window.show_all()
            self.schedule()

        def check(self, label):
            widget = Gtk.CheckButton(label=label)
            widget.set_active(True)
            self.outer.pack_start(widget, False, False, 0)
            return widget

        def combo(self, label, values):
            row = Gtk.Box(spacing=10)
            text = Gtk.Label(label=label)
            text.set_xalign(0)
            row.pack_start(text, True, True, 0)
            widget = Gtk.ComboBoxText()
            for value in values:
                widget.append_text(value)
            widget.set_active(0)
            row.pack_end(widget, False, False, 0)
            self.outer.pack_start(row, False, False, 0)
            return widget

        def scale(self, label, lo, hi, step, default, digits):
            text = Gtk.Label(label=label)
            text.set_xalign(0)
            self.outer.pack_start(text, False, False, 0)
            widget = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, lo, hi, step)
            widget.set_digits(digits)
            widget.set_value(default)
            self.outer.pack_start(widget, False, False, 0)
            return widget

        def options(self):
            return (int(self.count.get_value()), self.speed.get_value(), self.palette.get_active_text(),
                    self.desktop_only.get_active(), self.snow.get_active(), self.bank.get_active(),
                    self.lights.get_active(), self.panel_mode.get_active_text(), self.duck.get_active(),
                    self.sparkles.get_active(), self.light_mode.get_active_text())

        def draw_preview(self, area, cr):
            w, h = area.get_allocated_width(), area.get_allocated_height()
            if w < 1 or h < 1:
                return False
            def color(hexcolor):
                cr.set_source_rgb(*(int(hexcolor[i:i+2],16)/255 for i in (1,3,5)))
            color('#203C43'); cr.paint()
            count, speed, palette, _, snow, bank, lights, panel_mode, duck, sparkles, light_mode = self.options()
            top = panel_mode == 'Панель сверху'
            edge = 18 if top else h-18
            color('#30484B'); cr.rectangle(0,0 if top else edge,w,18); cr.fill()
            color('#DCE7DE'); cr.select_font_face('Sans'); cr.set_font_size(15)
            cr.move_to(max(10,w/2-77),h/2); cr.show_text('a little winter magic')
            panel = (edge,0,w,'top' if top else 'bottom')
            groups = decorations(w,h,self.preview_flakes,bank,lights,panel,time.monotonic(),True,duck,sparkles,light_mode)
            for shade, group in zip(SNOW+TRIM+PALETTES[palette]+DUCK,groups):
                color(shade)
                for r in group:
                    cr.rectangle(r.x,r.y,r.width,r.height)
                cr.fill()
            return False

        def toggle(self, *_):
            if self.enabled:
                self.enabled = False
                self.overlay.hide()
                self.start.set_label('Включить оформление')
                self.status.set_text('Оформление выключено')
                return
            try:
                if self.overlay is None:
                    self.overlay = SnowX11()
                self.enabled = True
                self.start.set_label('Выключить оформление')
                self.status.set_text('Включено • сверните окно, чтобы увидеть рабочий стол.')
            except (RuntimeError, OSError) as exc:
                self.status.set_text(str(exc))

        def schedule(self):
            self.timer = GLib.timeout_add(125 if self.economy.get_active() else 66, self.tick)

        def tick(self):
            self.timer = 0
            now = time.monotonic(); dt = min(now-self.last,.25); self.last = now
            count, speed, palette, desktop_only, snow, bank, lights, panel_mode, duck, sparkles, light_mode = self.options()
            if self.preview is not None and self.window.get_window() is not None:
                if not (self.window.get_window().get_state() & Gdk.WindowState.ICONIFIED):
                    advance(self.preview_flakes, max(12,count//4) if snow else 0,
                            self.preview.get_allocated_width(),self.preview.get_allocated_height(),dt,speed*.55)
                    self.preview.queue_draw()
            if self.enabled:
                try:
                    self.overlay.frame(min(100,count) if self.economy.get_active() else count,speed,palette,desktop_only,dt,snow,bank,lights,panel_mode,duck,sparkles,light_mode)
                    message = 'Оформление включено • закройте окно для выхода.' if self.overlay.visible else 'Включено • сверните программы, чтобы увидеть декор.'
                    if self.overlay.panel is None and panel_mode == 'Авто' and bank:
                        message += ' Панель не найдена: снег у края экрана.'
                    if self.status.get_text() != message:
                        self.status.set_text(message)
                except (RuntimeError,OSError) as exc:
                    self.enabled = False
                    self.overlay.close(); self.overlay = None
                    self.start.set_label('Включить оформление')
                    self.status.set_text('Остановлено: '+str(exc))
            self.schedule()
            return False

        def close(self, *_):
            self.enabled = False
            if self.timer:
                GLib.source_remove(self.timer)
                self.timer = 0
            if self.overlay:
                self.overlay.close()
            Gtk.main_quit()

    app = App()
    Gtk.main()


if __name__ == '__main__':
    main()
