#!/usr/bin/env python3
"""Calibre-Web patch v2.0: "Send to BOOX" gomb + /sendtoboox utvonalak.

Repó: calibre-web-boox-kuldes (2.0 branch). Tesztelve: Calibre-Web 0.6.28
(nightly c9b2e581bca0dc0825241fdfc46221fd941d9d35) forrassal.
Hasznalat: python3 patch.py [APP_DIR]  (alapertelmezett: /app/calibre-web,
vagy a BOOX_PATCH_APP kornyezeti valtozo).

A patch idempotens: ismetelt futtatasnal a mar kesz reszeket kihagyja.
Ha egy horgony (anchor) nem talalhato az upstream forrasban, vagy regi
(1.x) BOOX patch nyomait leli, HIBAVAL all le, hogy egy upstream valtozas
vagy verzio-keveredes ne torhesse el hangtalanul a funkciot.
"""
import io
import os
import shutil
import subprocess
import sys

VERSION = "2.0"
MARKER = "BOOX-SEND PATCH v2.0"

ROUTE_CODE = r"""
# =====================================================================
# BOOX-SEND PATCH v2.0 -- "Send to BOOX" (BooxDrop) -- calibre-web-boox-kuldes
# =====================================================================
import logging as _boox_logging

_boox_log = _boox_logging.getLogger("cps.booxsend")
_boox_probe_cache = {}

_BOOX_FORMAT_PREF = ("EPUB", "MOBI", "AZW3", "PDF")
_BOOX_MIME = {
    "EPUB": "application/epub+zip",
    "MOBI": "application/x-mobipocket-ebook",
    "AZW3": "application/vnd.amazon.ebook",
    "PDF": "application/pdf",
    "TXT": "text/plain",
    "CBZ": "application/x-cbz",
    "CBR": "application/x-cbr",
}


def _boox_targets():
    # (nev, url) celok a kornyezetbol; nincs alapertelmezett cim.
    targets = []
    raw = os.environ.get("BOOXDROP_TARGETS", "").strip()
    if raw:
        for part in raw.split(";"):
            part = part.strip()
            if not part:
                continue
            if "=" in part:
                name, url = part.split("=", 1)
            else:
                name, url = "BOOX", part
            url = url.strip().rstrip("/")
            if url:
                targets.append((name.strip() or "BOOX", url))
    else:
        url = os.environ.get("BOOXDROP_URL", "").strip().rstrip("/")
        if url:
            targets.append(("BOOX", url))
    return targets


def _boox_device(url):
    # BooxDrop /api/device lekeres, 30 mp-es gyorsitotarral; hiba eseten None.
    import time
    import requests as _req
    now = time.time()
    cached = _boox_probe_cache.get(url)
    if cached and now - cached[0] < 30:
        return cached[1]
    info = None
    try:
        resp = _req.get(url + "/api/device", timeout=(2, 3))
        if resp.ok:
            info = resp.json()
    except Exception as ex:
        _boox_log.debug("BOOX proba sikertelen (%s): %s", url, ex)
    _boox_probe_cache[url] = (now, info)
    return info


def _boox_free_bytes(info):
    # Szabad hely becslese az /api/device storageTotal/storageUsed mezokbol.
    def _parse(value):
        try:
            text = str(value).replace(",", ".").strip().upper()
            for unit, mult in (("TB", 1024 ** 4), ("GB", 1024 ** 3),
                               ("MB", 1024 ** 2), ("KB", 1024)):
                if text.endswith(unit):
                    return int(float(text[: -len(unit)].strip()) * mult)
            return int(float(text))
        except (TypeError, ValueError):
            return None

    if not info:
        return None
    total = _parse(info.get("storageTotal"))
    used = _parse(info.get("storageUsed"))
    if total is None or used is None:
        return None
    return max(total - used, 0)


@web.route("/sendtoboox/<int:book_id>", methods=["POST"])
@login_required_if_no_ano
@download_required
def send_to_boox(book_id):
    import requests as boox_requests

    targets = _boox_targets()
    if not targets:
        _boox_log.error("BOOX kuldes: nincs beallitott cel "
                        "(BOOXDROP_URL / BOOXDROP_TARGETS hianyzik)")
        return make_response(jsonify([{"type": "danger",
                                        "message": _("BOOX sending is not configured on this server.")}]))
    wanted = request.args.get("target") or request.form.get("target")
    target_name, booxdrop_url = targets[0]
    if wanted:
        for name, url in targets:
            if name == wanted:
                target_name, booxdrop_url = name, url
                break

    device_info = _boox_device(booxdrop_url)
    if device_info is None:
        _boox_log.error("BOOX kuldes: az eszkoz nem erheto el (cel=%s)", target_name)
        return make_response(jsonify([{"type": "danger",
                                        "message": _("BOOX reader is not reachable - check that it is switched on and BooxDrop is running.")}]))

    book = calibre_db.get_filtered_book(book_id)
    if not book:
        return make_response(jsonify([{"type": "danger", "message": _("Book not found")}]))
    book_data = None
    for fmt in _BOOX_FORMAT_PREF:
        book_data = next((d for d in book.data if d.format.upper() == fmt), None)
        if book_data is not None:
            break
    if book_data is None and book.data:
        book_data = book.data[0]
    if book_data is None:
        return make_response(jsonify([{"type": "danger",
                                       "message": _("No downloadable format found")}]))
    book_dir = os.path.join(config.get_book_path(), book.path)
    disk_name = None
    try:
        for fname in os.listdir(book_dir):
            base, dot, ext = fname.rpartition(".")
            if dot and base == book_data.name and ext.lower() == book_data.format.lower():
                disk_name = fname
                break
    except OSError:
        disk_name = None
    if not disk_name:
        return make_response(jsonify([{"type": "danger",
                                       "message": _("Book file not found on disk")}]))
    file_path = os.path.join(book_dir, disk_name)
    try:
        file_size = os.path.getsize(file_path)
    except OSError:
        return make_response(jsonify([{"type": "danger",
                                       "message": _("Book file not found on disk")}]))

    free = _boox_free_bytes(device_info)
    if free is not None and file_size > free:
        _boox_log.error("BOOX kuldes: nincs eleg hely az eszkozon "
                        "(fajl=%d bajt, szabad=%d bajt, cel=%s)",
                        file_size, free, target_name)
        return make_response(jsonify([{"type": "danger",
                                        "message": _("Not enough free space on the BOOX device.")}]))

    mime = _BOOX_MIME.get(book_data.format.upper(), "application/octet-stream")
    try:
        with open(file_path, "rb") as book_file:
            boox_resp = boox_requests.post(booxdrop_url + "/api/storage/upload",
                                           files={"file": (disk_name, book_file, mime)},
                                           timeout=(3, 120))
        try:
            payload = boox_resp.json()
        except ValueError:
            payload = {}
        if boox_resp.ok and payload.get("successful") is True:
            ub.update_download(book_id, int(current_user.id))
            _boox_log.info("BOOX kuldes OK: book_id=%s format=%s meret=%d cel=%s utvonal=%s",
                           book_id, book_data.format.upper(), file_size,
                           target_name, payload.get("message", disk_name))
            return make_response(jsonify([{"type": "success",
                                           "message": _("Success! Book sent to BOOX (%(path)s, %(format)s)",
                                                        path=payload.get("message", disk_name),
                                                        format=book_data.format.upper())}]))
        _boox_log.error("BOOX kuldes sikertelen: book_id=%s cel=%s HTTP=%s valasz=%r",
                        book_id, target_name, boox_resp.status_code, payload)
    except Exception:
        _boox_log.exception("BOOX kuldes kivetel: book_id=%s cel=%s",
                            book_id, target_name)
    return make_response(jsonify([{"type": "danger",
                                   "message": _("Oops! Sending the book to BOOX failed. Please try again later.")}]))
"""

