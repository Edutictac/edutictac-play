# EduTicTac Play

Este repositori és la font de desenvolupament de Play. Els comentaris nous i la
documentació pròpia s'escriuen en valencià. La interfície manté ES, CA, VA i EN.

- Llegiu `README.md` i `docs/commons.md` abans de modificar la integració.
- `src/`: interfície Vue; `server.py`, `playcore/` i `recursos.py`: servidor.
- `public/` i `h5p-libraries/`: recursos distribuïts, també dins del Docker.
- Compileu amb `npm ci && npm run build` després de canviar la interfície.
- Proves: `python3 -m pytest -q` i `npm test`. Playwright necessita Chromium.
- No editeu el paquet compartit `playcore/edutictac_banks/` ací: els canvis
  corresponen al repositori `edutictac-banks`.
- Les proves d'accés del servidor d'identitat continuen en Commons; les proves
  pròpies de Play i els dobles dels serveis remots viuen ací.
- No publiqueu dades de `data/`, credencials ni fitxers `.env`.
- No desplegueu ni sincronitzeu una còpia de Commons automàticament. La còpia
  inclosa en Commons s'actualitza amb una revisió explícita i provada.
