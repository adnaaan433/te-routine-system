"""python tests/compare_with_google.py Code.gs TE_Spring_2027_start.json [steps] [seed] [postgres-url]
The same random work goes to the original server and to this one; every answer and the whole state must agree."""
import json, os, random, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from routine import auth, server
from routine.rules import rules
from routine.store import PostgresStore, SqliteStore

gs, start, steps, seed = sys.argv[1], json.load(open(sys.argv[2], encoding="utf8")), int((sys.argv[3:] or [400])[0]), int((sys.argv[4:] or [1])[0])
rnd, R = random.Random(seed), rules()
store = PostgresStore(sys.argv[5]) if len(sys.argv) > 5 else SqliteStore(tempfile.mktemp(".db"))
node = subprocess.Popen(["node", os.path.join(os.path.dirname(__file__), "google_fake.js"), gs], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf8")

def G(user, fn, *a):
    node.stdin.write(json.dumps({"user": user, "fn": fn, "args": a}) + "\n"); node.stdin.flush()
    return json.loads(node.stdout.readline())

boss = next(p["email"] for p in start["people"] if p["role"] == "coordinator")
who = {boss: auth.first_setup(store, "setup-code", "setup-code", "কোঅর্ডিনেটর", boss, "pass-word-1")}
G(boss, "setup")
opn = 0
def P(user, fn, *a):
    try: return {"ok": True, "r": server.call(store, who[user], fn, list(a))}
    except server.RoutineError as e: return {"ok": False, "e": str(e)}

def clean(d, ids):
    if isinstance(d, dict): return {k: clean(v, ids) for k, v in d.items() if k not in ("op", "id", "backup", "viewer") and v is not None}
    if isinstance(d, list): return [clean(v, ids) for v in d]
    if isinstance(d, str): return "NOW" if d[:2] == "20" and d[10:11] == " " else ids.get(d, d)
    return d
def state(call, user):
    s = call(user, "load"); assert s["ok"], s; s = s["r"]
    ids = {c["id"]: f"#{i}" for i, c in enumerate(s["classes"])}
    for h in s["history"]: 
        c = h.get("cid"); 
        if c and c not in ids: ids[c] = "#gone"
    for q in s["requests"]: ids.setdefault(q["classId"], "#gone")
    return s, clean(s, ids)

count = {}
def both(user, fn, ga, pa=None):
    global opn; opn += 1; op = f"op-{opn:08d}"
    a, b = G(user, fn, op, *ga), P(user, fn, op, *(ga if pa is None else pa))
    x, y = clean(a, {}), clean(b, {})
    assert x == y, (user, fn, ga, x, y)
    if rnd.random() < .1: assert P(user, fn, op, *(ga if pa is None else pa)) == b or not b["ok"]  # repeated request
    count[(fn, a["ok"])] = count.get((fn, a["ok"]), 0) + 1; return a

both(boss, "importDraft", [start, 0])
from routine.server import Desk
with store.tx(write=True) as x:
    for p in start["people"]:
        if p["email"] != boss: x.put("Passwords", p["email"], auth._pack("member-pass", False))
for p in start["people"]:
    if p["email"] != boss: who[p["email"]] = auth.login(store, p["email"], "member-pass")
people = list(who); offer = start["offer"]; units = R.units(offer); teachers = sorted({t["t"] for u in offer["rows"] for t in R.parseTeachers(u["teachers"])})
label = lambda u: f"{u['code']} ({u['lt'].replace('T', '-T')}) {R.lab(u['label'])}"
# offer fully named and errors accepted now and then, so that publishing is reached as well
for step in range(steps):
    user = rnd.choice(people); (ga, a), (gb, b) = state(G, user), state(P, user)
    assert a == b, next((k, a[k], b[k]) for k in a if a[k] != b.get(k))
    C, D = ga["classes"], gb["classes"]; i = rnd.randrange(len(C)) if C else None; k = rnd.random()
    if k < .55:
        u = rnd.choice(units); fit = [s for s in start["slots"] if s["end"] - s["start"] == u["mins"]]
        s = rnd.choice(fit if rnd.random() < .95 and fit else start["slots"]); t = u["guess"] if rnd.random() < .85 else rnd.choice(teachers + ["", "=X", "ZZ"])
        if rnd.random() < .7: user = start["owners"].get(R.ownerKey(u), boss)
        x = {"course": label(u) if rnd.random() < .97 else "junk", "teacher": t, "day": s["day"], "room": s["room"], "start": s["start"], "end": s["end"]}
        if C and rnd.random() < .3: rv = C[i]["rev"] + (rnd.random() < .1); both(user, "saveClass", [C[i]["id"], rv, x], [D[i]["id"], rv, x])
        else: both(user, "saveClass", [None, 0, x])
    elif k < .62 and C: both(user, "removeClass", [C[i]["id"], C[i]["rev"]], [D[i]["id"], D[i]["rev"]])
    elif k < .67:
        l = [(h["before"]["id"], q["before"]["id"]) for h, q in zip(ga["history"], gb["history"]) if h["what"] == "ক্লাস বাদ"]
        if l: x, y = rnd.choice(l); both(user, "restoreClass", [x], [y])
    elif k < .72 and C: t = rnd.choice(["সময় বদলান", " ", "please move"]); both(user, "requestChange", [C[i]["id"], t], [D[i]["id"], t])
    elif k < .75 and ga["requests"]: j = rnd.randrange(len(ga["requests"])); y = rnd.random() < .5; both(user, "closeRequest", [ga["requests"][j]["id"], y], [gb["requests"][j]["id"], y])
    elif k < .79: both(user, "saveOff", [rnd.choice(teachers + ["1x"]), {"days": rnd.sample(["Saturday", "Monday", "Friday"], rnd.randint(0, 2)), "times": rnd.choice([[], [{"day": "Sunday", "start": 500, "end": 680}], [{"day": "Sunday", "start": 900, "end": 680}]]), "note": " x  y "}])
    elif k < .82: both(user, "setTeacher", [rnd.choice(teachers), rnd.choice(["dept", "visit", ""])])
    elif k < .84: both(user, "saveOwners", [dict(rnd.sample(sorted(start["owners"].items()), 18), **{"bad!key": boss, "E1": rnd.choice(people + ["no@one.bd"])})])
    elif k < .87:
        F = R.check(C, ga["ctx"]); F and both(rnd.choice([user, boss]), "acceptCase", [rnd.choice(F)["key"], rnd.choice(["ঠিক আছে", ""])])
    elif k < .89 and ga["accepted"]: both(user, "undoAccept", [rnd.choice(list(ga["accepted"]))])
    elif k < .91: un = R.unnamed(ga["ctx"]["offer"]); un and both(rnd.choice([user, boss]), "setNames", [[{**{q: v[q] for q in ("code", "lt", "key")}, "name": rnd.choice(["ABC", "XY", "9"])} for v in rnd.sample(un, 1)]])
    elif k < .93: both(user, "saveMembers", [[{**p, "active": True, "name": p["name"] + " "} for p in start["people"]] if rnd.random() < .8 else []])
    elif k < .95:
        if ga["stage"] != "Draft" or rnd.random() < .5: both(boss, "setStage", [rnd.choice(["Under Review", "Approved", "Draft", "x"])]); both(boss, "setStage", ["Draft"])
    elif k < .96: both(rnd.choice([user, boss]), "rollback", [rnd.choice([1, 2, 99])])
    elif k < .97: both(user, "publish", [])
# finish: accept every error that is left, approve, publish, read as the public
for _ in range(2):
    for f in R.check((s := state(G, boss)[0])["classes"], s["ctx"]) + R.checkOffer(s["ctx"]["offer"]):
        if f["sev"] == "error" and f["key"] not in s["accepted"]: both(boss, "acceptCase", [f["key"], "পরীক্ষা"])
    for st in ("Under Review", "Approved"): assert both(boss, "setStage", [st])["ok"]
    assert both(boss, "publish", [])["ok"]
assert both(boss, "rollback", [1])["ok"]
assert state(G, boss)[1] == state(P, boss)[1]
pub = server.routine(store); assert pub["version"] == 1 and len(pub["classes"]) == len(state(P, boss)[0]["classes"]) and set(pub["classes"][0]) == {"code", "lt", "sec", "teacher", "day", "start", "end", "room"}
print(store.kind, "seed", seed, "AGREED on", sum(count.values()), "actions,", len(pub["classes"]), "classes"); 
if seed == 1:
    for (f, ok), n in sorted(count.items()): print(f"  {f:15}{'accepted' if ok else 'refused ':10}{n}")