BUTTON_ANCHOR = """                        {% endif %}
                    {% endif %}
                    {% if entry.reader_list and current_user.role_viewer() %}"""

JS_ANCHOR = "{% block js %}"

BUTTON_JS = """                    <script>
                    (function () {
                        var btn = document.getElementById("booxsendbtn");
                        if (!btn) { return; }
                        var sel = document.getElementById("booxsend-target");
                        var baseHref = btn.getAttribute("data-href");
                        function applyTarget() {
                            var t = sel ? sel.value : "";
                            var href = t ? baseHref + "?target=" + encodeURIComponent(t) : baseHref;
                            if (window.jQuery) { window.jQuery(btn).data("href", href); }
                            btn.setAttribute("data-href", href);
                        }
                        if (sel) { sel.addEventListener("change", applyTarget); }
                        if (!window.jQuery) { return; }
                        var icon = btn.querySelector("i, span");
                        var defaultTitle = btn.title;
                        function setIcon(cls, color) {
                            if (!icon) { return; }
                            icon.className = cls;
                            icon.style.color = color || "";
                        }
                        window.jQuery(document).ajaxSend(function (event, xhr, settings) {
                            if (!settings.url || settings.url.indexOf("/sendtoboox/") === -1) { return; }
                            btn.disabled = true;
                            setIcon("bi bi-hourglass-split", "");
                            btn.title = "{{ _('Sending…') }}";
                        });
                        window.jQuery(document).ajaxComplete(function (event, xhr, settings) {
                            if (!settings.url || settings.url.indexOf("/sendtoboox/") === -1) { return; }
                            btn.disabled = false;
                            var ok = false;
                            var msg = "";
                            try {
                                var data = JSON.parse(xhr.responseText);
                                if (data && data.length) {
                                    msg = data[0].message || "";
                                    ok = (data[0].type === "success");
                                }
                            } catch (e) { msg = ""; }
                            if (ok) {
                                setIcon("bi bi-check-circle-fill", "#28a745");
                            } else {
                                setIcon("bi bi-x-circle-fill", "#dc3545");
                            }
                            btn.title = msg || defaultTitle;
                        });
                    })();
                    </script>"""

