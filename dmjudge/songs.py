"""곡 맞추기: 결과 화면에서 읽은(OCR) 제목·작곡가를 수록곡 DB와 비교해 가장 비슷한 곡을 고른다.

- DB: songdb.json — V-ARCHIVE OPEN API의 곡 목록(/db/v2/songs.json)을 받아 둔 사본.
  [곡 목록 갱신]으로 받은 것(songdb_user.json, 설정 파일 옆)이 있으면 둘 중 새로운 쪽을 쓴다.
  곡마다 제목·작곡가·DLC·패턴(버튼 → 난이도 → [레벨, 층, 태그])만 있고 채보 데이터는 없다.
  (V-ARCHIVE: "누구나 OPEN API로 서비스·도구를 자유롭게 만들어 쓸 수 있음", 데이터 정확성·유지는 보장 안 됨)
- OCR은 몇 글자 틀리거나 빠뜨리기 쉬우므로, 대소문자·띄어쓰기·기호를 지운 뒤 글자 순서 유사도로 비교한다.
- 제목이 같은 다른 곡(Voyage 등)은 작곡가로, 버튼·난이도 패턴이 없는 곡은 후보에서 뺀다.
- 확실하지 않으면 None → 사용자에게 확인을 받는다.
"""
from __future__ import annotations

import difflib
import json
import os
import re
import unicodedata

_DB = None


def _here(name):
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), name)


def norm(s):
    """비교용: 전각→반각, 소문자, (feat. ...) 같은 꼬리 정보와 기호·띄어쓰기 제거"""
    s = unicodedata.normalize("NFKC", s or "").lower()
    s = re.sub(r"\(?feat\.[^)]*\)?", "", s)
    s = re.sub(r"[\s\W_]+", "", s)
    return s


def _cut_feat(s):
    """OCR 글자용: 배경 빛줄기가 겹치면 '(feat. 이름)'이 '(feaL이름)'·'eat. 이름)'처럼 읽혀 norm이 못 떼고 곡을 못 찾았다.
    제목 끝의 그런 꼬리를 뗀다. 뗄 것이 없으면 None (PR #2에서 가져옴)"""
    t = unicodedata.normalize("NFKC", s or "")
    c = re.sub(r"(?i)[^\w\s]*\s*(?:fea|\beat\.)[^()]*\)\s*$", "", t)
    return c if c != t and len(norm(c)) >= 4 else None


def names():
    """받아 둔 외국어 곡 이름 {우리 이름: [영어, 일본어]}. 안 받았으면 {} ([설정]의 Language에서 받음)"""
    from . import similar
    try:
        with open(similar.path(), encoding="utf-8") as f:
            return {str(k): [str(v[0]), str(v[1])] for k, v in (json.load(f).get("names") or {}).items()}
    except (OSError, ValueError, KeyError, TypeError, IndexError, AttributeError):
        return {}


_FILE = None      # (_DB, {우리 이름: (영어, 일본어)}, {외국어 이름: 우리 이름}) 모두 파일 이름에 쓰는 꼴


def _files():
    """파일 이름에 쓸 외국어 이름. 다른 곡과 겹치는 이름은 뺌: 파일 이름만 보고 어느 곡인지 되찾을 수 있어야 함"""
    global _FILE
    db = load()
    if _FILE is None or _FILE[0] is not db:
        f = lambda x: safe_filename(x)[:60].rstrip()
        al = {_full(k): v for k, v in names().items()}
        own, who = {f(s["name"]).casefold() for s in db}, {}
        for s in db:
            for x in al.get(_full(s["name"]), ()):
                who.setdefault(f(x).casefold(), set()).add(f(s["name"]))
        back = {k: min(v) for k, v in who.items() if len(v) == 1 and k and k not in own}
        out = {}
        for s in db:
            v = al.get(_full(s["name"]))
            if v:
                out[f(s["name"])] = tuple(f(x) if f(x).casefold() in back else f(s["name"]) for x in v)
        _FILE = db, out, back
    return _FILE


def file_name(name, lang):
    """곡 이름 → 기록 파일에 쓸 이름 (고른 언어로, 이름을 받아 두었을 때만)"""
    n = safe_filename(name)[:60].rstrip()
    v = _files()[1].get(n) if lang != "ko" else None
    return v[lang == "ja"] if v else n


def home(name):
    """기록 파일에 적힌 곡 이름 → 우리 이름 (외국어로 저장한 것도 같은 곡으로)"""
    return _files()[2].get(name.casefold(), name)


