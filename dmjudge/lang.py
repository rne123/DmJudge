"""화면 글 번역 (영어·일본어·중국어 간체·번체). 프로그램 안의 글은 모두 한국어 그대로이고, 창에 그리는 순간에만 바꾼다.

그래서 비교·저장·계산은 언어와 상관없이 똑같고, 한국어로 쓸 때는 아무것도 끼어들지 않는다 (use가 다른 언어를 고를 때 처음 끼움).
번역은 lang.json: {한국어: [영어, 일본어, 간체, 번체]}. 없는 글은 한국어로 나온다. 오답노트 본문은 coach_lang.py가 따로 한다.
"""
from __future__ import annotations

import json
import os
import re

NAMES = {"ko": "한국어", "en": "English", "ja": "日本語", "zh": "简体中文", "zht": "繁體中文"}      # 이 순서로 보임. 이름은 늘 그 나라 말
FONTS = {"en": "Segoe UI", "ja": "Yu Gothic UI", "zh": "Microsoft YaHei UI", "zht": "Microsoft JhengHei UI"}
KO_FONT = "Malgun Gothic"

cur = "ko"
miss = set()                                   # 번역을 못 찾은 글 (시험 도구가 봄)
_exact, _forms, _heads, _cache, _src = {}, [], [], {}, {}
_on = False
_HAN = re.compile("[가-힣]")
_SPEC = re.compile(r"%(?:%|[+-]?0?\d*(?:\.\d+)?([sdfr]))")


def _form(ko, to):
    """'%d곡 중 %d곡' 같은 틀 → (맞춰 볼 식, 앞 글자, 뒤 글자, 번역)"""
    pat, at, lit = "", 0, []
    for m in _SPEC.finditer(ko):
        s = ko[at:m.start()]
        lit.append(s)
        pat += re.escape(s)
        if m.group(1) is None:
            lit.append("%")
            pat += "%"
        else:
            lit.append(None)
            pat += {"s": "(.*?)", "r": "(.*?)", "d": r"([+\-−]?[\d,]+)", "f": r"([+\-−]?[\d.,]+)"}[m.group(1)]
        at = m.end()
    lit.append(ko[at:])
    pat += re.escape(ko[at:])
    n = sum(len(x) for x in lit if x)
    head = "".join(lit[:lit.index(None)])
    tail = "".join(lit[len(lit) - lit[::-1].index(None):])
    return n, re.compile(pat, re.S), head, tail, to


def system():
    """처음 켤 때 쓸 언어: 윈도우 화면 언어. 한국어·일본어·중국어가 아니면 영어"""
    try:
        import ctypes
        n = ctypes.windll.kernel32.GetUserDefaultUILanguage()
    except Exception:
        return "ko"
    if n & 0x3FF == 0x04:
        return "zh" if n in (0x0804, 0x1004, 0x0004) else "zht"      # 중국·싱가포르 = 간체, 대만·홍콩·마카오 = 번체
    return {0x12: "ko", 0x11: "ja"}.get(n & 0x3FF, "en")


def use(name):
    """언어 고르기. 반환: 실제로 고른 언어"""
    global cur
    name = name if name in NAMES else "ko"
    _exact.clear(), _forms.clear(), _heads.clear(), _cache.clear(), _src.clear()
    cur = "ko"
    if name != "ko":
        try:
            with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "lang.json"), encoding="utf-8") as f:
                d = json.load(f)
        except Exception:                      # 번역 파일이 없거나 깨짐: 한국어로
            return cur
        i = list(NAMES).index(name) - 1
        for ko, v in d.items():
            if any(m.group(1) for m in _SPEC.finditer(ko)):
                _forms.append(_form(ko, v[i]))
            else:
                _exact[ko] = v[i]
                if "%%" in ko:
                    _exact[ko.replace("%%", "%")] = v[i]
        for ko, v in d.items():                # 말풍선은 문단마다 따로 그림: 여러 문단인 글은 문단 하나하나도 찾을 수 있게
            p, q = ko.split("\n\n"), v[i].split("\n\n")
            if len(p) == len(q) > 1 and ko in _exact:
                for x, y in zip(p, q):
                    x, y = (x[2:], y[2:]) if x[:2] == y[:2] == "# " else (x, y)
                    if x and y:
                        _exact.setdefault(x, y)
        _forms.sort(key=lambda x: -x[0])       # 글자가 많이 맞는 틀부터
        _heads.extend(sorted((k for k in _exact if len(k) > 1), key=len, reverse=True))
        from . import songs                    # 곡 이름: 받아 둔 그 언어 이름으로 (중국어판 게임은 영어 이름). 이어 붙인 글에서는 찾지 않게 _heads 뒤에
        for ko, v in songs.names().items():
            for k in (ko, songs.safe_filename(ko)):
                if _HAN.search(k):
                    _exact.setdefault(k, v[1 if name == "ja" else 0])
        cur = name
        _install()
    return cur


def early():
    """설정을 읽기 전에 알림창만 띄울 때: 저장해 둔 언어를 직접 읽음"""
    if cur == "ko":
        try:
            from .config import config_path
            with open(config_path(), encoding="utf-8") as f:
                use(json.load(f)["ui"].get("lang"))
        except FileNotFoundError:                # 처음 켬
            use(system())
        except Exception:
            pass


