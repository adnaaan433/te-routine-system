# TE Routine System

Class routine desk for the Department of Textile Engineering: members place classes in one shared draft, clashes are
refused, the coordinator approves and publishes, and everyone else sees the published routine without logging in.
Streamlit version of the Google Apps Script system.

## Put it online

1. **Supabase**: New project. Then Connect > **Session pooler** > copy the URI and put the database password in it.
   (Special characters in the password must be URL-encoded; a password of letters and digits avoids this.)
   The app makes its own table at the first start.
2. **Streamlit Community Cloud**: Create app > this repository > branch `main` > file `streamlit_app.py`.
   Under Advanced settings choose Python 3.13 and paste the two lines from `.streamlit/secrets.toml.example` with real values.
3. App settings > Sharing > make the app public. The code stays private; the draft needs a login.
4. Open the app straight away > **Members** > first setup: the setup code, and the coordinator's own name, email and password.
   Use the coordinator email that is in the draft file, otherwise the import is refused.
5. Desk > Coordinator > Import draft > `TE_Spring_2027_start.json`. **Do not commit that file**, it holds emails.
6. Account > Member passwords: make a temporary password for each member and give it to them privately.

## Good to know

- Refreshing the browser logs you out.
- Backups: Coordinator > Keep a backup copy; restore on the Account page. A copy is also made before every import.
- Keep two active coordinators. If the only coordinator forgets the password, nobody can reset it from the app.
- Excel: download the .json from the coordinator page and load it in the "TE routine desk" page, as before.

## Code

| File | What it does |
|---|---|
| `ui/desk/rules.js` | Every academic rule. Used by the browser and, unchanged, by the server |
| `ui/desk/index.html`, `ui/viewer/index.html` | The two pages (Bangla and English) |
| `ui/*/bridge.js` | Passes the pages' calls to Python |
| `routine/server.py` | What members and the coordinator may do |
| `routine/auth.py` | Passwords |
| `routine/store.py` | Postgres / SQLite storage |

Local trial: `pip install -r requirements.txt`, make `.streamlit/secrets.toml` with `LOCAL_TRIAL = "yes"` and a
`SETUP_CODE`, then `streamlit run streamlit_app.py`.

Tests: `python tests/test_security.py`, and
`python tests/compare_with_google.py Code.gs TE_Spring_2027_start.json 150 1` (needs Node; compares with the original server).
