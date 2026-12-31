# Calibre-Web "Send to BOOX" patch

Adds a **Send to BOOX** button to every book page in [Calibre-Web](https://github.com/janeczku/calibre-web).
One click sends the book straight to your BOOX e-reader over your local network,
using the BooxDrop API built into the reader. No cables, no extra containers,
no modified Calibre-Web image.

Tested with: **Calibre-Web 0.6.28** (nightly `c9b2e58`), themes **caliblur** and **standard**.

[![Buy Me a Coffee at ko-fi.com](https://storage.ko-fi.com/cdn/kofi6.png?v=6)](https://ko-fi.com/M4I02DIZ5C)

## Features

- Button on the book detail page, shown only to users with download permission
  and only when a target is configured.
- Format preference EPUB → MOBI → AZW3 → PDF, with correct MIME types.
- The reader's reachability is checked when you press send (not on every page
  load); if it is off or BooxDrop is not running, the send stops with a clear reason.
- Result feedback on the button itself: green check icon on success, red icon on
  failure, with the server's message (the reason) in the tooltip.
- Strict success validation of the BooxDrop response, a free-space check before
  uploading, and server-side logging of every send (`cps.booxsend` logger).
- Multiple named targets supported (a selector appears when more than one is set).
- Button label goes through Calibre-Web's translation system; a Hungarian
  translation ships in `patched/translations/`.

## How it works

`patch.py` modifies three files of a stock Calibre-Web installation:

- `cps/web.py` — adds the `/sendtoboox/<book_id>` route,
- `cps/themes/caliblur/templates/detail.html` and
  `cps/themes/standard/templates/detail.html` — add the button and its script.

The patched files are bind-mounted over the container's files, so the stock
image stays untouched and updatable. The patch is **idempotent** (safe to run
twice) and **fails loudly** if an upstream anchor it looks for has moved, so a
Calibre-Web update cannot silently break the feature.

## Requirements

- Calibre-Web running in Docker.
- A BOOX reader with **BooxDrop** running, reachable on the local network.
- Python 3 to run the patch (once, at install or update time).

## Installation (bind-mount route)

1. Get pristine copies of the three files from *your* Calibre-Web version,
   e.g. from the running container:

   ```
   docker cp calibre-web:/app/calibre-web/cps/web.py .
   docker cp calibre-web:/app/calibre-web/cps/themes/caliblur/templates/detail.html .
   docker cp calibre-web:/app/calibre-web/cps/themes/standard/templates/detail.html .
   ```

   Arrange them as an app tree (`cps/web.py`, `cps/themes/...`) in one folder.
   If your version matches the tested one, you can also use the ready-made
   files in `patched/` directly and skip step 2.

2. Run the patch against that tree:

   ```
   python3 patch.py /path/to/app-tree
   ```

3. Wire the patched files and the target into your compose file — see
   `docker-compose.boox.example.yml` for a complete snippet. In short:

   - environment: `BOOXDROP_URL=http://<your-boox-ip>:8085`
   - bind mounts for `web.py`, `detail-caliblur.html`, `detail-standard.html`
     over the container's files,
   - optionally the translations mount if you want a localized button label.

4. Restart the container and open any book page: the BOOX button sits with the
   other action buttons.

## Configuration

| Variable | Meaning |
|---|---|
| `BOOXDROP_URL` | Single target, e.g. `http://<boox-ip>:8085` (your reader's address). |
| `BOOXDROP_TARGETS` | Several named targets: `Living room=http://…:8085;Bedroom=http://…:8085` (separated by `;`). Takes precedence over `BOOXDROP_URL`. |

There is **no built-in default address**: with neither variable set, the button
stays hidden and nothing is sent anywhere.

## Updating Calibre-Web

1. Take the new version's pristine files (step 1 above).
2. Re-run `patch.py` on them. If it stops with an anchor error, the upstream
   templates changed — the anchors in `patch.py` need adjusting; do not force it.
3. Replace the bind-mounted files with the newly patched ones and restart.

## Security note

**BooxDrop has no authentication.** Anyone who can reach the reader on the
network can upload files to it. Keep BooxDrop on your LAN or VPN only — never
expose it, or a port forward to it, to the internet.

## Troubleshooting

- **No button on the book page** — the user needs the download permission, a
  target variable must be set, and the container must have been restarted with
  the mounts in place.
- **Red icon after sending** — hover/tap the button: the tooltip shows the
  reason. Details are in the Calibre-Web log under the `cps.booxsend` logger.
- **Reader "not reachable"** — is it switched on, on the same network, and is
  BooxDrop started on it?

## Contributing

Bug reports and pull requests are welcome.

- Please state the Calibre-Web version (and theme) you tested with.
- Keep the patch idempotent, and keep the anchor checks failing loudly.
- If you change the injected JavaScript, syntax-check the rendered script
  before submitting (the templates contain Jinja placeholders; check the
  rendered output, not the raw patch source).

## License

This project's own code (`patch.py`, the examples and this documentation)
is MIT-licensed — see `LICENSE`.

The files in `patched/` are modified files from Calibre-Web and remain
under the **GNU General Public License v3** — see `LICENSE-GPL-3.0.txt`
and `patched/NOTICE.md`. Their original copyright notices are unchanged.

This project is not affiliated with the Calibre-Web project or with BOOX;
the names are used only to describe what the patch works with.
