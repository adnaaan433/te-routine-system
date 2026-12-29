"""What the browser may ask for. A Python version of the Google Apps Script server (Code.gs).

Nothing sent by the browser is trusted as identity: `who` comes from the login kept on the server,
and every call looks the member up again. A member who was removed is out at the next click.
"""
import re
import uuid
from datetime import datetime, timedelta, timezone

from . import auth
from .rules import DAYS, T, bn, rules, up

STAGES = ["Draft", "Under Review", "Approved"]
DRAFT_TABS = ["Config", "Members", "Owners", "Offer", "Slots", "Classes", "Requests", "Accepted"]
STREAMS = ("Wet", "Apparel", "IPE", "Yarn", "Fabric")
KEY = re.compile(r"[A-Za-z0-9_ ]{1,20}")


class RoutineError(Exception):
    """A message meant for the person."""


def now():
    return datetime.now(timezone(timedelta(hours=6))).strftime("%Y-%m-%d %H:%M:%S")


def new_id():
    return str(uuid.uuid4())


def need(ok, message):
    if not ok:
        raise RoutineError(message)


def is_int(n, low=0, high=1440):
    return isinstance(n, (int, float)) and not isinstance(n, bool) and n == int(n) and low <= n < high


class Desk:
    """One request of one member, inside one transaction."""

    def __init__(self, x, who):
        self.x, self.R = x, rules()
        e = (who or {}).get("email", "")
        m, p = x.get("Members", e), x.get("Passwords", e)
        need(m and m["active"] and p and p["ver"] == who["ver"], "আপনার লগইন আর চালু নেই। আবার লগইন করুন।")
        need(not p["must_change"], "আগে নিজের পাসওয়ার্ড বসান।")
        self.email, self.name, self.role = e, m["name"], m["role"]
        self.co = self.role == "coordinator"

    # ---------- reading ----------
    def cfg(self, k, d=None):
        return self.x.get("Config", k, d)

    def setcfg(self, k, v):
        self.x.put("Config", k, v)

    def offer(self):
        rows = self.x.all("Offer")
        if not rows:
            return None
        extra = next((v for k, v in rows if k == "x"), {})
        return {**extra, "groups": [v for k, v in rows if k[0] == "g"], "rows": [v for k, v in rows if k[0] == "r"]}

    def classes(self):
        return [{"id": k, **v} for k, v in self.x.all("Classes") if not v.get("deleted")]

    def ctx(self):
        s = self.cfg("settings", {})
        return {"offer": self.offer(), **{k: s.get(k) or {} for k in ("status", "alias", "map", "off")}}

    def accepted(self):
        sem = self.cfg("semester", "")
        return {v["key"]: v for _, v in self.x.all("Accepted") if v["on"] and v["sem"] == sem}

    def cases(self):
        c = self.ctx()
        return self.R.check(self.classes(), c) + self.R.checkOffer(c["offer"])

    def owners(self):
        return {k: v for k, v in self.x.all("Owners") if v}

    def log(self, what, before=None, after=None):
        self.x.put("History", new_id(), {"at": now(), "by": self.name, "what": what, "before": before, "after": after})

    def change(self, what, cid, before, after):
        self.x.put("History", new_id(), {"at": now(), "by": self.name, "what": what, "cid": cid, "before": before,
                                         "after": None if after.get("deleted") else after})
        self.x.put("Classes", cid, after)

    def may_edit(self, e):
        if self.co:
            return True
        k = self.R.ownerKey(e)
        return bool(k) and self.owners().get(k) == self.email

    def draft_only(self):
        need(self.cfg("stage", "Draft") == "Draft",
             "রুটিন এখন রিভিউ বা অনুমোদনের ধাপে, তাই বদলানো যাবে না। কোঅর্ডিনেটর আগে খসড়ায় ফেরাবেন।")

    def load(self):
        ms, own = self.x.all("Members"), self.owners()
        ids = {k: f"m{i}" for i, (k, _) in enumerate(ms)}
        members = []
        for k, m in ms:
            v = {"id": ids[k], "name": m["name"], "role": m["role"], "active": m["active"]}
            if self.co:
                v["email"] = k
            members.append(v)
        return {
            "me": {"id": ids[self.email], "name": self.name, "role": self.role}, "rev": self.cfg("rev", 0),
            "stage": self.cfg("stage", "Draft"), "semester": self.cfg("semester", ""), "title": self.cfg("title", ""),
            "ctx": self.ctx(), "slots": [v for _, v in self.x.all("Slots")], "classes": self.classes(),
            "own": {k: ids.get(v, "") for k, v in own.items()}, "members": members, "accepted": self.accepted(),
            "requests": [{"id": k, **{a: b for a, b in v.items() if a != "email"}} for k, v in self.x.all("Requests")],
            "history": [{"id": k, **v} for k, v in self.x.last("History", 60)],
            "current": self.x.get("pub:Current", "current"), "releases": [v for _, v in self.x.all("pub:Releases")],
            "viewer": "",
        }

    # ---------- classes ----------
    def saveClass(self, cid, rev, x):
        self.draft_only()
        old = self.x.get("Classes", str(cid)) if cid else None
        need(not cid or old and not old.get("deleted"), "ক্লাসটি আর নেই। পাতাটি নতুন করে দেখা হচ্ছে।")
        if old:
            need(old["rev"] == rev, f"আপনার দেখার পর {old['by']} এই ক্লাস বদলেছেন। নতুন অবস্থা দেখে আবার চেষ্টা করুন।")
        x = x or {}
        p, t = self.R.parseCourse(str(x.get("course") or "")[:80]), up(str(x.get("teacher") or "")[:40])
        need(p["code"] and p["lt"] and p["label"] and re.fullmatch(r"[A-Z][A-Z0-9 ./,&+-]*", t),
             "কোর্স, সেকশন বা শিক্ষকের নাম ঠিক নেই।")
        same = lambda s: all(s[k] == x.get(k) for k in ("day", "room", "start", "end"))
        s = next((v for _, v in self.x.all("Slots") if same(v)), None)
        if not s and old and same(old):
            s = old  # keeps a specially typed time
        need(s, "এই দিন, সময় ও রুমের কোনো স্লট নেই।")
        n = {"code": p["code"], "lt": p["lt"], "label": p["label"], "teacher": t, "day": s["day"], "start": s["start"],
             "end": s["end"], "room": s["room"], "grid": s.get("type") or s.get("grid")}
        n["raw"] = self.R.courseText(n)
        need(self.may_edit(n) and (not old or self.may_edit(old)),
             "এই সেকশন আপনার দায়িত্বে নেই। দায়িত্বে থাকা সদস্যকে অনুরোধ পাঠান।")
        r = self.R.place(n, [c for c in self.classes() if c["id"] != cid], self.ctx())
        need(not r["errors"], "রাখা হয়নি। " + "\n".join(r["errors"]))
        nid = cid or new_id()
        n.update(rev=old["rev"] + 1 if old else 1, by=self.name, at=now())
        self.change("ক্লাস বদল" if old else "ক্লাস যোগ", nid, old, n)
        return {"id": nid, "rev": n["rev"], "warns": r["warns"]}

    def removeClass(self, cid, rev):
        self.draft_only()
        o = self.x.get("Classes", str(cid))
        if not o or o.get("deleted"):
            return {}
        need(self.may_edit(o), "এই সেকশন আপনার দায়িত্বে নেই।")
        need(o["rev"] == rev, "এর মধ্যে ক্লাসটি বদলেছে। নতুন অবস্থা দেখে আবার চেষ্টা করুন।")
        self.change("ক্লাস বাদ", cid, {"id": cid, **o}, {**o, "deleted": True, "rev": o["rev"] + 1, "by": self.name, "at": now()})

    def restoreClass(self, cid):
        """A removed class comes back only if its place is still free."""
        self.draft_only()
        o = self.x.get("Classes", str(cid))
        need(o and o.get("deleted"), "ফিরিয়ে আনার মতো কিছু নেই।")
        need(self.may_edit(o), "এই সেকশন আপনার দায়িত্বে নেই।")
        r = self.R.place(o, self.classes(), self.ctx())
        need(not r["errors"], "ফেরানো যায়নি। " + "\n".join(r["errors"]))
        self.change("ক্লাস ফেরানো", cid, None, {**o, "deleted": False, "rev": o["rev"] + 1, "by": self.name, "at": now()})

    # ---------- requests: a message to the owner, never an edit right ----------
    def requestChange(self, cid, text):
        o, text = self.x.get("Classes", str(cid)), T(text)[:500]
        need(o and text, "কী বদলাতে চান লিখুন।")
        self.x.put("Requests", new_id(), {"classId": cid, "key": self.R.ownerKey(o), "about": self.R.line(o), "text": text,
                                          "by": self.name, "email": self.email, "at": now(), "status": "open"})

    def closeRequest(self, rid, yes):
        r = self.x.get("Requests", str(rid))
        need(r, "অনুরোধটি নেই।")
        need(self.co or self.owners().get(r["key"]) == self.email, "এই অনুরোধ আপনার কাছে নয়।")
        self.x.put("Requests", rid, {**r, "status": "done" if yes else "declined", "closedBy": self.name, "closedAt": now()})

    # ---------- days off: every member may enter them, and the history shows who did ----------
    def saveOff(self, t, o):
        self.draft_only()
        t = up(t)[:40]
        need(re.fullmatch(r"[A-Z][A-Z0-9 .]*", t), "শিক্ষকের নাম ঠিক নেই।")
        s, n = self.cfg("settings", {}), self.R.cleanOff(o)
        s["off"] = s.get("off") or {}
        if n["days"] or n["times"]:
            s["off"][t] = {**n, "by": self.name, "at": now()}
        else:
            s["off"].pop(t, None)
        self.setcfg("settings", s)
        self.log(f"{t}-এর ছুটি: " + (", ".join([BD[d] for d in n["days"]] + [f"{BD[v['day']]} {self.R.span(v)}" for v in n["times"]]) or "কিছু নেই"))

    # ---------- coordinator ----------
    def acceptCase(self, key, reason):
        reason = T(reason)[:300]
        f = next((f for f in self.cases() if f["key"] == key), None)
        need(f, "বিষয়টি আর নেই।")
        need(reason, "কারণ লিখুন।")
        self.x.put("Accepted", new_id(), {"on": True, "key": key, "title": f["title"], "reason": reason, "by": self.name,
                                          "at": now(), "sem": self.cfg("semester", ""), "rev": self.cfg("rev", 0)})
        self.log(f"মেনে নেওয়া: {f['title']} ({reason})")

    def undoAccept(self, key):
        for k, v in self.x.all("Accepted"):
            if v["on"] and v["key"] == key:
                self.x.put("Accepted", k, {**v, "on": False, "undoneBy": self.name, "undoneAt": now()})
                self.log("মেনে নেওয়া বাতিল: " + v["title"])
        if self.cfg("stage") == "Approved":
            self.setcfg("stage", "Draft")

    def people(self, members):
        out = {}
        for m in (members or [])[:12]:
            e = T(m.get("email")).lower()
            need(re.fullmatch(r"[a-z0-9][^\s@]*@[^\s@]+\.[a-z]+", e) and e not in out, "ইমেইল ঠিক নেই বা দুবার আছে: " + e)
            out[e] = {"name": T(m.get("name"))[:60] or e.split("@")[0],
                      "role": "coordinator" if m.get("role") == "coordinator" else "member", "active": bool(m.get("active"))}
        return out

    def still_coordinator(self, people):
        m = people.get(self.email)
        return bool(m and m["role"] == "coordinator" and m["active"])

    def set_members(self, people):
        self.x.fill("Members", people.items())
        for e, _ in self.x.all("Passwords"):  # someone taken off the list loses the password too
            if e not in people:
                self.x.delete("Passwords", e)

    def saveMembers(self, members):
        p = self.people(members)
        need(self.still_coordinator(p), "নিজেকে কোঅর্ডিনেটর থেকে সরানো যাবে না।")
        self.set_members(p)
        self.x.fill("Owners", [(k, v) for k, v in self.owners().items() if v in p])
        self.log("সদস্য তালিকা বদল")

    def saveOwners(self, m):
        names, a = {k: v["name"] for k, v in self.x.all("Members")}, self.owners()
        b = {k: v for k, v in (m or {}).items() if v in names and KEY.fullmatch(k)}
        self.x.fill("Owners", b.items())
        who = lambda e: names.get(e, "কেউ নেই")  # names only: members can read the history
        self.log("দায়িত্ব ভাগ বদল। " + ", ".join(f"{k}: {who(a.get(k))} থেকে {who(b.get(k))}" for k in {**a, **b} if a.get(k) != b.get(k)))

    def importDraft(self, b, expected):
        """`expected`: number of live classes the coordinator saw being replaced."""
        self.draft_only()
        need(isinstance(b, dict) and b.get("format") == "te-routine/1" and isinstance(b.get("classes"), list)
             and isinstance(b.get("slots"), list) and b["slots"], "ফাইলটি এই সিস্টেমের নয়।")
        live = len(self.classes())
        need(live == expected, "এর মধ্যে খসড়া বদলেছে। আবার দেখে নিন।")
        C = []
        for c in b["classes"]:
            p, l = self.R.parseCourse(str(c.get("raw"))[:200]), c.get("label")
            if l and re.fullmatch(r"[A-Z]", str(l.get("letter") or "")):
                l = {"letter": l["letter"], "sec": int(l["sec"]), "sub": int(l.get("sub") or 0), "dash": bool(l.get("dash")),
                     "stream": l.get("stream") if l.get("stream") in STREAMS else ""}
            else:
                l = p["label"]
            need(c.get("day") in DAYS and is_int(c.get("start")) and is_int(c.get("end")) and c["end"] > c["start"],
                 f"একটি ক্লাসের দিন বা সময় ঠিক নেই: {c.get('raw')}")
            C.append((new_id(), {"code": p["code"], "lt": p["lt"], "label": l, "teacher": up(c.get("teacher"))[:40], "day": c["day"],
                                 "start": c["start"], "end": c["end"], "room": T(c.get("room")), "raw": T(c.get("raw")),
                                 "grid": "lab" if c.get("grid") == "lab" else "theory", "rev": 1, "by": self.name, "at": now()}))
        S = [(f"s{i}", {"day": s["day"], "type": "lab" if s.get("type") == "lab" else "theory", "room": T(s["room"]),
                        "start": int(s["start"]), "end": int(s["end"])}) for i, s in enumerate(b["slots"])]
        O, o = [], b.get("offer")
        if o:
            O = [(f"g{i}", g) for i, g in enumerate(o["groups"])] + [(f"r{i}", r) for i, r in enumerate(o["rows"])]
            O.append(("x", {k: o.get(k) or d for k, d in (("later", {}), ("same", {}), ("sure", {}), ("asks", []), ("load", {}))}))
        people = self.people(b["people"]) if b.get("people") else None
        need(people is None or self.still_coordinator(people),
             "ফাইলের কোঅর্ডিনেটরের ইমেইল আর আপনার অ্যাকাউন্ট এক নয়। কোঅর্ডিনেটরের অ্যাকাউন্ট দিয়ে ঢুকুন।")
        st = b.get("settings") or {}
        off = {up(t)[:40]: self.R.cleanOff(v) for t, v in (st.get("off") or {}).items()}
        saved = self.backup("Backup before import")
        self.x.fill("Slots", S)
        self.x.fill("Offer", O)
        self.x.fill("Classes", C)
        self.setcfg("settings", {**st, "off": off})
        if people:
            self.set_members(people)
            self.x.fill("Owners", [(k, v) for k, v in (b.get("owners") or {}).items() if KEY.fullmatch(k) and v in people])
        self.setcfg("semester", T(b.get("semester")))
        self.setcfg("title", T(b.get("title")))
        self.log(f"খসড়া আনা হয়েছে: {len(C)}টি ক্লাস, আগে ছিল {live}টি")
        return {"count": len(C), "backup": saved}

    def setTeacher(self, t, st):
        s, t = self.cfg("settings", {}), up(t)[:40]
        s["status"] = s.get("status") or {}
        if st in ("dept", "visit"):
            s["status"][t] = st
        else:
            s["status"].pop(t, None)
        self.setcfg("settings", s)
        self.log(f"{t}: " + {"dept": "বিভাগের শিক্ষক", "visit": "অন্য বিভাগের শিক্ষক"}.get(st, "বিভাগ জানা নেই"))

    def setNames(self, picks):
        """Real names for groups that were offered to a department or to a new teacher."""
        self.draft_only()
        o = self.offer()
        need(o, "কোর্স অফার নেই।")
        ids = [(k, v) for k, v in self.x.all("Classes") if not v.get("deleted")]
        picks = [{"code": str(p.get("code")), "lt": str(p.get("lt")), "key": str(p.get("key")), "name": str(p.get("name") or "")[:20]}
                 for p in (picks or [])[:80]]
        r = self.R.assign(o, picks, [v for _, v in ids])
        rk = [k for k, _ in self.x.all("Offer") if k[0] == "r"]
        for k, a, b in zip(rk, o["rows"], r["offer"]["rows"]):
            if a["teachers"] != b["teachers"]:
                self.x.put("Offer", k, b)
        for i in r["hit"]:
            v = r["list"][i]
            self.x.put("Classes", ids[i][0], {**v, "rev": v["rev"] + 1, "by": self.name, "at": now()})
        self.log(f"শিক্ষকের নাম বসানো, {len(r['hit'])}টি ক্লাসে")
        return {"count": len(r["hit"])}

    def gate(self):
        need(self.offer(), "কোর্স অফার নেই, তাই সব যাচাই করা যায়নি।")
        a = self.accepted()
        n = sum(1 for f in self.cases() if f["sev"] == "error" and f["key"] not in a)
        need(not n, bn(n) + "টি ভুল বাকি আছে।")
        need(self.classes(), "রুটিন খালি।")

    def setStage(self, st):
        need(st in STAGES, "ধাপটি ঠিক নেই।")
        if st == "Approved":
            need(self.cfg("stage") == "Under Review", "আগে রিভিউতে নিন।")
            self.gate()
        self.setcfg("stage", st)
        self.log("ধাপ: " + st)

    def publish(self):
        need(self.cfg("stage") == "Approved", "আগে অনুমোদন দিন।")
        self.gate()
        n = 1 + max([v["n"] for _, v in self.x.all("pub:Releases")], default=0)
        rows = [{"code": c["code"], "lt": c["lt"], "sec": self.R.lab(c["label"]), "teacher": c["teacher"], "day": c["day"],
                 "start": c["start"], "end": c["end"], "room": c["room"]} for c in self.classes()]  # public fields only
        self.x.put("pub:Rows", str(n), rows)
        self.x.put("pub:Releases", f"v{n}", {"n": n, "at": now(), "title": self.cfg("title", ""),
                                             "semester": self.cfg("semester", ""), "count": len(rows)})
        self.x.put("pub:Current", "current", {"n": n, "at": now()})
        self.setcfg("stage", "Draft")
        self.log(f"প্রকাশ: V{n}")
        return {"n": n}

    def rollback(self, n):
        need(any(v["n"] == n for _, v in self.x.all("pub:Releases")), "এই ভার্সন নেই।")
        self.x.put("pub:Current", "current", {"n": n, "at": now()})
        self.log(f"আগের ভার্সনে ফেরা: V{n}")
        return {"n": n}

    # ---------- backups (kept in the database, listed on the account page) ----------
    def backup(self, label="Backup"):
        name = f"{label} {now()}"
        bid = new_id()
        self.x.put("BackupData", bid, {t: self.x.all(t) for t in DRAFT_TABS})
        self.x.put("Backups", bid, {"name": name, "at": now(), "by": self.name, "count": len(self.classes())})
        return name

    def backupNow(self):
        return {"name": self.backup()}

    def restoreBackup(self, bid):
        """The draft goes back to the copy. Members, passwords and published versions stay as they are now."""
        self.draft_only()
        b, tabs = self.x.get("Backups", str(bid)), self.x.get("BackupData", str(bid))
        need(b and tabs, "ব্যাকআপটি নেই।")
        self.backup("Backup before restore")
        members, rev = dict(self.x.all("Members")), self.cfg("rev", 0)
        for t in DRAFT_TABS:
            if t == "Members":
                continue
            rows = tabs[t]
            if t == "Owners":
                rows = [r for r in rows if r[1] in members]
            self.x.fill(t, rows)
        self.setcfg("rev", rev)
        self.setcfg("stage", "Draft")
        self.log("ব্যাকআপ থেকে ফেরানো: " + b["name"])

    def newPassword(self, email):
        need(email != self.email, "নিজের পাসওয়ার্ড “নিজের পাসওয়ার্ড” অংশ থেকে বদলান।")
        m = self.x.get("Members", email)
        need(m, "সদস্যটি তালিকায় নেই।")
        p = auth.temp_password(self.x, email)
        self.log(f"{m['name']}-এর নতুন পাসওয়ার্ড বানানো হয়েছে")
        return p


