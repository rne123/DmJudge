"""게임 창이 화면 앞에 보이는지 (결과 화면을 읽기 직전에만 확인. 창 제목·위치만 보고 게임 메모리는 읽지 않음)"""
import ctypes
import os
from ctypes import wintypes as wt

TITLE = "DJMAX RESPECT V"


def _api():
    u = ctypes.WinDLL("user32", use_last_error=True)
    u.GetTopWindow.argtypes, u.GetTopWindow.restype = [wt.HWND], wt.HWND
    u.GetWindow.argtypes, u.GetWindow.restype = [wt.HWND, wt.UINT], wt.HWND
    u.GetForegroundWindow.argtypes, u.GetForegroundWindow.restype = [], wt.HWND
    u.IsWindowVisible.argtypes = u.IsIconic.argtypes = [wt.HWND]
    u.GetWindowRect.argtypes = [wt.HWND, ctypes.POINTER(wt.RECT)]
    u.GetWindowTextW.argtypes = [wt.HWND, wt.LPWSTR, ctypes.c_int]
    u.GetClassNameW.argtypes = [wt.HWND, wt.LPWSTR, ctypes.c_int]
    u.GetWindowLongW.argtypes = [wt.HWND, ctypes.c_int]
    u.GetWindowThreadProcessId.argtypes = [wt.HWND, ctypes.POINTER(wt.DWORD)]
    return u


_u = None


def is_game(u, h):
    """게임 창인가. 스팀의 게임 폴더를 연 탐색기 창도 제목이 똑같아서 창 종류까지 봄"""
    b = ctypes.create_unicode_buffer(256)
    if u.GetWindowTextW(h, b, 256) <= 0 or b.value.strip() != TITLE:
        return False
    u.GetClassNameW(h, b, 256)
    return b.value not in ("CabinetWClass", "ExploreWClass")


def _cloaked(h):
    v = ctypes.c_int(0)
    try:
        ctypes.windll.dwmapi.DwmGetWindowAttribute(wt.HWND(h), 14, ctypes.byref(v), 4)
    except Exception:
        return False
    return v.value != 0


def game_in_front():
    """게임 창이 맨 앞이거나, 다른 창에 안 가려져 있으면 True.
    알탭해서 보던 인터넷 글의 결과 사진을 내 점수로 읽던 문제 (2026-12-24 래더) 때문에 만듦.
    분석기 창과 클릭이 통과하는 겹침 창은 가린 것으로 치지 않음. 게임 창이 없으면(꺼짐) False."""
    global _u
    try:
        if _u is None:
            _u = _api()
        fg = _u.GetForegroundWindow()
        if fg and is_game(_u, fg):
            return True
        mine = {os.getpid(), os.getppid()}
        above = []
        h = _u.GetTopWindow(None)
        for _ in range(3000):
            if not h:
                break
            if _u.IsWindowVisible(h):
                rc = wt.RECT()
                _u.GetWindowRect(h, ctypes.byref(rc))
                if is_game(_u, h):
                    if _u.IsIconic(h):
                        return False
                    w, y = rc.right - rc.left, (rc.top + rc.bottom) // 2
                    for i in (1, 2, 3):
                        x = rc.left + w * i // 4
                        if any(a.left <= x < a.right and a.top <= y < a.bottom for a in above):
                            return False
                    return True
                pid = wt.DWORD(0)
                _u.GetWindowThreadProcessId(h, ctypes.byref(pid))
                if (pid.value not in mine and not _u.IsIconic(h) and not (_u.GetWindowLongW(h, -20) & 0x20)
                        and rc.right > rc.left and rc.bottom > rc.top and not _cloaked(h)):
                    above.append(rc)
            h = _u.GetWindow(h, 2)
        return False
    except Exception:
        return True


def front_kind():
    """지금 키보드를 받는 창: "game" / "mine" 디맥냥이 / "other". 모르면 "game" (game_in_front는 옆 모니터의 게임도 True라 따로 봄)"""
    global _u
    try:
        if _u is None:
            _u = _api()
        h = _u.GetForegroundWindow()
        if not h:
            return "other"
        if is_game(_u, h):
            return "game"
        pid = wt.DWORD(0)
        _u.GetWindowThreadProcessId(h, ctypes.byref(pid))
        return "mine" if pid.value in (os.getpid(), os.getppid()) else "other"
    except Exception:
        return "game"


def mine_over_game():
    """분석기 창이 게임 창보다 앞에 있으면 True. 뒤에 있으면 위치가 겹쳐도 결과 화면을 가리지 않음
    (2026-12-25: '항상 위에'를 끈 창이 게임 뒤에 있는데도 가린 것으로 보고 결과를 안 읽던 문제). 모르면 True"""
    global _u
    try:
        if _u is None:
            _u = _api()
        mine, over = {os.getpid(), os.getppid()}, False
        h = _u.GetTopWindow(None)
        for _ in range(3000):
            if not h:
                break
            if _u.IsWindowVisible(h):
                if is_game(_u, h):
                    return over
                pid = wt.DWORD(0)
                _u.GetWindowThreadProcessId(h, ctypes.byref(pid))
                if pid.value in mine and not _u.IsIconic(h) and not (_u.GetWindowLongW(h, -20) & 0x20):   # 클릭이 통과하는 겹침 창은 뺌
                    over = True
            h = _u.GetWindow(h, 2)
    except Exception:
        pass
    return True


