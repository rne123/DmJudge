"""디맥 결과 화면(JUDGEMENT DETAILS) 숫자 읽기.

전체 화면 한 장(BGR)을 받아, 결과 화면이면 [MAX 100%, 90%, 80%, ..., 10%, 1%, BREAK] 12개 숫자를 돌려준다.
- 글자 모양 표본: 사용자 1080p 결과 화면 6장에서 딴 숫자 97개 (줄마다 색이 달라도 '밝고 진한 색' 픽셀로 분리)
- 다른 해상도는 높이를 1080으로 맞추고 가운데 16:9 영역을 쓴다 (보더리스/전체 화면 기준)
- 결과 화면 판별: 정해진 12줄 위치에 숫자가 있고, 숫자 오른쪽 끝이 나란하고, 모든 글자가 표본과 충분히 닮았을 때만
"""
from __future__ import annotations

import base64
import zlib

import cv2
import numpy as np

_BLOB = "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"
_raw = zlib.decompress(base64.b64decode(_BLOB))
_N = 97
_DIG = np.frombuffer(_raw[:_N], np.uint8).astype(int)
_TMP = np.frombuffer(_raw[_N:], np.uint8).reshape(_N, 18, 12).astype(np.float32) / 255.0

# 1080p 기준 숫자 칸 (x 300~432, 줄 시작 y = 286 + 30*i, 글자 높이 약 19)
X0, X1, Y0, Y1 = 300, 432, 275, 645
ROW_Y = [286 + 30 * i for i in range(12)]
SURE = 12.0          # 색에 기준을 맞춰 읽을 때 2등 숫자와의 여유 (사진 210장 x 색 9가지: 잘못 읽은 것은 모두 11.4 아래)
MAX_DIST = 60.0      # 표본과의 차이(픽셀 합, 216칸 중) — 이보다 크면 숫자가 아님


