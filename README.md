# EduTicTac Play

Editor i reproductor d'activitats H5P pensat perquè l'alumnat puga crear-les
amb formularis breus. Inclou qüestionaris, memòria, relacionar, classificació,
ordenació, buits, sopa de lletres, targetes, mots encreuats i reptes compostos.
Permet previsualitzar, compartir per enllaç o QR i descarregar `.h5p` per a Moodle/Aules.

**Repositori de desenvolupament:** <https://github.com/Edutictac/edutictac-play>.
**Demo pública:** <https://edutictac.es/play/>.

## Desenvolupament local

Requisits: Python 3.11 o posterior, Node.js 22.12 o posterior i npm.

```sh
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements-dev.txt
npm ci
npm run build
HOST=127.0.0.1 PORT=8083 python3 server.py
```

Obriu <http://127.0.0.1:8083/>. Les activitats locals es guarden en `data/`
(fora de Git). Per provar la mateixa ruta de la demo, arranqueu amb
`URL_PREFIX=/play` i obriu <http://127.0.0.1:8083/play/>.
El servidor no carrega `.env` automàticament; configureu les variables en
l'entorn del procés. Vegeu [la configuració](docs/commons.md).

El mode independent funciona sense comptes ni serveis de Commons. Les activitats
anònimes són públiques i caduquen per defecte en 24 hores; la clau de creador
del navegador permet gestionar les pròpies. La revisió docent, els resultats
i la publicació en Recursos requerixen els serveis opcionals corresponents.

## Proves

```sh
python3 -m pytest -q
npx playwright install chromium
npm test
```

La suite prova l'exportació H5P, permisos, revisions i integracions amb serveis
simulats, així com la interfície en escriptori i mòbil. No necessita un Commons
en funcionament. Les proves específiques del servidor d'identitat es mantenen
en el repositori de Commons.

## Docker

```sh
docker build -t edutictac-play:dev .
docker run --rm -p 127.0.0.1:8083:8083 -v play-data:/app/data edutictac-play:dev
```

La imatge inclou el bundle versionat. Executeu `npm run build` abans de construir
una imatge amb canvis de Vue.

## Relació amb Commons

Play manté els contractes HTTP amb Commons i Rebost. Commons conserva una còpia
del servei per construir el seu conjunt de contenidors; el desenvolupament de
Play es fa ací. La incorporació de noves revisions es documenta en
[docs/commons.md](docs/commons.md).

L'historial anterior s'ha extret únicament de `services/play/` de Commons,
fins a `eebed641008043025c3f37b806b4baa3ef9809c5` (branca `feature/play-demo-qr`).
Les notes de disseny anteriors es conserven en `docs/legacy/` com a referència
històrica: les rutes i ordres d'aquelles notes poden correspondre al monorepositori.

## Llicència

El codi propi es distribuïx amb AGPL-3.0. Es conserven les llicències i els
avisos dels components de tercers: vegeu [NOTICES.md](NOTICES.md) i els fitxers
de llicència de les biblioteques H5P, Vue, fonts i reproductor.
