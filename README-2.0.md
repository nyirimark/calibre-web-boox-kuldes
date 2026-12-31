# BOOX-küldés patch 2.0 — változások és üzemeltetés

Állapot: ÉLESÍTVE 2026-12-31-én a NAS-on futó Calibre-Webben.
Tesztelt alap: Calibre-Web 0.6.28 (nightly c9b2e581bca0dc0825241fdfc46221fd941d9d35),
gyári linuxserver nightly image + bind-mountos patch-fájlok.

## Mi változott az 1.x-hez képest

Hibajavítás / robusztusság:
1. Szigorú siker-ellenőrzés: a küldés csak akkor sikeres, ha a BooxDrop válasza
   HTTP 200 és a `successful` mező kifejezetten `true`. Hiányzó mező = hiba.
2. A felületre csak rövid, általános hibaüzenet kerül; a részletek (HTTP-állapot,
   válasz, kivétel) a szerverlogba (`cps.booxsend` logger).
3. Szerveroldali naplózás minden küldésről (könyv, formátum, méret, cél, útvonal).
4. Szétválasztott időkorlátok: próba (2 mp kapcsolódás / 3 mp olvasás),
   feltöltés (3 mp / 120 mp) — az 1.x egységes 300 mp-e megszűnt.
5. Formátum-preferencia: EPUB → MOBI → AZW3 → PDF → első elérhető,
   formátumonként helyes MIME-típussal.
6. Fájlméret-ellenőrzés: küldés előtt a kód lekéri az eszköz szabad helyét
   (`/api/device` storageTotal/storageUsed), és túl nagy fájlt el sem indít.
7. A patch teljesen idempotens: a sablon-gomb beszúrása is védett az ismételt
   futás ellen (v2.0 marker), a régi (1.x) patch nyomait pedig hibával jelzi.

Használhatóság:
1. A gomb csak letöltési joggal jelenik meg (sablon-oldali `role_download()`
   feltétel + az útvonalak továbbra is `@download_required` védettek).
2. A sikerüzenet a formátumot is tartalmazza: „…(/útvonal, EPUB)".
3. Több nevesített cél támogatott a `BOOXDROP_TARGETS` változóból, a gomb
   mellett megjelenő választóval (csak 2+ cél esetén látszik).
4. Felületes (admin UI) beállítás patch-ként nem készült — a konfiguráció
   környezeti változós maradt (lásd lejjebb), rendezetten dokumentálva.
5. Küldés közben a gomb „Küldés…" állapotba vált és letiltódik
   (dupla kattintás ellen), a válasz után visszaáll.

Publikálhatóság:
1. Verziójelölés (BOOX-SEND PATCH v2.0) mindhárom patch-elt fájlban;
   a tesztelt Calibre-Web-verzió a patch.py fejlécében és itt rögzítve.
2. Újrapatch-elési ellenőrzőlista ebben a fájlban (lejjebb).
3. A horgony-ellenőrzés a patch része: hiányzó/eltolódott horgonynál a patch
   hibával leáll (negatív teszttel igazolva). Élő E2E ellenőrző script:
   `teszt/boox_e2e.py`.
