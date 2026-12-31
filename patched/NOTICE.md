# NOTICE — modified Calibre-Web files

The files in this directory (`web.py`, `detail-caliblur.html`,
`detail-standard.html`, and the compiled Hungarian translation in
`translations/`) are modified files from **Calibre-Web**
(https://github.com/janeczku/calibre-web), tested against Calibre-Web 0.6.28
(nightly c9b2e58).

Calibre-Web is free software under the **GNU General Public License v3**
(see `../LICENSE-GPL-3.0.txt`). These files remain under that license, and
their original copyright notices are unchanged.

What the "Send to BOOX" patch changes in them:

- `web.py` — one added route, `/sendtoboox/<book_id>`, with its helpers
  (marked `BOOX-SEND PATCH v2.0` in the file).
- `detail-caliblur.html`, `detail-standard.html` — the "Send to BOOX" button
  and its feedback script on the book page (marked `BOOX-SEND PATCH v2.0`).
- `translations/hu/.../messages.mo` — the button label's Hungarian string,
  compiled from Calibre-Web's Hungarian translation plus the patch's strings.

Everything else in this repository (notably `patch.py`, which generates these
files from a pristine Calibre-Web tree) is this project's own code, under the
MIT license (see `../LICENSE`).