def _fill(to, got):
    """번역에 값 넣기: %s는 순서대로, {0}은 번호로"""
    it = iter(got)
    if "{0}" in to or "{1}" in to:
        return re.sub(r"\{(\d)\}", lambda m: got[int(m.group(1))], to)
    return re.sub("%s", lambda m: next(it, ""), to)


_memo = {}
_full = False                                  # 한국어가 하나도 안 남는 번역만 받음
STEPS = 400                                    # 한 글에서 살펴볼 조각 수 (모르는 글이 길게 이어져도 화면이 멈추지 않게)


def _whole(s, deep=0):
    """글 전체가 번역되면 그 글, 아니면 None. 같은 조각은 한 번만 살펴봄"""
    if not _HAN.search(s):
        return s
    if s in _exact:
        return _exact[s]
    if deep == 0:
        _memo.clear()
    if s not in _memo:
        if deep > 12 or len(_memo) > STEPS:
            return None
        _memo[s] = None
        _memo[s] = _parts(s, deep)
    return _memo[s]


def _parts(s, deep):
    """틀에 맞추거나 나눠서 번역"""
    for n, rx, head, tail, to in _forms:
        if n and s.startswith(head) and s.endswith(tail):
            m = rx.fullmatch(s)
            if m:
                got = []
                for g in m.groups():
                    t = _whole(g, deep + 1)
                    got.append(g if t is None else t)      # 곡 이름처럼 그대로 둘 것
                if (_full or n < 4) and any(_HAN.search(g) and _whole(g, deep + 1) is None for g in m.groups()):
                    continue                               # 글자가 거의 없는 틀은 안까지 다 맞을 때만
                return _fill(to, got)
    for sep in ("\n", "  ·  ", "  · ", " · ", " / ", ", ", "  "):
        i = s.find(sep, 1)                                 # 맨 앞의 것은 앞 글과 잇는 표시라 나누지 않음
        if i > 0:
            a, b = s[:i], s[i + len(sep):]
            x = _whole(a, deep + 1)
            if x is not None:
                y = _whole(sep + b, deep + 1)
                if y is None:
                    y = _whole(b, deep + 1)
                    y = None if y is None else sep + y
                if y is not None:
                    return x + y
    for h in _heads:                                       # 이어 붙인 문장: 아는 글로 시작하고 나머지도 아는 글
        if s.startswith(h):
            r = _whole(s[len(h):], deep + 1)
            if r is not None:
                a = _exact[h]
                gap = " " if cur == "en" and a[-1:] in ".!?)" and r[:1].isalnum() else ""
                return a + gap + r
    for m in re.finditer(r"[.!?] ", s):
        x = _whole(s[:m.start() + 1], deep + 1)
        y = None if x is None else _whole(s[m.end():], deep + 1) or _whole(s[m.end() - 1:], deep + 1)      # 빈칸으로 시작하는 글도 있음
        if y is not None:
            return x + " " + y.lstrip(" ")
    return None


def _best(s):
    """전부 번역되는 방법을 먼저 찾고, 없으면(곡 이름 등) 일부가 한국어로 남는 것도 받음. 짧은 틀("%s 타이밍을 %s")이 긴 글을 통째로 잡지 않게"""
    global _full
    _full = True
    try:
        t = _whole(s)
    finally:
        _full = False
    return _whole(s) if t is None else t


class Raw(str):
    """번역하지 않고 한국어 그대로 보일 글 (오답노트의 [원문 보기])"""


def tr(s):
    """화면에 그릴 글. 번역이 없으면 줄마다 되는 것만, 그것도 없으면 그대로"""
    if cur == "ko" or not isinstance(s, str) or isinstance(s, Raw) or not s or not _HAN.search(s) or s.strip() in ("한국어", "가"):
        return s
    t = _cache.get(s)
    if t is None:
        t = _best(s)
        if t is None:
            parts = [(_best(x), x) for x in s.split("\n")]
            for a, b in parts:
                if a is None:
                    miss.add(b)
            t = "\n".join(b if a is None else a for a, b in parts)
        if len(_cache) > 4000:
            _cache.clear()
            _src.clear()
        _cache[s] = t
        if t != s:
            _src[t] = s
    return t


def src(t):
    """화면에 있는 글 → 원래 한국어 글 (글을 읽어서 견주는 코드가 언어와 상관없이 맞게)"""
    return _src.get(t, t) if cur != "ko" and isinstance(t, str) else t


def font(f):
    """글꼴 이름만 그 언어 것으로"""
    if cur == "ko" or not isinstance(f, (tuple, list)) or not f or f[0] != KO_FONT:
        return f
    return (FONTS[cur],) + tuple(f[1:])


def _kw(kw):
    """창 부품에 넣는 값들 중 글과 글꼴"""
    if cur == "ko" or not kw:
        return kw
    out = kw
    for k in ("text", "title", "message", "font", "label"):
        v = kw.get(k)
        if v is None:
            continue
        w = font(v) if k == "font" else tr(v)
        if w is not v:
            if out is kw:
                out = dict(kw)
            out[k] = w
    return out


