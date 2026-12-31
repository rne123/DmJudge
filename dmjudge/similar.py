"""닮은 곡: 채보 그래프(7축)에서 이 곡의 높은 축이 비슷한 안 친 곡 (상수 차이 2까지, 닮은 순서로). 닮은 곡이 없으면 이 곡의 주성향이 강한 곡.

- 채보 자료는 EZ2PATTERN(https://ez2pattern.kr)의 공개 자료. 사용자가 [자료 받기]를 누를 때만 받아 이 PC에만 저장하고(chartdb_user.json),
  프로그램에는 넣지 않는다. 받기만 하고 사용자의 기록은 보내지 않는다.
- 친 곡에 그 자료의 값이 없으면 우리가 읽은 노트로 같은 그래프를 만든다 (ours). 눈금은 SCALE.
- 곡의 상수와 이름은 우리 곡 목록(songs)에서."""
import collections
import json
import os
import time

import numpy as np

URL = "https://ez2pattern.kr/api/djmax/v2/songs.json"
AX = ("notes", "climax", "multi", "long", "side", "mayhem", "jack")
AX_NAME = ("노트", "순간", "동치", "롱", "사이드", "16분 외", "연타")
# 우리 지표 → 그 자료의 눈금 (버튼·축마다 최소제곱, 개발기준/도구/패턴성향/scales.py). 4B는 견줄 채보가 모자라 뺌
SCALE = {"5B": (11.95, 4.541, 23.44, 223.1, 802.9, 25.8, 66.88),
         "6B": (10.38, 4.629, 20.65, 171.4, 808.8, 27.61, 59.83),
         "8B": (10.83, 4.36, 18.08, 227.8, 279.9, 23.85, 41.72)}
FLOOR = 1.1                  # 상수 차이가 이만큼까지인 곡 (쉬운 쪽, 어려운 쪽 모두)
SHOW = 3                     # 한 줄에 보여 줄 곡 수: 윗줄은 상수가 같거나 높은 곡, 아랫줄은 낮은 곡
NEAR_PCT = 5                 # 같은 버튼 아무 두 채보 차이의 아래 5% 안이면 닮은 것
MORE_PCT = 10                # 닮은 곡이 있으면 이 안까지 이어서 보여 줌
# 주성향: 그래프 축으로 찾을 수 있는 것(안 친 곡에서)과 우리 패턴 이름으로만 아는 것(친 곡에서)
MAIN_AX = {"climax": "순간 밀도", "multi": "동시치기", "long": "롱노트", "side": "사이드", "jack": "연타"}
MAIN_TAG = ("trill", "stair", "dstair", "drrr", "ddak", "stream", "pillstream", "pill", "burger", "laser")
MIN_CHARTS = 8               # 친 채보가 이만큼은 있어야 어떤 패턴이 많은지 견줌

_DB = None


def path():
    from .config import app_dir
    return os.path.join(app_dir(), "chartdb_user.json")


def convert(raw):
    """받은 자료에서 쓰는 것만: [이름, 작곡가, BPM, 버튼, 난이도, 상수, 7축]"""
    out = []
    for s in raw:
        if s.get("isDeleted"):
            continue
        for b, ds in s["patterns"]["freestyle"].items():
            for d, p in ds.items():
                f = p and ((p.get("floor") or {}).get("vote") or {}).get("vArchive")
                g = p and p.get("groove")
                if not f or not g:
                    continue
                out.append([str(s["name"]["ko-KR"]), str((s.get("composer") or {}).get("ko-KR") or ""), float(s["bpmMax"] or 0), b, d,
                            float(f), [round(float(g[k]), 1) for k in AX]])
    return out


def names(raw):
    """영어·일본어 게임에서 다르게 나오는 곡 이름 {우리 이름: [영어, 일본어]}"""
    out = {}
    for s in raw:
        n = s.get("name") or {}
        ko, en, ja = (str(n.get(k) or "") for k in ("ko-KR", "en-US", "ja-JP"))
        if not s.get("isDeleted") and ko and en and (en != ko or (ja and ja != ko)):
            out[ko] = [en, ja or en]
    return out