4. Kész compose-részlet: `docker-compose.boox.example.yml`.
5. Biztonsági figyelmeztetés: lásd a külön szakaszt lejjebb.
6. A gomb és minden üzenet a Calibre-Web fordítási rendszerét (`_()`) használja,
   angol alapszöveggel; a magyar fordítás a patch része (lásd „Fordítás").

Külön kérések:
- Próba-jelzés: a gomb szürke és nem kattintható, amíg a BooxDrop nem érhető el;
  színes (aktív), ha elérhető. A próba szerveroldali (`/sendtoboox/status`),
  30 mp-es gyorsítótárral.
- Nincs beégetett alapértelmezett cím: hiányzó `BOOXDROP_URL` esetén a funkció
  kikapcsolt állapotú — a gombcsoport el sem jelenik, a POST útvonal naplózott,
  egyértelmű hibát ad.

## Konfiguráció (környezeti változók)

- `BOOXDROP_URL`: egyetlen cél, pl. `http://<eszkoz-ip>:8085`
- `BOOXDROP_TARGETS`: több cél, pl. `Olvasó1=http://<ip1>:8085;Olvasó2=http://<ip2>:8085`
  (ha meg van adva, ez él; a `BOOXDROP_URL` ilyenkor nem számít)
- Egyik sincs megadva: a funkció ki van kapcsolva.

## Fájlok és helyek

- Munkakönyvtár: `/volume2/DATA/calibre/calibreweb/plugins/boox-2.0-munka/`
  - `patch.py` — a 2.0-s patch (pristine upstream fájlokra futtatandó)
  - `patched/` — a jelenlegi nightlyból generált, élesített fájlok
  - `pristine/` — az image-ből kinyert eredeti fájlok (a patch alapja)
  - `teszt/boox_e2e.py` — élő E2E ellenőrzés (belépés → gomb → küldés →
    eszköz-oldali ellenőrzés → tesztpéldány törlése)
- Élő fájlok: `/volume2/DATA/calibre/calibreweb/plugins/boox/`
  (`web.py`, `detail-caliblur.html`, `detail-standard.html`)
- Rollback-mentés: `/volume2/DATA/calibre/calibreweb/plugins/boox-rollback-20261231-202903/`

## Visszaállítás menete (az 1.x állapotra)

1. A mentett fájlok visszamásolása (root jog kell, konténerből):
   `docker run --rm --entrypoint sh -v /volume2/DATA/calibre/calibreweb/plugins:/p lscr.io/linuxserver/calibre-web:nightly -c "cp /p/boox-rollback-20261231-202903/web.py /p/boox/web.py && cp /p/boox-rollback-20261231-202903/detail-caliblur.html /p/boox/detail-caliblur.html && cp /p/boox-rollback-20261231-202903/detail-standard.html /p/boox/detail-standard.html"`
2. `docker restart calibre-web`
3. Ellenőrzés: a belépőoldal HTTP 200-at ad, egy könyvoldal betölt.

## Újrapatch-elési ellenőrzőlista (Calibre-Web frissítés után)

1. Pristine `cps/web.py` és a két téma `detail.html` fájljának kinyerése az új
   image-ből (`docker run --rm --entrypoint cat <image> <útvonal>`).
2. `patch.py` futtatása a pristine fára (konténerben, az image pythonjával).
   Horgonyhiba esetén a patch hangosan leáll — ilyenkor a horgonyokat kell az új
   upstreamhez igazítani, nem a hibát megkerülni.
3. `python3 -m py_compile` a patch-elt web.py-ra; grep: v2.0 marker mindhárom
   fájlban, és ne legyen benne a régi beégetett cím.
4. Idempotencia-próba: második futtatás minden lépést kihagy, a fájlok nem
   változnak (sha256 egyezik).
5. Időbélyeges rollback-mappa az aktuális élő fájlokról.
6. Fájlcsere az élő `plugins/boox/` könyvtárban, `docker restart calibre-web`,
   belépőoldal HTTP 200.
7. `teszt/boox_e2e.py` futtatása (belép, küld egy könyvet, ellenőrzi az eszközön,
   a tesztpéldányt törli).

## Fordítás (hu)

A patch a hu `messages.po`-ba beírja a 12 BOOX-szöveget és pybabel-lel le is
fordítja a `messages.mo`-t — a kész fájl: `patched/translations/hu/LC_MESSAGES/messages.mo`.
A Dockerfile-os telepítésnél ez build közben megtörténik. A bind-mountos élő
telepítésben az aktiváláshoz egy további compose-mount kell:

    - ./plugins/boox-2.0-munka/patched/translations/hu/LC_MESSAGES/messages.mo:/app/calibre-web/cps/translations/hu/LC_MESSAGES/messages.mo:ro

Ez a mount még NINCS beállítva — nélküle a gomb felirata magyar felületen is
angolul („Send to BOOX") jelenik meg.

## Biztonsági megjegyzés

A BooxDrop API hitelesítés nélküli, helyi hálózati szolgáltatás: a címét senki
ne tegye ki az internet felé. A `/sendtoboox` útvonalak a Calibre-Webben
bejelentkezéshez és letöltési joghoz kötöttek, a célcímek csak szerveroldali
környezeti változóból jönnek.

## Korlátok

- „Már az eszközön van" előzetes ellenőrzés: a BooxDrop listázó végpontja
  almappákra üres választ ad, ezért megbízható fájlszintű előszűrés nem
  építhető rá. A 2.0 a szabad helyet ellenőrzi küldés előtt; a megérkezést a
  BooxDrop sikeres válasza és a naplóbejegyzés igazolja.
- A próba állapota oldalbetöltéskor frissül (30 mp-es szerveroldali gyorsítótár).

## Git

A 2.0-s munka ebben a munkakönyvtárban, helyi git-repóban, külön `2.0` branchen
van nyilvántartva; a GitHub-repó `main` ága érintetlen. A NAS-ról ehhez a
repóhoz jelenleg nincs működő hitelesítési út (a `github_homelab` kulcs csak a
homelab repóhoz használható), ezért a `2.0` branch pusholása külön lépés marad.

## Gomb-állapot javítás (2026-12-31)

- Gyökérok: a státuszlekérdező inline script a sablon `body` blokkjában volt,
  a jQuery viszont csak az oldal végén töltődik be, ezért a script az első
  feltételénél hangtalanul kilépett, és a gomb örökre szürke maradt.
- Javítás: a script átkerült mindkét detail-sablon `js` blokkjába (a jQuery
  után renderelődik), így a `/sendtoboox/status` lekérdezés minden
  oldalletöltéskor lefut.
- Új, látható állapotjelzés a gomb alatt (`#booxsend-status`): ellenőrzés /
  „BOOX elérhető" / „A BOOX olvasó nem érhető el — ellenőrizd, be van-e
  kapcsolva és fut-e a BooxDrop" — mobilon is olvasható, nem csak tooltip.
- Élesítés előtti mentés: `boox-rollback-20261231-204547/` (a javítás előtti
  2.0-s fájlokkal és visszaállítási leírással).


## 2.0 javitas (2026-12-31 este)

- Az oldalletolteskori allapotproba (es a /sendtoboox/status vegpont) kivezetve: a gomb normal, kattinthato allapotban jelenik meg; az eszkoz elerhetoseget a kuldes ellenorzi, feltoltes elott, es elerhetetlen eszkoznel rovid okkal leall.
- Kuldesi visszajelzes: zold pipa-ikon sikerre, piros ikon hibara, az ok a gomb tooltipjeben (a szerver uzenete).
- Hibajavitas: a korabbi statusz-script szintaxishibaja (menekites nelkuli idezojel egy JS-sztringben) az egesz scriptblokkot letiltotta, ezert ragadt a felulet az elerhetoseg-ellenorzes allapotaban. Az ikoncesere most className-alapu, beagyazott HTML-sztring nelkul, es a renderelt scriptre JS-szintaxis-kapu (node --check) fut elesites elott.
