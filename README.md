# Inventari de la party

Inventari compartit per a la taula, amb les regles de D&D 5e (2024). Una sola pàgina en català: els objectes de la party, les monedes (CP, SP, EP, GP, PP) i un historial de qui ha afegit o agafat què.

No hi ha fitxes de personatge. El que surt de l'inventari queda apuntat a l'historial, no en una bossa per jugador.

Les alternatives que ja existeixen, i per què no les fem servir, són a [docs/existing-tools.md](docs/existing-tools.md). Aquest codi és nou: no és un fork.

## Què fa

- Objectes amb nom, quantitat, pes (lb), valor (GP), notes, i si són màgics o demanen sintonia.
- Monedes de la party i el total en GP. 1 PP = 10 GP, 1 GP = 2 EP = 10 SP = 100 CP.
- Pes de l'inventari. Cinquanta monedes pesen 1 lb, com a les regles del 2024.
- Agafar una quantitat, editar o eliminar un objecte.
- Repartir les monedes entre N jugadors. Calcular no toca res; aplicar deixa només el romanent.
- Historial amb qui, què i quan (hora de Madrid). El nom es desa al navegador de cada jugador.
- Contrasenya opcional, una per a tota la taula.

La primera vegada, si la base de dades és nova, carrega un inventari d'exemple: pocions de curació, corda, torxes, racions, oli, un amulet sense identificar, i 1 PP, 36 GP, 4 EP, 22 SP i 15 CP.

## En local

Cal Python 3.12.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.asgi:app --host 0.0.0.0 --port 8080
```

Obre [http://localhost:8080](http://localhost:8080). La base de dades queda a `data/inventari.db`.

Per començar sense l'exemple, esborra el fitxer i arrenca amb `SEED=0`. El nom de la campanya es canvia amb `CAMPAIGN_NAME`.

```bash
SEED=0 CAMPAIGN_NAME="Els Corbs" uvicorn app.asgi:app --host 0.0.0.0 --port 8080
```

## Proves

```bash
pip install -r requirements-dev.txt
pytest
```

## Docker, al NAS

Un sol contenidor. El volum ha de ser un disc local: l'SQLite es corromp fàcilment en NFS o SMB. Si no hi ha altre remei, posa `SQLITE_JOURNAL=DELETE`.

```bash
docker compose up --build
```

El servei escolta el port 8080 dins del contenidor. A l'amfitrió, el port és `PORT` (per defecte també 8080). Les dades van a `DATA_PATH` (per defecte `./data`).

```bash
mkdir -p /volume1/docker/inventari/data
DATA_PATH=/volume1/docker/inventari/data PORT=8080 docker compose up -d --build
```

Contrasenya compartida, si la vols:

```bash
APP_PASSWORD='la-taula' docker compose up -d --build
```

Els valors estan recollits a [.env.example](.env.example). Docker Compose llegeix un fitxer `.env` del mateix directori si n'hi ha un. No el pugis al git.

Per buidar la campanya: atura el contenidor, esborra `inventari.db` del volum i torna'l a engegar amb `SEED=0`.

El contenidor corre com a root perquè pugui crear el fitxer al volum. No obris el port a internet sense la contrasenya i, si pots, un proxy amb HTTPS davant. Darrere d'un proxy invers del NAS n'hi ha prou amb el port intern.

## Variables

| Variable | Per defecte | Què fa |
| --- | --- | --- |
| `DATA_DIR` | `data` en local, `/data` al contenidor | Carpeta de l'SQLite |
| `DATA_PATH` | `./data` | Carpeta de l'amfitrió que es munta a `/data` |
| `APP_PASSWORD` | buit | Si té valor, cal aquesta contrasenya. Si és buit, la pàgina és oberta |
| `SEED` | `1` | Exemple només si la base de dades encara no existeix |
| `CAMPAIGN_NAME` | `La party` | Títol de la pàgina |
| `SQLITE_JOURNAL` | `WAL` | `DELETE` si el volum no és un disc local |
| `PORT` | `8080` | Port publicat a l'amfitrió |
