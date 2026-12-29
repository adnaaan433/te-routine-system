"""The academic rules live in ui/desk/rules.js and nowhere else.

The browser uses that file to show mistakes; here the very same file runs inside Python
(an embedded JavaScript engine) so the server refuses what the browser would refuse.
"""
import atexit
import json
import re
import threading
from pathlib import Path

from py_mini_racer import MiniRacer

FILE = Path(__file__).resolve().parent.parent / "ui" / "desk" / "rules.js"
DAYS = ["Saturday", "Sunday", "Monday", "Tuesday", "Wednesday"]


def T(s):
    return re.sub(r"\s+", " ", "" if s is None else str(s)).strip()


def up(s):
    return T(s).upper()


def bn(s):
    return str(s).translate(str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯"))


class Rules:
    def __init__(self):
        self._lock, self._js = threading.Lock(), MiniRacer()
        atexit.register(self._js.close)  # closed late, by the interpreter itself, the engine can hang
        self._js.eval(FILE.read_text(encoding="utf-8"))
        self._js.eval("""
          function __call(fn, args) { return JSON.stringify({ r: Rules[fn].apply(null, JSON.parse(args)) }); }
          function __assign(args) { var a = JSON.parse(args), hit = Rules.assign(a[0], a[1], a[2]);
            return JSON.stringify({ r: { offer: a[0], hit: hit, list: a[2] } }); }""")

    def __getattr__(self, fn):
        if fn.startswith("_"):
            raise AttributeError(fn)
        return lambda *a: self._go("__call", fn, a)

    def assign(self, offer, picks, classes):
        return self._go("__assign", None, (offer, picks, classes))

    def _go(self, f, fn, a):
        text = json.dumps(a, ensure_ascii=False)
        with self._lock:
            out = self._js.call(f, fn, text) if fn else self._js.call(f, text)
        return json.loads(out).get("r")


_one, _guard = None, threading.Lock()


def rules():
    global _one
    with _guard:
        if _one is None:
            _one = Rules()
    return _one