def _install():
    """tkinter가 글을 받는 곳에 한 번만 끼움"""
    global _on
    if _on:
        return
    _on = True
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk
    from tkinter import font as tkfont

    opt = tk.Misc._options

    def _options(self, cnf, kw=None):
        if cur != "ko":
            cnf = _kw(tk._cnfmerge((cnf, kw)) if kw else tk._cnfmerge(cnf))
            kw = None
        return opt(self, cnf, kw)
    tk.Misc._options = _options

    cget = tk.Misc.cget
    tk.Misc.cget = lambda self, key: src(cget(self, key)) if key == "text" else cget(self, key)
    tk.Misc.__getitem__ = tk.Misc.cget

    title = tk.Wm.wm_title
    tk.Wm.wm_title = tk.Wm.title = lambda self, string=None: title(self, tr(string))

    meas, init = tkfont.Font.measure, tkfont.Font.__init__
    tkfont.Font.measure = lambda self, text, displayof=None: meas(self, tr(text), displayof)

    def finit(self, root=None, font=None, name=None, exists=False, **options):
        init(self, root, globals()["font"](font), name, exists, **options)
    tkfont.Font.__init__ = finit

    st = ttk.Style.configure
    ttk.Style.configure = lambda self, style, query_opt=None, **kw: st(self, style, query_opt, **_kw(kw))

    head, ins = ttk.Treeview.heading, ttk.Treeview.insert
    ttk.Treeview.heading = lambda self, column, option=None, **kw: head(self, column, option, **_kw(kw))

    def insert(self, parent, index, iid=None, **kw):
        if cur != "ko" and kw.get("values"):
            kw["values"] = tuple(tr(v) for v in kw["values"])
        return ins(self, parent, index, iid, **_kw(kw))
    ttk.Treeview.insert = insert

    lb = tk.Listbox.insert
    tk.Listbox.insert = lambda self, index, *a: lb(self, index, *[tr(x) for x in a])

    for mod, names in ((messagebox, ("showinfo", "showwarning", "showerror", "askokcancel", "askyesno", "askquestion")),
                       (filedialog, ("askopenfilename", "asksaveasfilename", "askdirectory"))):
        for n in names:
            def wrap(*a, _f=getattr(mod, n), **kw):
                if cur != "ko" and kw.get("filetypes"):
                    kw["filetypes"] = [(tr(x[0]),) + tuple(x[1:]) for x in kw["filetypes"]]
                return _f(*[tr(x) for x in a], **_kw(kw))
            setattr(mod, n, wrap)
    ttk.Combobox = _combo(tk, ttk.Combobox)


def _combo(tk, Base):
    class Combobox(Base):
        """고르는 칸: 보이는 글만 번역이고, 코드가 읽고 쓰는 값(textvariable·get·set·values)은 한국어 그대로"""

        def __init__(self, master=None, **kw):
            self._var, self._vals, self._busy = kw.pop("textvariable", None), tuple(kw.pop("values", ()) or ()), False
            self._wide = int(kw.get("width") or 20)
            self._show = tk.StringVar(master)
            super().__init__(master, textvariable=self._show, **kw)
            self._put()
            if self._var is not None:
                self._down()
                self._tn = self._var.trace_add("write", self._down)
                self.bind("<Destroy>", self._bye, add="+")
            self._show.trace_add("write", self._up)

        def _bye(self, e=None):
            try:
                self._var.trace_remove("write", self._tn)
            except Exception:
                pass

        def _put(self):
            shown = [tr(v) for v in self._vals]
            w = self._wide
            if cur != "ko" and any(a != b for a, b in zip(shown, self._vals)):
                f = _measure(self)
                w = max(w, min(46, -(-max(f(s) for s in shown) // max(1, f("0"))) + 2))
            Base.configure(self, values=shown, width=w)

        def _down(self, *a):
            if not self._busy:
                self._busy = True
                try:
                    self._show.set(tr(str(self._var.get())))
                finally:
                    self._busy = False

        def _up(self, *a):
            if self._var is not None and not self._busy:
                self._busy = True
                try:
                    self._var.set(self.get())
                finally:
                    self._busy = False

        def get(self):
            v = Base.get(self)
            for k in self._vals:
                if tr(k) == v:
                    return k
            return src(v)

        def set(self, value):
            Base.set(self, tr(value))

        def configure(self, cnf=None, **kw):
            kw = dict(cnf or {}, **kw) if not isinstance(cnf, str) else kw
            if "values" in kw:
                self._vals = tuple(kw.pop("values") or ())
                self._put()
            if kw or isinstance(cnf, str):
                return Base.configure(self, cnf if isinstance(cnf, str) else None, **kw)
        config = configure

        def __setitem__(self, k, v):
            self.configure(**{k: v})

        def cget(self, k):
            return self._vals if k == "values" else Base.cget(self, k)
        __getitem__ = cget
    return Combobox


def _measure(w):
    from tkinter import font as tkfont
    f = tkfont.Font(root=w, font=(KO_FONT, 9))
    return f.measure
