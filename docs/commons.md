# Integració amb Commons

## Dos modes d'execució

Sense `EDUTICTAC_ID_API_URL`, Play treballa de forma independent. No necessita
la base de dades, el portal ni Authentik de Commons. No definiu esta variable
per a una demo anònima.

| Variable | Ús |
| --- | --- |
| `HOST`, `PORT` | Adreça i port del servidor; en local useu `127.0.0.1` |
| `URL_PREFIX` | Ruta pública, buida o `/play` |
| `PLAY_DATA_DIR` | Directori de dades persistents |
| `PLAY_ANONYMOUS_TTL_SECONDS` | Caducitat anònima, 86400 segons per defecte |
| `PLAY_ANONYMOUS_MAX_BYTES` | Espai total a partir del qual es rebutgen activitats anònimes noves; 0, sense límit, per defecte |
| `PLAY_PURGE_INTERVAL_SECONDS` | Interval de neteja, 3600 segons; 0 el desactiva |
| `EDUTICTAC_PLAY_ADMIN_TOKEN` | Borrat administratiu opcional; useu un secret propi |
| `PLAY_DEMO_COMMONS_URL` | Enllaç de la demo cap a Commons |
| `EDUTICTAC_ID_API_URL` | API d'identitat; activa el mode integrat |
| `EDUTICTAC_AUTH_ME_URL` | Consulta d'identitat, per defecte `/api/auth/me` de l'API |
| `EDUTICTAC_PLAY_APP_ID`, `EDUTICTAC_ID_APP_TOKEN` | Aplicació registrada per a llançaments i resultats |
| `PLAY_COMMONS_URL` | URL del portal que servix el xip de compte |
| `PLAY_TEACHER_LOGIN_URL` | Entrada docent |
| `RECURSOS_API_URL`, `PLAY_INGEST_TOKEN`, `PLAY_PUBLIC_URL` | Publicació de continguts en Recursos |
| `PLAY_REBOST_API_URL` | Selector de mitjans del Rebost, opcional |
| `PLAY_BANKS_ENABLED` | Activa bancs externs d'imatges amb valor 1 |

La revisió docent continua consultant la identitat en el servidor. Els tokens
i les cookies no s'han de posar en el repositori. Els contractes de llançament,
resultats, revisió i publicació es mantenen; les proves locals usen servidors
simulats. El xip de compte es carrega del portal configurat, també en execució.
La preferència d'idioma es distribuïx amb Play i ja no depén d'una importació
de codi de Commons durant la compilació.

## Incorporar una revisió en Commons

Commons manté `services/play/` com a còpia del servei. Per evitar que la
compilació o Docker requerisquen accés a GitHub, no és un submòdul. El
repositori de Play és la font dels canvis nous. No hi ha sincronització ni
desplegament automàtics.

Des d'un checkout net de Play, amb la revisió desitjada i les proves passades:

```sh
npm ci
npm run build
git diff --exit-code
python3 scripts/export-runtime.py --output /tmp/edutictac-play-runtime.tar
```

L'exportador només inclou fitxers versionats del servei: mai dades locals,
credencials, `.env`, `node_modules` ni proves. El fitxer `UPSTREAM.json` de
l'arxiu identifica el commit exacte de Play.

En un checkout net i actualitzat de la branca de Commons on es vol integrar:

```sh
tar -xf /tmp/edutictac-play-runtime.tar -C services/play
npm run build:play
python3 -m pytest tests/test_play_export.py tests/test_play_cache.py tests/test_play_reviews.py tests/test_play_rebost.py tests/test_play_banks.py -q
npm run test:play
git diff -- services/play
```

Reviseu també els fitxers eliminats entre revisions de Play: l'extracció de
l'arxiu substituïx fitxers però no elimina fitxers antics. Commitegeu explícitament
només els canvis del servei i `services/play/UPSTREAM.json` després de revisar-los.
La configuració Vite de Commons pot continuar compilant `services/play/src/main.js`.
Les proves d'identitat i llançament de Commons es passen allí abans d'una release.

La demo existent no canvia pel fet de crear este repositori. El següent
desplegament de Play ha de prendre el codi d'este repositori o d'una còpia
identificada amb `UPSTREAM.json`.