def load():
    """[{id, name, composer, dlc, p, n(정규화 제목), nc(정규화 작곡가)}]"""
    global _DB
    if _DB is not None:
        return _DB
    # 받은 날짜가 새로운 것부터. 읽을 수 없으면 다음 것. 둘 다 없으면 이름은 '확인필요'로 저장됨
    out = []
    for _, i, p in sorted(((_saved(p), i, p) for i, p in enumerate((_here("songdb.json"), _user_file()))), reverse=True):
        try:
            with open(p, encoding="utf-8") as f:
                out = [dict(s, n=norm(s["name"]), nc=norm(s.get("composer", ""))) for s in json.load(f)["songs"]]
            if out:
                break
        except (OSError, ValueError, KeyError, TypeError):
            out = []
    al = {_full(k): v for k, v in names().items()}
    for s in out:                                     # 외국어로 켠 게임에 나오는 이름들 (정규화)
        s["alt"] = sorted({norm(x) for x in al.get(_full(s["name"]), ())} - {"", s["n"]})
    _DB = out
    return _DB


URL = "https://v-archive.net/db/v2/songs.json"


def _user_file():
    from .config import app_dir
    return os.path.join(app_dir(), "songdb_user.json")


def _saved(p):
    """그 목록을 받은 날짜 ('2026-12-23'), 못 읽으면 빈 글"""
    try:
        with open(p, encoding="utf-8") as f:
            return str(json.load(f)["meta"]["saved"])
    except (OSError, ValueError, KeyError, TypeError):
        return ""


def convert(raw):
    """V-ARCHIVE 곡 목록 → songdb.json 모양의 곡들"""
    out = []
    for s in raw:
        p = {b: {d: [int(x["level"]), x.get("floorName"), ["%s:%s" % (t["tagGroup"], t["tagCode"]) for t in x.get("tags") or []]]
                 for d, x in m.items()} for b, m in s["patterns"].items()}
        if not s["name"]:
            raise ValueError("이름 없는 곡")
        out.append({"id": int(s["title"]), "name": str(s["name"]), "composer": str(s.get("composer") or ""), "dlc": s.get("dlcCode"), "p": p})
    return out


def refresh(get=None):
    """최신 곡 목록을 받아 저장 (받기만 함). 반환: (새 곡 이름들, 전체 곡 수). 안 되면 예외를 내고 지금 목록은 그대로 둠"""
    global _DB
    import time
    from . import update
    raw = json.loads((get or (lambda: update._get(URL, 8 * 1024 * 1024)))().decode("utf-8"))
    new, old = convert(raw), load()
    if len(new) < max(1, len(old) * 0.9):             # 덜 받았거나 모양이 바뀐 목록으로 덮지 않게
        raise ValueError("곡이 너무 적어요: %d" % len(new))
    ids = {s["id"] for s in old}
    update._save(_user_file(), {"meta": {"source": "V-ARCHIVE OPEN API /db/v2/songs.json", "saved": time.strftime("%Y-%m-%d")}, "songs": new})
    _DB = None
    return [s["name"] for s in new if s["id"] not in ids], len(load())


def _pats(songs):
    return {(s["id"], b, d) for s in songs for b, m in s["p"].items() for d in m}


def stale(get=None):
    """서버의 곡 목록에 지금 목록에 없는 곡이나 난이도가 있는지 (받아서 견주기만 함). 안 되면 예외"""
    def fetch():
        import gzip
        import urllib.request
        with urllib.request.urlopen(urllib.request.Request(URL, headers={"User-Agent": "DmJudge-update", "Accept-Encoding": "gzip"}), timeout=12) as r:
            b = r.read(8 * 1024 * 1024)
        return gzip.decompress(b) if b[:2] == b"\x1f\x8b" else b
    new = convert(json.loads((get or fetch)().decode("utf-8")))
    return bool(_pats(new) - _pats(load()))


def _score(q, n):
    if not q or not n:
        return 0.0
    if q == n:
        return 1.0
    r = difflib.SequenceMatcher(None, q, n, autojunk=False).ratio()
    if len(q) >= 4 and n.startswith(q):          # 제목 앞부분만 읽혔거나(길어서 잘림) 줄여 쓴 경우
        r = max(r, 0.80 + 0.2 * len(q) / len(n))
    return r


def _full(s):
    """괄호 안까지 남긴 글자 (norm은 괄호 안을 뺌)"""
    return re.sub(r"[\W_]+", "", str(s or "").casefold())