def _covers(rc, w, h):
    return rc[0] <= 0 and rc[1] <= 0 and rc[2] >= w and rc[3] >= h


WIN_MIN = (1176, 664)      # 창 모드에서 결과 화면을 읽는 가장 작은 게임 화면. 이보다 작으면 숫자가 뭉개져 절반쯤 못 읽음 (저장된 결과 사진을 줄여 봄)


def window_ok(g):
    """창 모드인데 결과 화면까지 읽을 수 있는가: 충분히 크고, 화면 밖으로 안 나감. g = game_info()"""
    r = g["rect"]
    return bool(r and g["main"] and g["size"][0] >= WIN_MIN[0] and g["size"][1] >= WIN_MIN[1]
                and r[0] >= 0 and r[1] >= 0 and r[2] <= g["screen"][0] and r[3] <= g["screen"][1])


def why_unread(g, hid, monitor=0):
    """결과 화면을 못 읽은 까닭 중 지금 확인되는 것 하나 (안내 글). 모르면 None. g = game_info(), hid = 디맥냥이 창이 숫자를 가렸음"""
    if hid:
        return "방금 곡은 디맥냥이 창이 결과 숫자를 가려서 못 읽었어요. 디맥냥이 창을 옆으로 옮겨 주세요."
    if not g or g["min"] or g["full"] or monitor or window_ok(g):
        return None
    if not g["main"]:
        return "방금 곡은 게임이 주 모니터가 아닌 곳에 있어서 결과 화면을 못 읽었어요. 게임을 주 모니터로 옮겨 주세요."
    if g["size"][0] < WIN_MIN[0] or g["size"][1] < WIN_MIN[1]:
        return "방금 곡은 게임 창이 작아서 결과 화면을 못 읽었어요 (지금 %d×%d). %d×%d 이상으로 키워 주세요." % (tuple(g["size"]) + WIN_MIN)
    return "방금 곡은 게임 창이 화면 밖으로 나가 있어서 결과 화면을 못 읽었어요. 창을 화면 안으로 옮겨 주세요."


def game_box():
    """창 모드면 주 모니터에서 게임 화면이 차지하는 곳 (x0, y0, x1, y1). 화면을 꽉 채웠거나 모르거나 읽을 수 없는 창이면 None"""
    g = game_info(front=False)
    return g["rect"] if g and not g["min"] and not g["full"] and window_ok(g) else None


def game_handle():
    """게임 창 (최소화했거나 없으면 None)"""
    global _u
    if _u is None:
        _u = _api()
    h = _u.GetTopWindow(None)
    for _ in range(3000):
        if not h:
            return None
        if _u.IsWindowVisible(h) and is_game(_u, h):
            return None if _u.IsIconic(h) else h
        h = _u.GetWindow(h, 2)
    return None


def game_info(front=True):
    """튜토리얼용: 게임 창 상태 (창 제목과 위치만 봄). 못 찾으면 None.
    {front: 앞에 보임, min: 최소화, rect: 게임 화면이 차지하는 곳(주 모니터 기준), full: 주 모니터를 꽉 채움, main: 주 모니터에 있음}"""
    global _u
    try:
        if _u is None:
            _u = _api()
        _u.GetClientRect.argtypes = [wt.HWND, ctypes.POINTER(wt.RECT)]
        _u.ClientToScreen.argtypes = [wt.HWND, ctypes.POINTER(wt.POINT)]
        h = _u.GetTopWindow(None)
        for _ in range(3000):
            if not h:
                return None
            if _u.IsWindowVisible(h) and is_game(_u, h):
                w, y = _u.GetSystemMetrics(0), _u.GetSystemMetrics(1)
                if _u.IsIconic(h):
                    return {"front": False, "min": True, "rect": None, "full": False, "main": True, "size": (0, 0), "screen": (w, y)}
                c, p = wt.RECT(), wt.POINT(0, 0)
                _u.GetClientRect(h, ctypes.byref(c))
                _u.ClientToScreen(h, ctypes.byref(p))
                rc = (p.x, p.y, p.x + c.right, p.y + c.bottom)
                cx, cy = (rc[0] + rc[2]) // 2, (rc[1] + rc[3]) // 2
                return {"front": game_in_front() if front else None, "min": False, "rect": rc, "full": _covers(rc, w, y),
                        "main": 0 <= cx < w and 0 <= cy < y, "size": (c.right, c.bottom), "screen": (w, y)}
            h = _u.GetWindow(h, 2)
    except Exception:
        pass
    return None