def fetch(get=None):
    """자료를 받아 저장. 안 되면 예외를 내고 지금 것은 그대로 둠. 반환: 채보 수"""
    global _DB
    from . import songs, update
    raw = json.loads((get or (lambda: update._get(URL, 40 * 1024 * 1024)))().decode("utf-8"))
    rows = convert(raw)
    old = load()
    if len(rows) < max(100, len(old["rows"]) * 0.9 if old else 0):      # 덜 받았거나 모양이 바뀐 자료로 덮지 않게
        raise ValueError("채보가 너무 적어요: %d" % len(rows))
    update._save(path(), {"meta": {"source": "EZ2PATTERN https://ez2pattern.kr", "saved": time.strftime("%Y-%m-%d")}, "names": names(raw), "rows": rows})
    _DB = songs._DB = None
    return len(rows)


def dist(g, A):
    """이 곡 g와 채보들 A의 그래프 차이. 둘 중 한쪽에서라도 높은 축일수록 크게 침: 높은 축이 비슷하면 낮은 축은 달라도 닮은 것이고,
    이 곡에 없는 것이 두드러진 곡(예: 연타 곡)은 닮은 것이 아님"""
    w = (np.maximum(A, g) / max(float(g.max()), 1e-9)) ** 2
    return np.sqrt(((A - g) ** 2 * w).sum(1) / np.maximum(w.sum(1), 1e-9))


def load():
    """받아 둔 자료 {"rows", "G": 7축 배열, "saved", "cut": 버튼 → (닮음 기준, 이어서 보여 줄 기준)}. 없으면 None"""
    global _DB
    if _DB is not None:
        return _DB
    try:
        with open(path(), encoding="utf-8") as f:
            d = json.load(f)
        rows = d["rows"]
        G = np.array([r[6] for r in rows], float).reshape(len(rows), len(AX))
        cut = {}
        for b in {r[3] for r in rows}:
            A = G[[i for i, r in enumerate(rows) if r[3] == b and r[4] == "SC"]]
            if len(A) > 20:
                D = np.array([dist(a, A) for a in A])
                cut[b] = tuple(float(x) for x in np.percentile(D[~np.eye(len(A), dtype=bool)], (NEAR_PCT, MORE_PCT)))
        _DB = {"rows": rows, "G": G, "saved": str(d["meta"]["saved"]), "cut": cut}
    except (OSError, ValueError, KeyError, TypeError, IndexError):
        return None
    return _DB


def ours(rep):
    """이 곡에서 읽은 노트로 만든 7축 (그 자료의 눈금). 4B이거나 노트가 적으면 None"""
    k, N = SCALE.get(rep["mode"]), rep["notes"]
    if k is None or len(N) < 100 or not rep.get("beat_ms"):
        return None
    ts = np.array([x["t"] for x in N], float)
    o = np.argsort(ts, kind="stable")
    ts, N = ts[o], [N[i] for i in o]
    n, L = len(ts), max(1.0, (ts[-1] - ts[0]) / 1000.0)
    heads = [ts[0]]
    for t in ts[1:]:
        if t - heads[-1] > 8.0:
            heads.append(t)
    burst = (np.searchsorted(ts, ts + 2000.0) - np.arange(n)).max() / 2.0
    held = lambda c: sum(min(x["ln"], 8000.0) for x in N if x["ch"][0] in c) / 1000.0 / L
    by = collections.defaultdict(list)
    for t, x in zip(ts, N):
        by[x["ch"]].append(t)
    gaps = np.concatenate([np.diff(v) for v in by.values() if len(v) > 1] or [np.zeros(0)])
    d = np.diff(np.array(heads)) / rep["beat_ms"]
    q = d * 4
    off = ((np.abs(q - np.round(q)) > .2) & (d < 1)).sum() / L
    v = np.array([n / L, burst, (n - len(heads)) / L, held("L"), held("ST"), off, (gaps <= 125.0).sum() / L])
    return np.minimum(200.0, v * np.array(k))