def match(title, composer=None, button=None, diff=None, top=3):
    """OCR 글자 → [(곡 dict, 점수)] 점수 높은 순.
    작곡가를 읽었으면 제목 점수에 조금 더해 주고(같은 제목 다른 곡 구분), 버튼·난이도 패턴이 없는 곡은 뺀다."""
    q = norm(title)
    q2 = norm(_cut_feat(title))
    qc = norm(composer) if composer else ""
    res = []
    for s in load():
        if button and s["p"]:
            pb = s["p"].get(button)
            if not pb or (diff and diff not in pb):
                continue
        sc = max(_score(q, n) for n in [s["n"]] + s["alt"])
        if q2 and q2 != q and "feat" in s["name"].lower():       # 꼬리를 떼고 견주는 것은 원래 제목에 feat.이 있는 곡만
            sc = max(sc, _score(q2, s["n"]))
        res.append((s, sc))
    res.sort(key=lambda x: -x[1])
    # 괄호를 빼면 같은 제목이 둘 이상일 때(Aria / Aria (feat. DIEIN)): 괄호까지 읽었고 그대로 같은 곡이 하나뿐이면 그 곡.
    # 괄호를 안 읽었으면 못 읽은 것일 수 있으므로 정하지 않음
    fq = _full(title)
    if len(res) > 1 and fq != _full(q) and res[0][1] - res[1][1] < 0.06:
        ex = [r for r in res if res[0][1] - r[1] < 0.06 and _full(r[0]["name"]) == fq]
        if len(ex) == 1:
            res = [(ex[0][0], ex[0][1] + 0.06)] + [r for r in res if r[0] is not ex[0][0]]
    # 작곡가는 OCR이 자주 틀리므로(회색 작은 글씨), 제목 점수가 거의 같은 후보끼리 순서를 정할 때만 쓴다
    if qc and len(res) > 1 and res[0][1] - res[1][1] < 0.06:
        near = [r for r in res if res[0][1] - r[1] < 0.06]
        if len(near) > 1:
            cs = sorted(((s, sc, _score(qc, s["nc"])) for s, sc in near), key=lambda x: -x[2])
            if cs[0][2] >= 0.6 and cs[0][2] - cs[1][2] >= 0.2:
                res = [(cs[0][0], max(sc for _, sc, _ in cs) + 0.06)] + [(s, sc) for s, sc, _ in cs[1:]] + res[len(near):]
    return res[:top]


def best(title, composer=None, button=None, diff=None, min_score=0.75, min_gap=0.06):
    """확실할 때만 (곡 dict, 점수), 아니면 None.
    1등이 min_score 이상이고 2등과 min_gap 이상 차이 나야 확실하다고 본다."""
    r = match(title, composer, button, diff, 2)
    if not r or r[0][1] < min_score:
        return None
    if len(r) > 1 and r[0][1] - r[1][1] < min_gap:
        return None
    return r[0]


def by_composer(composer, button=None, diff=None):
    """제목을 못 읽었을 때(예: 일본어 OCR이 없는 PC에서 '脳天直撃'이 엉뚱한 한자로 읽힘) 작곡가만으로 찾기.
    작곡가 글자가 한 곡과 거의 같고 다른 곡과는 확실히 다를 때만 (곡 dict, 점수), 아니면 None"""
    qc = norm(composer) if composer else ""
    if len(qc) < 6:
        return None
    res = []
    for s in load():
        if button and s["p"]:
            pb = s["p"].get(button)
            if not pb or (diff and diff not in pb):
                continue
        res.append((s, _score(qc, s["nc"])))
    res.sort(key=lambda x: -x[1])
    if not res or res[0][1] < 0.85:
        return None
    if len(res) > 1 and res[0][1] - res[1][1] < 0.15:
        return None
    return res[0]


def pattern_info(song, button, diff):
    """(레벨, 층 이름, 태그 목록) — 없으면 None"""
    try:
        lv, fl, tags = song["p"][button][diff]
        return lv, fl, tags
    except (KeyError, TypeError, ValueError):
        return None


_LEVELS = [None, {}]


def level_of(name, button, diff):
    """기록 파일에 적힌 곡 이름의 레벨 숫자. 이름이 똑같을 때만 (비슷한 이름으로 짐작하지 않음). 모르거나 같은 이름의 곡끼리 다르면 None"""
    db = load()
    if _LEVELS[0] is not db:
        m = {}
        for s in db:
            m.setdefault(safe_filename(s["name"]).casefold(), []).append(s)
        _LEVELS[:] = [db, m]
    got = {i[0] for i in (pattern_info(s, button, diff) for s in _LEVELS[1].get(str(name).casefold(), ())) if i and i[0]}
    return int(got.pop()) if len(got) == 1 else None


def safe_filename(title):
    """파일 이름에 못 쓰는 글자만 바꾼다"""
    return re.sub(r'[\x00-\x1f\x7f\\/:*?"<>|]', "_", title).strip().rstrip(".") or "곡"
