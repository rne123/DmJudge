"""다른 창에 가려진 게임 화면을 한 장 찍기 (윈도우의 창 캡처 기능 = OBS의 [창 캡처]와 같은 것. 2026-12-30)

결과 화면이 떠 있는데 알트탭했거나 디맥냥이 창이 숫자를 가렸을 때만 부른다. 게임 창의 그림만 윈도우에게 받으므로 다른 창 내용은
섞이지 않는다. 최소화한 창은 그림이 없어 못 찍음. 윈도우 10은 찍는 동안 창 둘레에 노란 테두리를 잠깐 그린다 (윈도우가 그리는 것)"""
import ctypes as C
import threading
import time
import uuid
from ctypes import wintypes as W

import numpy as np

P = C.c_void_p


class _Guid(C.Structure):
    _fields_ = [("b", C.c_ubyte * 16)]


class _Desc(C.Structure):                     # D3D11_TEXTURE2D_DESC
    _fields_ = [(n, C.c_uint) for n in "w h mip arr fmt sc sq usage bind cpu misc".split()]


class _Map(C.Structure):                      # D3D11_MAPPED_SUBRESOURCE
    _fields_ = [("p", P), ("row", C.c_uint), ("dep", C.c_uint)]


def _guid(s):
    return _Guid((C.c_ubyte * 16)(*uuid.UUID(s).bytes_le))


def _slot(p, i):
    return C.cast(p, C.POINTER(C.POINTER(P))).contents[i]


def _call(p, i, types, *a):
    """COM 물건 p의 i번째 함수. 실패하면 OSError"""
    hr = C.WINFUNCTYPE(C.c_long, P, *types)(_slot(p, i))(p, *a)
    if hr < 0:
        raise OSError("%d 0x%08X" % (i, hr & 0xffffffff))


def _void(p, i, types, *a):
    """답이 없는 함수"""
    C.WINFUNCTYPE(None, P, *types)(_slot(p, i))(p, *a)


def _free(p):
    if p and p.value:
        C.WINFUNCTYPE(C.c_ulong, P)(_slot(p, 2))(p)


def _as(p, s):
    """QueryInterface"""
    o, g = P(), _guid(s)
    _call(p, 0, (P, P), C.byref(g), C.byref(o))
    return o


def _factory(name, s):
    h, f, g = P(), P(), _guid(s)
    C.oledll.combase.WindowsCreateString(C.c_wchar_p(name), len(name), C.byref(h))
    try:
        C.oledll.combase.RoGetActivationFactory(h, C.byref(g), C.byref(f))
    finally:
        C.windll.combase.WindowsDeleteString(h)
    return f


def _close(p):
    c = _as(p, "30D5A829-7FA4-4026-83BB-D75BAE4EA99E")                 # IClosable
    try:
        _call(c, 6, ())
    finally:
        _free(c)


