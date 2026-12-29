"""TE class routine: a public page with the published routine, and a desk for the members who make it."""
import logging
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

from routine import auth, server
from routine.store import PostgresStore, SqliteStore

HERE = Path(__file__).parent
log = logging.getLogger("routine")
st.set_page_config(page_title="TE রুটিন", page_icon="📅", layout="wide")
st.html("""<style>
  .stAppHeader, .stAppToolbar, footer { display: none }
  .stMainBlockContainer { padding: .6rem 1rem 0 }
  .stMainBlockContainer iframe { height: calc(100dvh - 5rem) !important; min-height: 420px; border: 0 }
</style>""")
desk_ui = components.declare_component("routine_desk", path=str(HERE / "ui" / "desk"))
viewer_ui = components.declare_component("routine_viewer", path=str(HERE / "ui" / "viewer"))


def secret(name, default=""):
    try:
        return str(st.secrets.get(name, default))
    except FileNotFoundError:
        return default


@st.cache_resource(show_spinner="সার্ভার চালু হচ্ছে…")
def open_store(url, local):
    if url:
        return PostgresStore(url)
    return SqliteStore(HERE / "local.db") if local else None


def page(ui, key, answer):
    """Show one of the HTML pages and answer the one call it is waiting for."""
    ask, reply = st.session_state.get(key), st.session_state.get(key + ":reply")
    if ask and (not reply or reply["id"] != ask["id"]):
        try:
            reply = {"id": ask["id"], "ok": True, "result": answer(str(ask["fn"]), list(ask["args"]))}
        except server.RoutineError as e:
            reply = {"id": ask["id"], "ok": False, "error": str(e)}
        except Exception:
            log.exception("call failed: %s", ask.get("fn"))
            reply = {"id": ask["id"], "ok": False, "error": "সার্ভারে সমস্যা হয়েছে, কিছু বদলায়নি। একটু পরে আবার চেষ্টা করুন।"}
        st.session_state[key + ":reply"] = reply
    ui(reply=reply, key=key, default=None)


def show_viewer():
    def answer(fn, args):
        server.need(fn == "getRoutine", "অনুরোধটি ঠিক নেই।")
        return server.routine(store)
    page(viewer_ui, "viewer", answer)


def sign_in(who):
    for k in [k for k in st.session_state if k != "who"]:
        del st.session_state[k]
    st.session_state.who = who
    st.rerun()


def sign_out():
    st.session_state.clear()
    st.rerun()


def narrow():
    return st.columns([1, 1.3, 1])[1]


def login_form():
    with narrow(), st.form("login"):
        st.subheader("সদস্য লগইন / Member login")
        email = st.text_input("ইমেইল / Email", autocomplete="username")
        password = st.text_input("পাসওয়ার্ড / Password", type="password", autocomplete="current-password")
        if st.form_submit_button("লগইন / Log in", type="primary"):
            try:
                who = auth.login(store, email, password)
            except auth.AuthError as e:
                st.error(str(e))
            else:
                sign_in(who)


def setup_form():
    with narrow(), st.form("setup"):
        st.subheader("প্রথম সেটআপ / First setup")
        st.write("কোঅর্ডিনেটরের অ্যাকাউন্ট বানান। এটি একবারই করতে হয়। / Create the coordinator's account. This is done once.")
        code = st.text_input("সেটআপ কোড / Setup code", type="password", autocomplete="off")
        name = st.text_input("কোঅর্ডিনেটরের নাম / Coordinator's name")
        email = st.text_input("ইমেইল / Email", autocomplete="username", help="খসড়া ফাইলের কোঅর্ডিনেটরের ইমেইলটিই দিন। / Use the coordinator email that is in the draft file.")
        a = st.text_input("নতুন পাসওয়ার্ড / New password", type="password", autocomplete="new-password")
        b = st.text_input("আবার লিখুন / Repeat it", type="password", autocomplete="new-password")
        if st.form_submit_button("অ্যাকাউন্ট বানান / Create account", type="primary"):
            try:
                if a != b:
                    raise auth.AuthError("দুই পাসওয়ার্ড এক নয়। / The two passwords differ.")
                who = auth.first_setup(store, secret("SETUP_CODE"), code, name, email, a)
            except auth.AuthError as e:
                st.error(str(e))
            else:
                sign_in(who)