BUTTON_CALIBLUR = """                        {% endif %}
                    {% endif %}
                    {% if current_user.role_download() %}
                    <!-- BOOX-SEND PATCH v2.0 -->
                    <div class="btn-group" role="group" id="booxsend-group">
                        <input type="hidden" name="csrf_token" value="{{ csrf_token() }}">
                        <button id="booxsendbtn" type="button" class="btn btn-secondary sendbtn-form" data-href="{{ url_for('web.send_to_boox', book_id=entry.id) }}" title="{{ _('Send to BOOX reader (BooxDrop)') }}">
                            <i class="bi bi-tablet"></i> {{ _('Send to BOOX') }}
                        </button>
                        <select id="booxsend-target" class="form-select form-select-sm" style="display:none" aria-label="BOOX"></select>
                    </div>
                    {% endif %}
                    {% if entry.reader_list and current_user.role_viewer() %}"""

BUTTON_STANDARD = """                        {% endif %}
                    {% endif %}
                    {% if current_user.role_download() %}
                    <!-- BOOX-SEND PATCH v2.0 -->
                    <div class="btn-group" role="group" id="booxsend-group">
                        <input type="hidden" name="csrf_token" value="{{ csrf_token() }}">
                        <button id="booxsendbtn" type="button" class="btn btn-secondary sendbtn-form" data-href="{{ url_for('web.send_to_boox', book_id=entry.id) }}" title="{{ _('Send to BOOX reader (BooxDrop)') }}">
                            <span class="bi bi-tablet"></span> {{ _('Send to BOOX') }}
                        </button>
                        <select id="booxsend-target" class="form-select form-select-sm" style="display:none" aria-label="BOOX"></select>
                    </div>
                    {% endif %}
                    {% if entry.reader_list and current_user.role_viewer() %}"""

HU_STRINGS = [
    ("Send to BOOX", "Küldés BOOX-ra"),
    ("Checking BOOX availability…", "BOOX elérhetőségének ellenőrzése…"),
    ("BOOX reader is not reachable", "A BOOX olvasó nem érhető el"),
    ("Send to BOOX reader (BooxDrop)", "Küldés a BOOX olvasóra (BooxDrop)"),
    ("Sending…", "Küldés…"),
    ("BOOX sending is not configured on this server.",
     "A BOOX-küldés nincs beállítva ezen a szerveren."),
    ("Success! Book sent to BOOX (%(path)s, %(format)s)",
     "Siker! A könyv elküldve a BOOX-ra (%(path)s, %(format)s)"),
    ("Oops! Sending the book to BOOX failed. Please try again later.",
     "Hoppá! A könyv BOOX-ra küldése nem sikerült. Próbáld újra később."),
    ("Not enough free space on the BOOX device.",
     "Nincs elég szabad hely a BOOX eszközön."),
    ("Book not found", "A könyv nem található"),
    ("No downloadable format found", "Nem található letölthető formátum"),
    ("Book file not found on disk", "A könyvfájl nem található a lemezen"),
    ("BOOX reader is available", "A BOOX olvasó elérhető"),
    ("BOOX reader is not reachable - check that it is switched on and BooxDrop is running",
     "A BOOX olvasó nem érhető el — ellenőrizd, be van-e kapcsolva és fut-e a BooxDrop"),
]


