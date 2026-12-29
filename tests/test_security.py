"""python tests/test_security.py [postgres-url]  — logins, rights and two people saving at once."""
import os, sys, tempfile, threading
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from routine import auth, server
from routine.store import PostgresStore, SqliteStore
s = PostgresStore(sys.argv[1]) if len(sys.argv) > 1 else SqliteStore(tempfile.mktemp(".db"))
def no(f, *a):
    try: f(*a)
    except (auth.AuthError, server.RoutineError) as e: return str(e)
    raise AssertionError(("should be refused", f, a))
n = iter(range(10 ** 6)); C = lambda w, fn, *a: server.call(s, w, fn, [f"op-{next(n):08d}", *a])
no(auth.first_setup, s, "", "", "A", "a@x.bd", "password1"); no(auth.first_setup, s, "code-1234", "nope", "A", "a@x.bd", "password1")
a = auth.first_setup(s, "code-1234", "code-1234", "A", "a@x.bd", "password1"); no(auth.first_setup, s, "code-1234", "code-1234", "B", "b@x.bd", "password1")
P = [{"name": k.upper(), "email": k + "@x.bd", "role": "coordinator" if k == "a" else "member", "active": True} for k in "abc"]
offer = {"groups": [{"lt": "L1T1", "letter": "A", "nSec": 2}], "rows": [{"lt": "L1T1", "code": "0723-101", "title": "T", "stream": "", "teachers": "MAG (1), SM (1)", "kind": "theory", "room": "Classroom", "per": 2, "mins": 90, "n": 2, "id": "1", "credit": 3}]}
slots = [{"day": d, "type": "theory", "room": r, "start": 700, "end": 790} for d in ("Sunday", "Tuesday") for r in ("R1", "R2")]
C(a, "importDraft", {"format": "te-routine/1", "semester": "S", "title": "T", "offer": offer, "slots": slots, "classes": [], "people": P, "owners": {"A1": "b@x.bd", "A2": "c@x.bd"}}, 0)
W = {}
for k in "bc":
    t = server.write(s, a, "newPassword", [k + "@x.bd"]); w = auth.login(s, k + "@x.bd", t); assert w["must_change"]
    no(server.call, s, w, "load", []); W[k] = auth.change_password(s, w, t, "my-own-" + k); no(server.call, s, w, "load", [])
b, c = W["b"], W["c"]; X = lambda sec, t, room, day="Sunday": {"course": f"0723-101 (L1-T1) A{sec}", "teacher": t, "day": day, "room": room, "start": 700, "end": 790}
assert "email" not in str(server.call(s, b, "load", [])["members"]) and "@" not in str(server.call(s, b, "load", []))
for fn in server.COORD: no(C, b, fn, *([1] if fn not in ("publish", "backupNow") else []))
for fn in ("newPassword", "restoreBackup", "__init__", "backup", "cfg"): no(C, a, fn, "b@x.bd")
no(server.write, s, b, "newPassword", ["c@x.bd"]); no(server.backups, s, b); no(server.accounts, s, b)
no(C, b, "saveClass", None, 0, X(2, "SM", "R1"))  # not b's section
got = []
def go(w, x):
    try: C(w, "saveClass", None, 0, x); got.append(1)
    except server.RoutineError: got.append(0)
T = [threading.Thread(target=go, args=v) for v in ((b, X(1, "MAG", "R1")), (c, X(2, "SM", "R1")))]; [t.start() for t in T]; [t.join() for t in T]
assert sorted(got) == [0, 1], got  # same room, same time: exactly one wins
bk = server.call(s, a, "backupNow", ["op-backup-01"]); n0 = len(server.call(s, a, "load", [])["classes"])
C(b, "saveClass", None, 0, X(1, "MAG", "R2", "Tuesday")); assert len(server.call(s, a, "load", [])["classes"]) == n0 + 1
i = next(v["id"] for v in server.backups(s, a) if v["name"] == bk["name"]); server.write(s, a, "restoreBackup", [i]); assert len(server.call(s, a, "load", [])["classes"]) == n0
assert auth.login(s, "b@x.bd", "my-own-b")
C(a, "saveMembers", P[:1] + P[2:]); no(server.call, s, b, "load", []); no(server.call, s, b, "getRev", []); no(auth.login, s, "b@x.bd", "my-own-b")
for _ in range(auth.TRIES): no(auth.login, s, "c@x.bd", "wrong")
assert "5 minutes" in no(auth.login, s, "c@x.bd", "my-own-c")
print(s.kind, "security checks passed"); s.kind == "postgres" and s.pool.close()