def grab(hwnd, wait=1.0):
    """창 하나의 그림 (BGR). wait초 안에 안 오면 None, 이 윈도우에서 안 되면 OSError"""
    C.windll.combase.RoInitialize(1)
    made, sess, pool = [], None, None

    def keep(p):
        made.append(p)
        return p
    try:
        dev, ctx, ins = P(), P(), P()
        C.oledll.d3d11.D3D11CreateDevice(None, 1, None, 0x20, None, 0, 7, C.byref(dev), None, C.byref(ctx))
        keep(dev)
        keep(ctx)
        dx = keep(_as(dev, "54ec77fa-1377-44e6-8c32-88fd5f44c84c"))        # IDXGIDevice
        C.oledll.d3d11.CreateDirect3D11DeviceFromDXGIDevice(dx, C.byref(ins))
        keep(ins)
        wd = keep(_as(ins, "A37624AB-8D5F-4650-9D3E-9EAE3D9BC670"))         # IDirect3DDevice

        f = keep(_factory("Windows.Graphics.Capture.GraphicsCaptureItem", "3628E81B-3CAC-4C60-B7F4-23CE0E0C3356"))
        item, size, g = P(), C.c_uint64(), _guid("79C3F95B-31F7-4EC2-A464-632EF5D30760")
        _call(f, 3, (P, P, P), P(hwnd), C.byref(g), C.byref(item))          # CreateForWindow
        keep(item)
        _call(item, 7, (P,), C.byref(size))
        if not (size.value & 0xffffffff and size.value >> 32):
            return None                                                     # 그림이 없는 창
        f = keep(_factory("Windows.Graphics.Capture.Direct3D11CaptureFramePool", "589B103F-6BBC-5DF5-A991-02E28B3B66D5"))
        pool = P()
        _call(f, 6, (P, C.c_int, C.c_int, C.c_uint64, P), wd, 87, 1, size, C.byref(pool))      # CreateFreeThreaded (BGRA)
        keep(pool)
        sess = P()
        _call(pool, 10, (P, P), item, C.byref(sess))                        # CreateCaptureSession
        keep(sess)
        # 마우스 화살표 없이, 윈도우 11에서는 노란 테두리도 없이. 옛 윈도우에는 이 기능이 없어 그냥 지나감
        for s in ("2C39AE40-7D2E-5044-804E-8B6799D4CF9E", "F2CDD966-22AE-5EA1-9596-3A289344C3BE"):
            try:
                _call(keep(_as(sess, s)), 7, (C.c_ubyte,), 0)
            except OSError:
                pass
        _call(sess, 6, ())                                                  # StartCapture
        t0, fr = time.perf_counter(), P()
        while not fr.value and time.perf_counter() - t0 < wait:
            _call(pool, 7, (P,), C.byref(fr))                               # TryGetNextFrame
            if not fr.value:
                time.sleep(0.004)
        if not fr.value:
            return None
        keep(fr)
        surf, tex, g = P(), P(), _guid("6f15aaf2-d208-4e89-9ab4-489535d34f9c")
        _call(fr, 6, (P,), C.byref(surf))
        keep(surf)
        _call(keep(_as(surf, "A9B3D012-3DF2-4EE3-B8D1-8695F457D3C1")), 3, (P, P), C.byref(g), C.byref(tex))
        keep(tex)

        # 그래픽카드의 그림을 읽을 수 있는 자리로 옮겨서 복사
        d, st, m = _Desc(), P(), _Map()
        _void(tex, 10, (P,), C.byref(d))
        d.usage, d.bind, d.cpu, d.misc, d.mip, d.arr = 3, 0, 0x20000, 0, 1, 1
        _call(dev, 5, (P, P, P), C.byref(d), None, C.byref(st))
        keep(st)
        _void(ctx, 47, (P, P), st, tex)
        _call(ctx, 14, (P, C.c_uint, C.c_uint, C.c_uint, P), st, 0, 1, 0, C.byref(m))
        try:
            a = np.ctypeslib.as_array(C.cast(m.p, C.POINTER(C.c_ubyte)), (d.h, m.row))
            return a[:, :d.w * 4].reshape(d.h, d.w, 4)[..., :3].copy()
        finally:
            _void(ctx, 15, (P, C.c_uint), st, 0)
    finally:
        for p in (sess, pool):
            if p and p.value:
                try:
                    _close(p)
                except OSError:
                    pass
        for p in reversed(made):
            _free(p)


def game_picture():
    """게임 화면 한 장 (창 모드면 테두리·제목 줄을 뺀 안쪽). 최소화했거나 게임이 없으면 None, 이 윈도우에서 안 되면 OSError"""
    from . import gamewin
    h = gamewin.game_handle()
    im = grab(h) if h else None
    if im is None:
        return None
    u, fr, c, p = C.windll.user32, W.RECT(), W.RECT(), W.POINT(0, 0)
    C.windll.dwmapi.DwmGetWindowAttribute(W.HWND(h), 9, C.byref(fr), 16)
    u.GetClientRect(W.HWND(h), C.byref(c)); u.ClientToScreen(W.HWND(h), C.byref(p))
    x, y = max(0, p.x - fr.left), max(0, p.y - fr.top)
    im = im[y:y + c.bottom, x:x + c.right]
    return im if im.shape[:2] == (c.bottom, c.right) and c.right >= 640 else None      # 찍는 사이에 창이 바뀜


class Peek:
    """따로 도는 줄에서 한 장씩: 캡처가 노트를 보는 일을 멈추지 않게"""

    def __init__(self):
        self.th, self.im, self.bad, self.none = None, None, 0, False

    def ask(self):
        if self.bad >= 3 or self.busy():
            return

        def work():
            try:
                im = game_picture()
                self.im, self.none, self.bad = im, im is None, 0
            except Exception:
                self.bad, self.none = self.bad + 1, True
                if self.bad == 3:
                    from .config import log_error
                    log_error("가려진 게임 화면 찍기")
        self.th = threading.Thread(target=work, daemon=True)
        self.th.start()

    def busy(self):
        return self.th is not None and self.th.is_alive()

    def take(self):
        im, self.im = self.im, None
        return im

    def works(self):
        """지금 이 방법으로 볼 수 있는지 (마지막에 찍은 것 기준)"""
        return self.bad < 3 and not self.none