BD = {"Saturday": "শনিবার", "Sunday": "রবিবার", "Monday": "সোমবার", "Tuesday": "মঙ্গলবার", "Wednesday": "বুধবার"}
MEMBER = {"saveClass", "removeClass", "restoreClass", "requestChange", "closeRequest", "saveOff"}
COORD = {"acceptCase", "undoAccept", "saveMembers", "saveOwners", "importDraft", "setTeacher", "setNames", "setStage",
         "publish", "rollback", "backupNow"}


def call(store, who, fn, args):
    """The only door for the browser. Unknown names are refused."""
    if fn == "getRev":
        with store.tx() as x:
            need(x.peek("Members", who["email"], {}).get("active"), "অনুমতি নেই।")
            return x.peek("Config", "rev", 0)
    if fn == "load":
        with store.tx() as x:
            return Desk(x, who).load()
    need(fn in MEMBER or fn in COORD, "অনুরোধটি ঠিক নেই।")
    op, *args = args
    need(re.fullmatch(r"[A-Za-z0-9_-]{8,64}", str(op)), "অনুরোধটি ঠিক নেই। পাতাটি আবার খুলুন।")
    return write(store, who, fn, args, op, fn in COORD)


def write(store, who, fn, args=(), op=None, coordinator=True):
    with store.tx(write=True) as x:
        d = Desk(x, who)
        need(d.co or not coordinator, "এটি শুধু কোঅর্ডিনেটর করতে পারেন।")
        key = f"{d.email}|{op}"
        if op:  # the same operation never runs twice
            old = x.get("Ops", key)
            if old:
                return old["result"]
        r = getattr(d, fn)(*args)
        r = {} if r is None else r
        d.setcfg("rev", d.cfg("rev", 0) + 1)
        if op:
            x.put("Ops", key, {"at": now(), "result": r})
            x.forget_ops()
        return r


def backups(store, who):
    with store.tx() as x:
        d = Desk(x, who)
        need(d.co, "এটি শুধু কোঅর্ডিনেটর করতে পারেন।")
        return [{"id": k, **{a: v[a] for a in ("name", "by", "count")}} for k, v in reversed(x.all("Backups"))]


def accounts(store, who):
    with store.tx() as x:
        d = Desk(x, who)
        need(d.co, "এটি শুধু কোঅর্ডিনেটর করতে পারেন।")
        pw = dict(x.all("Passwords"))
        return [{"email": k, "me": k == d.email, **m, "password": "none" if k not in pw else "temp" if pw[k]["must_change"] else "own"}
                for k, m in x.all("Members")]


def routine(store):
    """The published routine, for everyone. It never touches the draft."""
    with store.tx() as x:
        c = x.peek("pub:Current", "current")
        if not c:
            return None
        r = x.peek("pub:Releases", f"v{c['n']}")
        return {"version": c["n"], "title": r["title"], "at": r["at"], "classes": x.peek("pub:Rows", str(c["n"]), [])}