def to_1080(frame):
    """전체 화면을 높이 1080, 가운데 16:9로 맞춘다"""
    h, w = frame.shape[:2]
    gw = int(round(h * 16 / 9))
    x = max(0, (w - gw) // 2)
    if gw <= w + 2:
        g = frame[:, x:x + gw]
    else:                                         # 16:10 등 세로가 긴 화면: 게임은 위아래에 검은 띠를 두고 16:9로 나옴
        gh = int(round(w * 9 / 16))
        g = frame[(h - gh) // 2:(h - gh) // 2 + gh]
    if g.shape[0] != 1080:
        g = cv2.resize(g, (1920, 1080), interpolation=cv2.INTER_AREA if g.shape[0] > 1080 else cv2.INTER_LINEAR)
    return g


V_MIN, S_MIN = 150, 110
# 게임이 숫자마다 정해 둔 색 (색조, 진하기, 밝기). 저장된 결과 사진 81장으로 잼
ROW_INK = [(23, 248, 253), (22, 237, 251), (20, 222, 250), (17, 204, 247), (13, 186, 245), (7, 160, 242),
           (178, 145, 240), (171, 163, 238), (167, 178, 234), (164, 188, 233), (164, 189, 234), (1, 252, 178)]
BOX_INK = [(24, 255, 255), (162, 154, 255), (4, 213, 253)]      # MAX 100%, MAX 1~90%, BREAK


def _mask(hsv, ink=None):
    """숫자 글자만 남긴 그림. ink가 있으면 기준을 지금 화면에 나온 그 색에 맞춤: HDR·그래픽카드 색 설정·게임 필터로
    화면이 어둡거나 옅은 PC (BREAK는 밝기가 178뿐이라 16%만 어두워도 고정 기준으로는 못 읽었음, 2026-12-29). 그 색이 없으면 None"""
    s, v = hsv[..., 1], hsv[..., 2]
    if ink is None:
        return ((v > V_MIN) & (s > S_MIN)).astype(np.uint8)
    h0, s0, v0 = ink
    d = np.abs(hsv[..., 0].astype(int) - h0)
    on = (np.minimum(d, 180 - d) <= 8) & (s >= 45) & (v >= 60)
    a, b = s[on].astype(int), v[on].astype(int)
    if len(a) < 40:
        return None
    k = np.argsort(a * b)[-40:]                    # 글자 속 (가장 진하고 밝은 40칸)
    return ((v > np.median(b[k]) * V_MIN / v0) & (s > np.median(a[k]) * S_MIN / s0)).astype(np.uint8)


def _classify(t, sure=False):
    """(숫자, 표본과의 차이). sure: 다른 숫자와도 비슷하면 차이를 크게 돌려줘서 안 읽게 함"""
    d = np.abs(_TMP - t).sum(axis=(1, 2))
    i = int(np.argmin(d))
    if sure and d[_DIG != _DIG[i]].min() - d[i] < SURE:
        return int(_DIG[i]), 1e9
    return int(_DIG[i]), float(d[i])


def _split_wide(r, gs):
    """저해상도를 키운 화면에서 붙어 버린 글자(예: '20')를 가장 얇은 세로줄에서 나눈다"""
    out = []
    for x, y, w, h in gs:
        k = int(round(w / 14.0))
        if w <= 17 or k < 2:
            out.append((x, y, w, h))
            continue
        cols = r[y:y + h, x:x + w].sum(0).astype(float)
        cuts = []
        for j in range(1, k):
            c = int(round(w * j / k))
            lo, hi = max(1, c - 4), min(w - 1, c + 5)
            cuts.append(lo + int(np.argmin(cols[lo:hi])))
        edges = [0] + cuts + [w]
        for a, b in zip(edges[:-1], edges[1:]):
            sub = r[y:y + h, x + a:x + b]
            ys = np.where(sub.any(1))[0]
            if len(ys):
                out.append((x + a, y + int(ys[0]), b - a, int(ys[-1] - ys[0] + 1)))
    return out


def read(frame, need_1080=True):
    """결과 화면이면 12개 숫자 리스트, 아니면 None"""
    im = to_1080(frame) if need_1080 else frame
    hsv = cv2.cvtColor(im[Y0:Y1, X0:X1], cv2.COLOR_BGR2HSV)
    v = _read_rows(hsv, [None] * 12)
    return v if v is not None else _read_rows(hsv, ROW_INK)


def _read_rows(hsv, inks):
    out, rights = [], []
    for y, ink in zip(ROW_Y, inks):
        a, b = y - Y0 - 3, y - Y0 + 22
        r = _mask(hsv[a:b], ink)
        if r is None or r.sum() < 20:
            return None
        n, lab, st, _ = cv2.connectedComponentsWithStats(r, 8)
        gs = sorted((st[i, 0], st[i, 1], st[i, 2], st[i, 3]) for i in range(1, n) if st[i, 4] >= 6)
        gs = _split_wide(r, gs)
        if not gs or len(gs) > 5:
            return None
        val = 0
        for x, yy, w, h in gs:
            if not (14 <= h <= 22) or w > 16:
                return None
            t = cv2.resize(r[yy:yy + h, x:x + w] * 255, (12, 18), interpolation=cv2.INTER_AREA).astype(np.float32) / 255.0
            dgt, dist = _classify(t, ink is not None)
            if dist > MAX_DIST:
                return None
            val = val * 10 + dgt
        out.append(val)
        rights.append(gs[-1][0] + gs[-1][2])
    if max(rights) - min(rights) > 4:          # 숫자 오른쪽 끝이 나란해야 결과 화면
        return None
    if out[0] == 0:
        return None
    return out


# 미션 모드 결과 화면: 왼쪽에 JUDGEMENT DETAILS가 없고, 오른쪽 원 둘레에 MAX 100% / MAX 1~90% / BREAK 세 숫자만 있다.
# 1080p 기준 각 숫자 칸 (x0, y0, x1, y1)과 고정된 쪽 끝 x: 양수 = 오른쪽 끝(숫자가 왼쪽으로 늘어남),
# 음수 = 왼쪽 끝(숫자가 오른쪽으로 늘어남). MAX 100%는 왼쪽 끝이 1111 근처로 고정 (1204 / 992 / 572 화면으로 확인)
MISSION_BOX = [(1060, 480, 1215, 522, -1111),    # MAX 100%  (노란 글자, 왼쪽 맞춤)
               (1700, 480, 1825, 522, 1810),     # MAX 1~90% (분홍 글자, 오른쪽 맞춤)
               (1560, 300, 1675, 340, 1662)]     # BREAK     (빨간 글자)


STAR_GAP = 24      # 숫자 한 칸이 19쯤 (1080p)


def _split_glued(m, gs):
    """붙어 버린 숫자를 나눔: 오픈매치 글꼴은 4가 잇달아 나오면 가로줄이 맞닿아 한 글자로 보임 (1446의 446. 2026-12-30)"""
    out = []
    for x, y, w, h in gs:
        k = int(round(w / (0.76 * h)))                  # 숫자 한 칸의 폭 = 높이의 0.76배
        if w <= 22 or k < 2:
            out.append((x, y, w, h))
            continue
        cols = m[y:y + h, x:x + w].sum(0).astype(float)
        cuts = []
        for j in range(1, k):
            c = int(round(w * j / k))
            lo, hi = max(1, c - 3), min(w - 1, c + 4)
            near = np.abs(np.arange(lo, hi) - c) * 0.01     # 똑같이 얇으면 가운데 쪽
            cuts.append(lo + int(np.argmin(cols[lo:hi] + near)))
        for a, b in zip([0] + cuts, cuts + [w]):
            ys = np.where(m[y:y + h, x + a:x + b].any(1))[0]
            xs = np.where(m[y:y + h, x + a:x + b].any(0))[0]
            if len(ys):
                out.append((x + a + int(xs[0]), y + int(ys[0]), int(xs[-1] - xs[0] + 1), int(ys[-1] - ys[0] + 1)))
    return out


def _read_box(im, box, strict=False, ink=None, tall=(20, 28)):
    """strict: 숫자 줄에 숫자가 아닌 진한 색(반짝이 효과)이 걸려 있으면 안 읽음 (안 하면 903이 90으로 읽힘)"""
    x0, y0, x1, y1, right = box
    hsv = cv2.cvtColor(im[y0:y1, x0:x1], cv2.COLOR_BGR2HSV)
    m = _mask(hsv, ink)
    if m is None:
        return None
    n, lab, st, _ = cv2.connectedComponentsWithStats(m, 8)
    gs = sorted((st[i, 0], st[i, 1], st[i, 2], st[i, 3]) for i in range(1, n)
                if st[i, 4] >= 20 and tall[0] <= st[i, 3] <= tall[1])          # 글자 높이 23~24 (밑줄·띠는 뺌)
    if not gs or len(gs) > 5:
        return None
    if strict:
        a, b = min(g[1] for g in gs), max(g[1] + g[3] for g in gs)
        # 숫자에서 한 글자 넘게(STAR_GAP) 떨어진 것은 숫자를 가린 것이 아님: 풀콤보 때 도는 별이 BREAK 0의 두 칸 왼쪽에 걸려 판이 통째로 빠졌음 (2026-12-30)
        l, r = gs[0][0] - STAR_GAP, gs[-1][0] + gs[-1][2] + STAR_GAP
        if sum(int(st[i, 4]) for i in range(1, n) if st[i, 1] < b and st[i, 1] + st[i, 3] > a and st[i, 0] < r and st[i, 0] + st[i, 2] > l) > sum(
                int(st[i, 4]) for i in range(1, n) if st[i, 4] >= 20 and tall[0] <= st[i, 3] <= tall[1]) + 20:
            return None
    if right >= 0:
        if abs(x0 + gs[-1][0] + gs[-1][2] - right) > 6:            # 오른쪽 끝이 제자리여야 결과 화면
            return None
    elif abs(x0 + gs[0][0] + right) > 6:                          # 왼쪽 끝이 제자리여야 결과 화면
        return None
    glued = len(gs)
    gs = _split_glued(m, gs)
    glued = len(gs) != glued
    if len(gs) > 5:
        return None
    val = 0
    for x, y, w, h in gs:
        if w > 22 or not tall[0] - 1 <= h <= tall[1]:
            return None
        t = cv2.resize(m[y:y + h, x:x + w] * 255, (12, 18), interpolation=cv2.INTER_AREA).astype(np.float32) / 255.0
        dgt, dist = _classify(t, ink is not None or glued)      # 나눈 글자는 다른 숫자와 헷갈리면 안 읽음
        if dist > 40.0:
            return None
        val = val * 10 + dgt
    return val


# 오픈매치 결과 화면: 미션과 같은 원 둘레 세 숫자인데 왼쪽에 있음 (2026-12-24 실제 화면으로 잰 자리)
OPEN_BOX = [(5, 432, 124, 469, -21),              # MAX 100%  (왼쪽 맞춤)
            (609, 432, 734, 469, 718),            # MAX 1~90% (오른쪽 맞춤)
            (469, 250, 584, 287, 572)]            # BREAK
# 둘이 친 방: 왼쪽이 나, 오른쪽이 상대. 한 명일 때 자리에서 100픽셀 오른쪽 (2026-12-30 실제 화면).
# 숫자가 올라가는 동안은 글자가 작으므로(높이 18~20) 다 올라간 크기(24~25)만 읽음
OPEN2_BOX = [(105, 432, 224, 469, -121), (709, 432, 834, 469, 818), (569, 250, 684, 287, 672)]


# 일반 결과 화면 가운데 원 둘레의 세 숫자: 왼쪽 표(JUDGEMENT DETAILS)보다 1초 넘게 먼저 나옴.
# 결과 화면을 빨리 넘기면 표는 못 읽으므로(2026-12-25: 표가 나오고 0.4초 만에 넘김) 그때 대신 씀 (저장된 결과 사진으로 잰 자리)
FREE_BOX = [(590, 352, 715, 389, -612),           # MAX 100%  (왼쪽 맞춤)
            (1200, 352, 1325, 389, 1309),         # MAX 1~90% (오른쪽 맞춤)
            (1060, 170, 1175, 207, 1162)]         # BREAK


def _read_boxes(frame, boxes, need_1080, strict=False, tall=(20, 28)):
    im = to_1080(frame) if need_1080 else frame
    for inks in ((None,) * 3, BOX_INK):
        out = []
        for box, ink in zip(boxes, inks):
            v = _read_box(im, box, strict, ink, tall)
            if v is None:
                break
            out.append(v)
        if len(out) == 3 and out[0]:
            return out
    return None


def read_open(frame, need_1080=True):
    """오픈매치 결과 화면이면 [MAX 100%, MAX 1~90%, BREAK] 3개 숫자, 아니면 None"""
    im = to_1080(frame) if need_1080 else frame
    return _read_boxes(im, OPEN_BOX, False, strict=True) or _read_boxes(im, OPEN2_BOX, False, strict=True, tall=(22, 28))


def read_center(frame, need_1080=True):
    """일반 결과 화면 가운데의 [MAX 100%, MAX 1~90%, BREAK] 3개 숫자, 아니면 None"""
    return _read_boxes(frame, FREE_BOX, need_1080, strict=True)


def read_mission(frame, need_1080=True):
    """미션 모드 결과 화면이면 [MAX 100%, MAX 1~90%, BREAK] 3개 숫자, 아니면 None
    (90%·80% … 단계별 개수는 화면에 없음 — 영점 보정에는 'MAX 100% 아닌 개수'만 있으면 됨)"""
    return _read_boxes(frame, MISSION_BOX, need_1080, strict=True)


# ------------------------------------------------------------ 게임이 직접 써 준 버튼
# 일반 결과 화면 왼쪽 위 'N BUTTON TUNES'의 큰 숫자. 노트·키로 짐작한 버튼이 맞는지 확인하는 정답으로 씀.
# 저장된 결과 사진 330장: 맞는 숫자 1.0, 다른 숫자 0.67 아래 (720p·900p·1440p로 줄이고 늘려도 같음)
_BBLOB = "eNqtlUGu3CAQRLFYsOQIXCE34FrZ4dzMOUnIDcjOkSw6XVUzY4/+JD/S/16gecY01V0NE8L7T9sxZlt9XIxQCFHQCFlghEKIgkZIAiMUQrQfgPobkKwA7CegTMBi3wF1ByT7BmgDkOfisFgH1AMQbQW0AcgWHHweUA9AtA3gyTj4vIPPA4ph8WJ4esE4nyAI8hUSxgMJV6a9MLlQPhU++EghZG8voRCQ6i5YCYMwHyrqCPQy/A2muqRjTM+Azdx/+WsmUftVxxQMAp2jttobPvgSjAGTMWCdqk5XDyrLoe58D7TmKYDDV/RFyD20w1+zyetEX0ej3kZtWULbtWCZr0JlIoEZ3E/HZ3jHQNUuyasShdvFV/OH0t1OIU/z7XhzjDUfX82Ps8RRzjUak96axcPS2UGmug2PvPm1EG1gJ7fNZSVX5nv4AUwAnsvGc5ksEIaHIpQrPD6LWlMZALb5a+eMszug2G+lZtLWKfS4exbPJlcPdqa1M+F5luIDT7ydjJ3lY0krGz9Tx6JNKxUkyZE2Lw0+sD2yiGhLXlwdv3hRbWjlcvwLuCZoDfraBvvaC8IaVF6Q9xpM1WB71KARNHPTZvyg2C9DaI82YCOvyg3d6XHdw6QblZ4KTk/vBt/cvlu/JjnXkJx3SGeH2FqRjxXaSCFScLOxPq6nTomH/kTk3H9cln8ATqqM7w=="
BTN_AT = (78, 28, 52, 68)                         # 숫자 칸 (1080p 기준 x, y, 폭, 높이)
_BTN = None


def read_button(frame, need_1080=True):
    """일반 결과 화면에 적힌 버튼 '4B' / '5B' / '6B' / '8B'. 글자가 없거나 가렸거나 확실하지 않으면 None"""
    global _BTN
    x, y, w, h = BTN_AT
    if _BTN is None:
        t = np.unpackbits(np.frombuffer(zlib.decompress(base64.b64decode(_BBLOB)), np.uint8))[:4 * w * h].reshape(4, h, w)
        k3, k7 = np.ones((3, 3), np.uint8), np.ones((7, 7), np.uint8)
        _BTN = [(b, cv2.erode(q, k3) > 0, cv2.dilate(q, k7) > cv2.dilate(q, k3)) for b, q in zip(("4B", "5B", "6B", "8B"), t)]
    a = (to_1080(frame) if need_1080 else frame)[y:y + h, x:x + w].min(axis=2)
    top = float(np.percentile(a, 95))                    # 글자의 흰색: 어둡게 나오는 화면이면 기준도 같은 만큼 낮춤
    a = a >= (170 if top >= 200 or top < 90 else top * 0.67)
    s = sorted((float(a[on].mean()) * float((~a[off]).mean()), b) for b, on, off in _BTN)      # 글자 자리는 희고 바로 둘레는 안 흼
    return s[-1][1] if s[-1][0] >= 0.9 and s[-2][0] <= 0.8 else None


# ------------------------------------------------------------ 래더 결과 (라운드 점수만 나옴)
# 래더 대기 화면: 가운데 위부터 라운드마다 빨간 'ROUND n' 띠 → 곡 제목 → 왼쪽(내) 점수 / 오른쪽(상대) 점수.
# 점수는 가는 흰 글자(결과 화면 숫자와 글꼴이 달라 따로 표본: Lato 계열 글꼴 10개 + 실제 화면에서 딴 9개)
_LBLOB = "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"
_lraw = zlib.decompress(base64.b64decode(_LBLOB))
_LN = 19
_LDIG = np.frombuffer(_lraw[:_LN], np.uint8).astype(int)
_LTMP = np.frombuffer(_lraw[_LN:], np.uint8).reshape(_LN, 18, 12).astype(np.float32) / 255.0
L_BAR_X = (805, 1115)           # ROUND 띠 가로 범위 (1080p)
L_SCORE_X = (680, 872)          # 왼쪽 플레이어 점수 칸 (오른쪽 끝 약 857)
L_SCORE_RIGHT = 857
R_SCORE_X = (1048, 1240)        # 오른쪽 플레이어 점수 칸 (왼쪽 끝 약 1063)
R_SCORE_LEFT = 1063
L_SCORE_DY = (100, 170)         # ROUND 띠 위쪽에서 점수 줄까지 (첫 화면 기준 띠 126 → 숫자 244~276)
L_LABEL_DY = (82, 112)          # WIN / LOSE 글자 (점수 바로 위, 색 있는 글자)


def _classify_l(t):
    d = np.abs(_LTMP - t).sum(axis=(1, 2))
    best = {}
    for dg, dd in zip(_LDIG, d):
        best[int(dg)] = min(best.get(int(dg), 1e9), float(dd))
    r = sorted(best.items(), key=lambda kv: kv[1])
    return r[0][0], r[0][1], r[1][1] - r[0][1]        # 숫자, 차이, 2등과의 차이


def _round_bars(im):
    """빨간 ROUND 띠들의 위쪽 y (위→아래)"""
    x0, x1 = L_BAR_X
    hsv = cv2.cvtColor(im[:, x0:x1], cv2.COLOR_BGR2HSV)
    red = ((hsv[..., 0] <= 8) | (hsv[..., 0] >= 172)) & (hsv[..., 1] > 150) & (hsv[..., 2] > 150)
    row = red.mean(axis=1) > 0.6
    bars, y = [], 0
    while y < len(row):
        if row[y]:
            y0 = y
            while y < len(row) and row[y]:
                y += 1
            if 14 <= y - y0 <= 40:
                bars.append(y0)
        y += 1
    return bars


def _read_lscore(im, by, side="L"):
    """side L = 왼쪽 플레이어(숫자 오른쪽 맞춤), R = 오른쪽 플레이어(숫자 왼쪽 맞춤)"""
    x0, x1 = L_SCORE_X if side == "L" else R_SCORE_X
    a, b = by + L_SCORE_DY[0], by + L_SCORE_DY[1]
    if b > im.shape[0]:
        return None
    hsv = cv2.cvtColor(im[a:b, x0:x1], cv2.COLOR_BGR2HSV)
    m = ((hsv[..., 2] > 190) & (hsv[..., 1] < 60)).astype(np.uint8)
    n, lab, st, _ = cv2.connectedComponentsWithStats(m, 8)
    gs = sorted((st[i, 0], st[i, 1], st[i, 2], st[i, 3]) for i in range(1, n)
                if st[i, 4] >= 20 and 26 <= st[i, 3] <= 38)
    if not gs or len(gs) > 7:
        return None
    if side == "L" and abs(x0 + gs[-1][0] + gs[-1][2] - L_SCORE_RIGHT) > 8:      # 오른쪽 끝이 제자리
        return None
    if side == "R" and abs(x0 + gs[0][0] - R_SCORE_LEFT) > 8:                    # 왼쪽 끝이 제자리
        return None
    ys = [g[1] for g in gs]
    if max(ys) - min(ys) > 4:                                    # 한 줄
        return None
    val = 0
    for x, y, w, h in gs:
        if w > 26:
            return None
        t = cv2.resize(m[y:y + h, x:x + w] * 255, (12, 18), interpolation=cv2.INTER_AREA).astype(np.float32) / 255.0
        dgt, dist, gap = _classify_l(t)
        if dist > 40.0 or gap < 8.0:                             # 확실하지 않으면 안 읽음
            return None
        val = val * 10 + dgt
    # 점수 위의 WIN / LOSE 글자(색 있는 글자)가 있어야 결과
    la, lb = by + L_LABEL_DY[0], by + L_LABEL_DY[1]
    lx0, lx1 = (790, L_SCORE_RIGHT + 4) if side == "L" else (R_SCORE_LEFT - 4, R_SCORE_LEFT + 75)
    h2 = cv2.cvtColor(im[la:lb, lx0:lx1], cv2.COLOR_BGR2HSV)
    if ((h2[..., 1] > 120) & (h2[..., 2] > 150)).mean() < 0.05:
        return None
    return val


def read_ladder(frame, need_1080=True):
    """래더 대기 화면에서 가장 아래(가장 최근) 라운드의 두 플레이어 점수.
    {"L": 내 점수, "R": 상대 점수 또는 None, "round", "bar_y"} 또는 None. 왼쪽이 늘 내 점수다.
    내 점수를 못 읽었으면 상대 점수가 보여도 읽지 못한 것으로 친다 (다음 화면에서 다시 읽음)."""
    im = to_1080(frame) if need_1080 else frame
    bars = _round_bars(im)
    for k in range(len(bars) - 1, -1, -1):
        vl = _read_lscore(im, bars[k], "L")
        vr = _read_lscore(im, bars[k], "R")
        vl = vl if vl is not None and 0 < vl <= 1000000 else None
        vr = vr if vr is not None and 0 < vr <= 1000000 else None
        if vl is None and vr is not None:
            return None
        if vl is not None:
            return {"L": vl, "R": vr, "round": k + 1, "bar_y": bars[k]}
    return None


# ------------------------------------------------------------ 플레이 화면의 판정 종류 (래더·버서스)
# 래더·버서스 플레이 화면의 정보 패널: 위에 빨간 'ROUND n' 띠(폭 약 440), 원 아래에 'HARD JUDGEMENT' 빨간 띠 (하드일 때).
# 패널 위치는 기어 위치에 따라 다름 (기어 가운데 → 패널 왼쪽 x 80, 기어 오른쪽 → 패널 가운데 x 740, 기어 왼쪽 → 오른쪽)
JB_BAR_Y = (100, 160)                # ROUND 띠 세로 범위
JB_BADGE_DX = (125, 315)             # 패널 왼쪽 끝에서 판정 띠 가로 범위
JB_BADGE_Y = (670, 694)


def _hsv_frac(im, x0, y0, x1, y1):
    h = cv2.cvtColor(im[y0:y1, x0:x1], cv2.COLOR_BGR2HSV)
    red = ((h[..., 0] <= 8) | (h[..., 0] >= 165)) & (h[..., 1] > 120) & (h[..., 2] > 120)
    wh = (h[..., 1] < 60) & (h[..., 2] > 200)
    return red, wh


def read_judge_badge(frame, need_1080=True):
    """래더·버서스 플레이 화면이면 'hard'(빨간 HARD JUDGEMENT 띠) / 'max'(자홍 MAX JUDGEMENT 띠) /
    'normal'(띠가 없음) / 'other'(모르는 색 띠), 아니면 None"""
    im = to_1080(frame) if need_1080 else frame
    y0, y1 = JB_BAR_Y
    red, wh = _hsv_frac(im, 0, y0, im.shape[1], y1)
    col = red[:10].mean(axis=0) > 0.5                    # 띠 맨 위 10줄(글자 없는 곳)로 띠의 가로 범위를 찾음
    runs, x = [], 0
    while x < len(col):                                  # 빨간 열이 이어진 구간 = ROUND 띠 후보
        if col[x]:
            xs = x
            while x < len(col) and col[x]:
                x += 1
            if 380 <= x - xs <= 500:
                runs.append((xs, x))
        x += 1
    found = None
    for xs, xe in runs:
        pw = wh[:, xs:xe].mean()
        if not (0.02 <= pw <= 0.2):                      # 띠 안에 흰 글자(ROUND n)
            continue
        bx0, bx1 = xs + JB_BADGE_DX[0], xs + JB_BADGE_DX[1]
        hb = cv2.cvtColor(im[JB_BADGE_Y[0]:JB_BADGE_Y[1], bx0:bx1], cv2.COLOR_BGR2HSV)
        sat = (hb[..., 1] > 120) & (hb[..., 2] > 120)
        w2 = ((hb[..., 1] < 60) & (hb[..., 2] > 200)).mean()
        if sat.mean() > 0.45 and 0.05 <= w2 <= 0.35:             # 색 띠 + 흰 글자
            hue = float(np.median(hb[..., 0][sat]))
            if hue <= 8 or hue >= 165:
                return "hard"                                     # HARD JUDGEMENT = 빨강
            if 138 <= hue <= 162:
                return "max"                                      # MAX JUDGEMENT = 자홍
        if sat.mean() < 0.08:
            return "normal"                                       # 노멀은 띠 자체가 없음
        found = "other"
    return found


def summary(vals):
    """(전체 노트, MAX 100% 아닌 개수(BREAK 제외), BREAK)
    vals = 일반 결과 화면 12개 [100%, 90% … 1%, BREAK] 또는 미션·오픈매치 결과 화면 3개 [100%, 1~90%, BREAK]"""
    if len(vals) == 3:
        return sum(vals), vals[1], vals[2]
    return sum(vals), sum(vals[1:11]), vals[11]