def _key(name):
    from .songs import safe_filename
    return safe_filename(name).casefold()


def _fold(name):
    from .songs import _full
    return _full(name)


def played(folder):
    """기록 폴더에 있는 친 채보 {(이름, 버튼, 난이도): [저장한 때]}. 파일 이름만 봄. 이름이 확실하지 않은 것은 뺌"""
    from . import record
    out = collections.defaultdict(list)
    try:
        es = list(os.scandir(folder))
    except OSError:
        return out
    for e in es:
        m = record.song_of(e.name)
        if m:
            out[(m[0].casefold(),) + m[1:]].append(e.stat().st_mtime)
    return out


def _floors():
    """{(파일 이름 모양의 곡 이름, 버튼, 난이도): (곡 이름, 상수)}. 같은 이름의 곡이 둘이면 뺌"""
    from . import songs
    db = songs.load()
    if _FL[0] is not db:
        m, cnt = {}, collections.Counter(_key(s["name"]) for s in db)
        for s in db:
            k = _key(s["name"])
            if cnt[k] > 1:
                continue
            for b, ds in s["p"].items():
                for d, v in ds.items():
                    try:
                        m[(k, b, d)] = s["name"], float(v[1])
                    except (TypeError, ValueError):
                        pass
        _FL[:] = [db, m]
    return _FL[1]


_FL = [None, {}]


def _rank(v, pool):
    """pool 가운데 v보다 작은 것의 비율"""
    pool = np.asarray(pool, float)
    return float((pool < v).mean() + (pool == v).mean() / 2.0) if len(pool) else 0.0


def _tag_share(h):
    n = max(1, h["n"] + h["miss"])
    return {k: (v[0] + v[3]) / n for k, v in h["tags"].items()}


def _own_charts(mode, hist, seen):
    """친 채보마다 패턴 비율: [(이름, 난이도, {패턴: 비율})]. 기록 파일과 저장한 때가 맞는 습관 기록끼리 짝지음"""
    H = sorted(((h["ts"], h) for h in hist if h.get("mode") == mode and h.get("ts") and h.get("tags") and not h.get("skip")), key=lambda x: x[0])
    T = np.array([x[0] for x in H])
    out = []
    for (nm, b, d), ws in seen.items():
        if b != mode or not len(T):
            continue
        for w in sorted(ws, reverse=True):
            i = int(np.argmin(np.abs(T - w)))
            if abs(T[i] - w) <= 90.0:
                out.append((nm, d, _tag_share(H[i][1])))
                break
    return out