def fail(msg):
    print("PATCH HIBA: " + msg, file=sys.stderr)
    sys.exit(1)


def read_file(path):
    with io.open(path, encoding="utf-8") as f:
        return f.read()


def write_file(path, content):
    with io.open(path, "w", encoding="utf-8") as f:
        f.write(content)


def patch_route(app):
    path = os.path.join(app, "cps", "web.py")
    content = read_file(path)
    if MARKER in content:
        print("PATCH: web.py mar 2.0-as, kihagyva")
        return
    if "def send_to_boox" in content:
        fail("web.py regi (1.x) BOOX patch-et tartalmaz; pristine forras kell")
    banner = "# ################################### Login Logout"
    if content.count(banner) != 1:
        fail("web.py: a Login Logout horgony nem egyertelmu")
    content = content.replace(banner, ROUTE_CODE.strip("\n") + "\n\n\n" + banner)
    write_file(path, content)
    print("PATCH OK: " + path + " (sendtoboox utvonalak, v2.0)")


def patch_button(app, theme, block):
    path = os.path.join(app, "cps", "themes", theme, "templates", "detail.html")
    content = read_file(path)
    if MARKER in content:
        print("PATCH: " + theme + " detail.html mar 2.0-as, kihagyva")
        return
    if "booxsendbtn" in content:
        fail(theme + " detail.html regi (1.x) BOOX patch-et tartalmaz; pristine forras kell")
    if content.count(BUTTON_ANCHOR) != 1:
        fail(theme + " detail.html: a gomb-horgony nem egyertelmu")
    if content.count(JS_ANCHOR) != 1:
        fail(theme + " detail.html: a js-horgony nem egyertelmu")
    content = content.replace(BUTTON_ANCHOR, block)
    content = content.replace(JS_ANCHOR, JS_ANCHOR + "\n" + BUTTON_JS)
    write_file(path, content)
    print("PATCH OK: " + path + " (BOOX gomb + js-blokk script, v2.0)")


def patch_translations(app):
    po_path = os.path.join(app, "cps", "translations", "hu", "LC_MESSAGES", "messages.po")
    if not os.path.exists(po_path):
        print("PATCH FIGYELEM: hu messages.po nincs meg, a forditas kimarad")
        return
    content = read_file(po_path)
    additions = []
    for msgid, msgstr in HU_STRINGS:
        if "\"" + msgid + "\"" not in content:
            additions.append((msgid, msgstr))
    if additions:
        with io.open(po_path, "a", encoding="utf-8") as f:
            for msgid, msgstr in additions:
                f.write("\nmsgid \"" + msgid + "\"\nmsgstr \"" + msgstr + "\"\n")
        print("PATCH OK: hu messages.po +" + str(len(additions)) + " BOOX szoveg")
    else:
        print("PATCH: hu messages.po mar tartalmazza a BOOX szovegeket")
    pybabel = shutil.which("pybabel")
    if pybabel:
        subprocess.run([pybabel, "compile", "-d",
                        os.path.join(app, "cps", "translations"), "-l", "hu"],
                       check=True)
        print("PATCH OK: hu messages.mo ujraforditva")
    else:
        print("PATCH FIGYELEM: pybabel nincs a PATH-ban, a .mo forditasa kimaradt")


def main():
    if len(sys.argv) > 1:
        app = sys.argv[1]
    else:
        app = os.environ.get("BOOX_PATCH_APP", "/app/calibre-web")
    print("BOOX patch v" + VERSION + " -- cel: " + app)
    patch_route(app)
    patch_button(app, "caliblur", BUTTON_CALIBLUR)
    patch_button(app, "standard", BUTTON_STANDARD)
    patch_translations(app)
    print("PATCH KESZ (v" + VERSION + ")")


if __name__ == "__main__":
    main()