def password_form(who):
    with st.form("password", clear_on_submit=True):
        st.subheader("নিজের পাসওয়ার্ড / Your password")
        if who["must_change"]:
            st.info("শুরু করার আগে নিজের পাসওয়ার্ড বসান। / Set your own password before you start.")
        old = st.text_input("এখনকার পাসওয়ার্ড / Current password", type="password", autocomplete="current-password")
        a = st.text_input("নতুন পাসওয়ার্ড / New password", type="password", autocomplete="new-password")
        b = st.text_input("আবার লিখুন / Repeat it", type="password", autocomplete="new-password")
        if st.form_submit_button("পাসওয়ার্ড বদলান / Change password", type="primary"):
            try:
                if a != b:
                    raise auth.AuthError("দুই পাসওয়ার্ড এক নয়। / The two passwords differ.")
                st.session_state.who = auth.change_password(store, who, old, a)
            except auth.AuthError as e:
                st.error(str(e))
            else:
                st.session_state.note = "পাসওয়ার্ড বদলানো হয়েছে। / Password changed."
                st.rerun()


def member_passwords(who):
    st.subheader("সদস্যদের পাসওয়ার্ড / Member passwords")
    st.write("বোতাম চাপলে একটি সাময়িক পাসওয়ার্ড আসবে। সেটি শুধু ওই সদস্যকে দিন। প্রথম লগইনে তিনি নিজেরটি বসাবেন। / "
             "Each button makes a temporary password. Give it only to that member, who replaces it at the first login.")
    state = {"none": "পাসওয়ার্ড নেই / none yet", "temp": "সাময়িক / temporary", "own": "নিজের / their own"}
    for m in server.accounts(store, who):
        a, b, c = st.columns([3, 2, 2], vertical_alignment="center")
        a.markdown(f"**{md(m['name'])}**  \n{md(m['email'])}")
        b.write(state[m["password"]] if m["active"] else "বন্ধ / inactive")
        if not m["me"] and c.button("নতুন পাসওয়ার্ড / New password", key="pw:" + m["email"], disabled=not m["active"]):
            st.session_state.shown = (m["name"], m["email"], server.write(store, who, "newPassword", [m["email"]]))
            st.rerun()
    if "shown" in st.session_state:
        name, email, p = st.session_state.shown
        st.success(f"{md(name)} ({md(email)}): এখনই কপি করুন, পরে আর দেখা যাবে না। / Copy it now, it is not shown again.")
        st.code(p, language=None)
        if st.button("লুকান / Hide"):
            del st.session_state.shown
            st.rerun()


def backup_list(who):
    st.subheader("ব্যাকআপ / Backups")
    items = server.backups(store, who)
    if not items:
        st.write("এখনো কোনো ব্যাকআপ নেই। / No backups yet.")
        return
    pick = st.selectbox("কোনটি / Which one", items, format_func=lambda b: f"{b['name']}, {b['count']}টি ক্লাস, {b['by']}")
    sure = st.checkbox("এখনকার খসড়ার জায়গায় এটি বসবে, বুঝেছি / I understand this replaces the current draft")
    if st.button("এই ব্যাকআপে ফিরুন / Restore this backup", disabled=not sure):
        server.write(store, who, "restoreBackup", [pick["id"]])
        st.session_state.note = "খসড়া ফেরানো হয়েছে। আগেরটিরও কপি রাখা আছে। / Draft restored. A copy of the previous one was kept."
        st.rerun()


def md(s):
    return "".join("\\" + c if c in "\\`*_{}[]()#+-.!|<>$~:" else c for c in str(s))


store = open_store(secret("DATABASE_URL"), secret("LOCAL_TRIAL") == "yes")
if store is None:
    st.error("DATABASE_URL is not set. Add it in the app's Secrets (see README).")
    st.stop()

who = st.session_state.get("who")
if not who:
    left, right = st.columns([5, 1.4], vertical_alignment="center")
    left.markdown("**TE রুটিন** · Department of Textile Engineering")
    want = right.toggle("সদস্য / Members", key="want_login")
    if not want:
        show_viewer()
    elif auth.is_new(store):
        setup_form()
    else:
        login_form()
    st.stop()

PAGES = {"desk": "রুটিন ডেস্ক / Desk", "public": "প্রকাশিত / Published", "account": "অ্যাকাউন্ট / Account"}
if who["must_change"]:
    with narrow():
        password_form(who)
        if st.button("বের হন / Log out"):
            sign_out()
    st.stop()
left, right = st.columns([5, 1.2], vertical_alignment="center")
where = left.segmented_control("পাতা", PAGES, format_func=PAGES.get, default="desk", key="where", label_visibility="collapsed")
if right.button("বের হন / Log out"):
    sign_out()

if where == "public":
    show_viewer()
elif where == "account":
    with st.columns([1, 4, 1])[1]:
        if note := st.session_state.pop("note", None):
            st.success(note)
        password_form(who)
        try:
            is_coordinator = bool(server.accounts(store, who))
        except server.RoutineError:
            is_coordinator = False
        if is_coordinator:
            try:
                member_passwords(who)
                backup_list(who)
            except server.RoutineError as e:
                st.error(str(e))
else:
    page(desk_ui, "desk", lambda fn, args: server.call(store, who, fn, args))
