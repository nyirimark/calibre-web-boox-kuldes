import http.cookiejar
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

CW = "http://127.0.0.1:8083"
BOOX = sys.argv[1].rstrip("/")


def read_creds():
    raw = open(os.environ.get("CW_CREDS_FILE", os.path.expanduser("~/.wally-calibre")), encoding="utf-8").read().strip()
    try:
        d = json.loads(raw)
        if isinstance(d, dict):
            u = d.get("user") or d.get("username") or d.get("login")
            p = d.get("pass") or d.get("password") or d.get("pw")
            if u and p:
                return u, p
    except ValueError:
        pass
    lines = [l.strip() for l in raw.splitlines() if l.strip()]
    kv = {}
    for l in lines:
        if "=" in l:
            k, v = l.split("=", 1)
            kv[k.strip().lower()] = v.strip()
    if kv:
        u = kv.get("user") or kv.get("username") or kv.get("login")
        p = kv.get("pass") or kv.get("password") or kv.get("pw")
        if u and p:
            return u, p
    if len(lines) == 1 and ":" in lines[0]:
        u, p = lines[0].split(":", 1)
        return u.strip(), p.strip()
    if len(lines) >= 2:
        return lines[0], lines[1]
    raise SystemExit("CRED_FORMAT_HIBA")


def csrf_from(html):
    m = re.search(r'name="csrf_token"[^>]*value="([^"]+)"', html)
    if not m:
        m = re.search(r'value="([^"]+)"[^>]*name="csrf_token"', html)
    return m.group(1) if m else None


user, pw = read_creds()
cj = http.cookiejar.CookieJar()
opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))


def get(url, timeout=30):
    with opener.open(url, timeout=timeout) as r:
        return r.status, r.read().decode("utf-8", "replace")


def post(url, data, timeout=180):
    body = urllib.parse.urlencode(data).encode()
    req = urllib.request.Request(url, data=body, method="POST")
    try:
        with opener.open(req, timeout=timeout) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")


_, login_html = get(CW + "/login")
token = csrf_from(login_html)
post(CW + "/login", {"username": user, "password": pw,
                     "csrf_token": token, "remember_me": "y"})

try:
    _, st = get(CW + "/sendtoboox/status")
    print("STATUS:", st.strip()[:200])
except Exception as e:
    print("STATUS_HIBA:", e)

book_id = None
html = ""
for cand in ["15984"]:
    try:
        _, h = get(CW + "/book/" + cand)
        if "booxsendbtn" in h:
            book_id, html = cand, h
            break
    except Exception:
        pass
if not book_id:
    _, index = get(CW + "/")
    for cand in re.findall(r"/book/(\d+)", index):
        try:
            _, h = get(CW + "/book/" + cand)
            if "booxsendbtn" in h:
                book_id, html = cand, h
                break
        except Exception:
            continue
if not book_id:
    print("NINCS_E2E_KONYV")
    sys.exit(0)
print("KONYV_ID:", book_id)
print("GOMB_MARKER_V2:", "BOOX-SEND PATCH v2.0" in html)
print("GOMB_SZURKE_INDULAS:", ("btn-secondary" in html) and ("disabled" in html))
m = re.search(r'data-href="([^"]*sendtoboox[^"]*)"', html)
token = csrf_from(html)
send_url = urllib.parse.urljoin(CW, m.group(1).replace("&amp;", "&"))
status, resp = post(send_url, {"csrf_token": token})
print("SEND_HTTP:", status)
try:
    payload = json.loads(resp)
    item = payload[0] if isinstance(payload, list) and payload else {}
except ValueError:
    print("VALASZ_NEM_JSON:", resp[:200])
    sys.exit(0)
print("VALASZ_TIPUS:", item.get("type"))
print("VALASZ_UZENET:", item.get("message"))
if item.get("type") != "success":
    sys.exit(0)
mm = re.search(r"\((/storage/[^,)]+?)(?:,|\))", item.get("message", ""))
if not mm:
    print("NINCS_UTVONAL_A_VALASZBAN")
    sys.exit(0)
path = mm.group(1)
q = urllib.parse.quote(path, safe="")
with urllib.request.urlopen(BOOX + "/api/storage/file?args=" + q + "&sender=web",
                            timeout=60) as r:
    data = r.read()
print("ESZKOZON_ELLENORIZVE:", path, len(data), "bajt")
req = urllib.request.Request(BOOX + "/api/storage/delete?args=" + q, method="DELETE")
with urllib.request.urlopen(req, timeout=30) as r:
    print("TESZT_PELDANY_TOROLVE:", r.read().decode("utf-8", "replace")[:120])