def find(rep, song, hist, folder):
    """song: 이 곡의 (이름, 버튼, 난이도) 또는 None.
    → {"why": 못 찾는 까닭 또는 None, "g": 이 곡 7축, "name", "floor", "near": bool, "main": 주성향 이름, "own": 친 곡에서 골랐는지,
       "rows": [(이름, 난이도, 상수, BPM, 7축 또는 None)]}"""
    db = load()
    if db is None:
        return {"why": "nodb"}
    if song is None:
        return {"why": "noname"}
    nm, b, d = song[0].casefold(), song[1], song[2]
    fl = _floors()
    me = fl.get((nm, b, d))
    if me is None:
        return {"why": "nofloor"}
    rows, G = db["rows"], db["G"]
    keys = _keys(db)
    cnt = collections.Counter(keys)
    at = {k: i for i, k in enumerate(keys) if cnt[k] == 1}      # 이름이 같은 다른 곡은 어느 쪽인지 몰라 뺌
    i0 = at.get((_fold(me[0]), b, d))
    g = G[i0] if i0 is not None else ours(rep)
    seen = played(folder)
    done = {(_fold(fl[k][0]), k[1], k[2]) for k in seen if k in fl}
    sc = d == "SC"                                   # 보통 난이도와 SC는 상수의 눈금이 조금 달라 섞지 않음
    ok = lambda f: abs(f - me[1]) <= FLOOR + 1e-6
    C = [i for i, r in enumerate(rows) if r[3] == b and (r[4] == "SC") == sc and ok(r[5]) and keys[i] not in done]
    def two(I, f):                                   # 닮은 순서인 I를 두 줄로 나눠 앞에서부터
        up = [f(i) >= me[1] - 1e-6 for i in I]
        return [i for i, u in zip(I, up) if u][:SHOW] + [i for i, u in zip(I, up) if not u][:SHOW]
    pick = lambda I: [(rows[i][0], rows[i][4], rows[i][5], rows[i][2], G[i]) for i in I]
    out = {"why": None, "g": g, "name": me[0], "floor": me[1], "near": True, "main": None, "own": False, "rows": [], "saved": db["saved"]}
    if g is not None and C and b in db["cut"]:
        D = dist(g, G[C])
        o = [k for k in np.argsort(D, kind="stable") if D[k] <= db["cut"][b][1]]
        if o and D[o[0]] <= db["cut"][b][0]:
            out["rows"] = pick(two([C[k] for k in o], lambda i: rows[i][5]))
            return out
    # 닮은 곡이 없음: 이 곡에서 가장 두드러진 것으로
    out["near"] = False
    kind = []
    if g is not None:
        P = G[[i for i, r in enumerate(rows) if r[3] == b and (r[4] == "SC") == sc]]
        kind += [(_rank(g[a], P[:, a]), 0, k) for a, k in enumerate(AX) if k in MAIN_AX and g[a] > 0]
    own = _own_charts(b, hist, seen)
    mine = {k: (v["n"] + v["miss"]) / max(1, rep["n"]) for k, v in rep["tags"].items()}
    if len(own) >= MIN_CHARTS:
        for t in MAIN_TAG:
            if mine.get(t, 0) * rep["n"] >= 20:
                kind.append((_rank(mine[t], [x[2].get(t, 0.0) for x in own if x[0] != nm]), 1, t))
    for r, own_, k in sorted(kind, key=lambda x: (-x[0], -x[1])):
        if r < 0.75:                                 # 다른 곡보다 많다고 하기 어려움
            break
        if own_:
            from .coach import PAT_SHORT
            c = [(x[2].get(k, 0.0), x[0], x[1]) for x in own if x[0] != nm and (x[1] == "SC") == sc and (x[0], b, x[1]) in fl and ok(fl[(x[0], b, x[1])][1])]
            mid = float(np.median([x[2].get(k, 0.0) for x in own]))
            c = sorted((x for x in c if x[0] > mid), key=lambda x: abs(x[0] - mine[k]))      # 비중이 이 곡과 가까운 순
            c = two(c, lambda x: fl[(x[1], b, x[2])][1])
            if c:
                R = []
                for _, n_, d_ in c:
                    full, f = fl[(n_, b, d_)]
                    i = at.get((_fold(full), b, d_))
                    R.append((full, d_, f, rows[i][2] if i is not None else 0.0, G[i] if i is not None else None))
                out.update(main=PAT_SHORT[k], own=True, rows=R)
                return out
        elif C:
            a = AX.index(k)
            o = [C[j] for j in np.argsort(dist(g, G[C]), kind="stable") if _rank(G[C[j], a], P[:, a]) >= 0.75]      # 그 성향이 센 곡 가운데 그래프가 가까운 순
            o = two(o, lambda i: rows[i][5])
            if o:
                out.update(main=MAIN_AX[k], rows=pick(o))
                return out
    return out


def _keys(db):
    if "keys" not in db:
        db["keys"] = [(_fold(r[0]), r[3], r[4]) for r in db["rows"]]
    return db["keys"]
