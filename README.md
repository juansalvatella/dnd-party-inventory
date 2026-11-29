# Inventari de la party

Inventari compartit per a la taula, amb les regles de D&D 5e (2024). Una pàgina en català: els objectes de la party, les monedes (CP, SP, EP, GP, PP) i un historial de qui ha afegit o agafat què.

No hi ha fitxes de personatge. El que surt de l'inventari queda apuntat a l'historial, no en una bossa per jugador. Tothom amb l'enllaç veu i pot canviar el mateix inventari: les dades són a Supabase i els canvis arriben sols.

La pàgina pública és [https://juansalvatella.github.io/dnd-party-inventory/](https://juansalvatella.github.io/dnd-party-inventory/).

Les alternatives que ja existeixen, i per què no les fem servir, són a [docs/existing-tools.md](docs/existing-tools.md). Aquest codi és nou: no és un fork.

## Què fa

- Objectes amb nom, quantitat, pes (lb), valor (GP), notes, i si són màgics o demanen sintonia.
- Monedes de la party i el total en GP. 1 PP = 10 GP, 1 GP = 2 EP = 10 SP = 100 CP.
- Pes de l'inventari. Cinquanta monedes pesen 1 lb, com a les regles del 2024.
- Agafar una quantitat, editar o eliminar un objecte.
- Repartir les monedes entre N jugadors. Calcular no toca res; aplicar deixa només el romanent.
- Historial amb qui, què i quan (hora de Madrid). El nom es desa en aquest navegador.
- Els canvis d'una altra persona apareixen sense recarregar.

## En local

Cal Node 22.

```bash
npm install
npm test
npm run dev
```

Obre [http://localhost:5173/dnd-party-inventory/](http://localhost:5173/dnd-party-inventory/). `npm run build` deixa el lloc a `dist/`, que és el que es publica.

La clau de Supabase és la clau publicable, a [src/config.js](src/config.js). Les regles de seguretat de la base només deixen tocar les taules de l'inventari. L'esquema aplicat està documentat a [supabase/schema.sql](supabase/schema.sql); no cal tornar-lo a executar.

## Publicació

Cada push a `main` corre les proves, construeix la pàgina i la desplega a GitHub Pages (`.github/workflows/pages.yml`).
