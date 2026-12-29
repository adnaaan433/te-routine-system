"""Passwords: one per member, kept only as a salted scrypt hash."""
import base64
import hashlib
import hmac
import secrets
import time

from .rules import T

TRIES, WAIT = 6, 5 * 60
_N = dict(n=2 ** 14, r=8, p=1, dklen=32)
LETTERS = "abcdefghjkmnpqrstuvwxyz23456789"


class AuthError(Exception):
    pass


def _hash(password, salt):
    return hashlib.scrypt(password.encode(), salt=salt, **_N)


def _pack(password, must_change):
    salt = secrets.token_bytes(16)
    return {"salt": base64.b64encode(salt).decode(), "hash": base64.b64encode(_hash(password, salt)).decode(),
            "must_change": must_change, "ver": secrets.token_hex(8)}


_DUMMY = _pack("no such account", False)


def _ok(password, v):
    return hmac.compare_digest(_hash(password, base64.b64decode(v["salt"])), base64.b64decode(v["hash"]))


def check_new(password):
    if len(password) < 8:
        raise AuthError("পাসওয়ার্ড অন্তত ৮ অক্ষরের দিন। / Use at least 8 characters.")
    if len(password) > 200:
        raise AuthError("পাসওয়ার্ড বেশি লম্বা। / That password is too long.")


def is_new(store):
    with store.tx() as x:
        return not x.all("Members")


def first_setup(store, code, given, name, email, password):
    """Makes the first coordinator. Works only while there are no members, and only with the secret setup code."""
    if not code or len(code) < 8 or not hmac.compare_digest(code.encode(), given.strip().encode()):
        raise AuthError("সেটআপ কোড ঠিক নেই। / Wrong setup code.")
    email = T(email).lower()
    if "@" not in email or not T(name):
        raise AuthError("নাম ও ইমেইল দিন। / Enter a name and an email.")
    check_new(password)
    with store.tx(write=True) as x:
        if x.all("Members"):
            raise AuthError("সেটআপ আগেই হয়ে গেছে। / Setup is already done.")
        x.put("Members", email, {"name": T(name)[:60], "role": "coordinator", "active": True})
        x.put("Config", "stage", "Draft")
        x.put("Config", "semester", "")
        x.put("Passwords", email, _pack(password, False))
    return login(store, email, password)


def login(store, email, password):
    email, now = T(email).lower()[:200], time.time()
    bad = AuthError("ইমেইল বা পাসওয়ার্ড ঠিক নেই। / Wrong email or password.")
    with store.tx() as x:
        m, v, f = x.get("Members", email), x.get("Passwords", email), x.get("Tries", email, {"n": 0, "at": 0})
    if f["n"] >= TRIES and now - f["at"] < WAIT:
        raise AuthError("অনেকবার ভুল হয়েছে। ৫ মিনিট পরে চেষ্টা করুন। / Too many tries. Wait 5 minutes.")
    good = _ok(password[:200], v or _DUMMY) and bool(v and m and m["active"])
    if good:
        if f["n"]:
            with store.tx(write=True) as x:
                x.delete("Tries", email)
        return {"email": email, "ver": v["ver"], "must_change": v["must_change"]}
    if m:  # count only real accounts, so strangers cannot fill the table
        with store.tx(write=True) as x:
            f = x.get("Tries", email, {"n": 0, "at": 0})
            n = 1 if now - f["at"] >= WAIT else f["n"] + 1
            x.put("Tries", email, {"n": n, "at": now})
    raise bad


def change_password(store, who, old, new):
    check_new(new)
    if old == new:
        raise AuthError("আগেরটির চেয়ে আলাদা পাসওয়ার্ড দিন। / Choose a different password.")
    login(store, who["email"], old)
    with store.tx(write=True) as x:
        v = _pack(new, False)
        x.put("Passwords", who["email"], v)
    return {"email": who["email"], "ver": v["ver"], "must_change": False}


def temp_password(x, email):
    """A one-time password; its owner must replace it at the first login. Old sessions stop working."""
    p = "-".join("".join(secrets.choice(LETTERS) for _ in range(4)) for _ in range(3))
    x.put("Passwords", email, _pack(p, True))
    x.delete("Tries", email)
    return p
