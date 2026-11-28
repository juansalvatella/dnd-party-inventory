# Eines que ja existeixen

Revisat el novembre de 2026.

Aquesta taula vol una sola pàgina, en català, al NAS de casa: un inventari compartit, les monedes de la party i un historial de qui ha agafat què. Sense fitxes de personatge, sense comptes per jugador i sense un VTT en marxa. El codi d'aquest repositori és nou. No és un fork i no copia el codi de les eines de sota.

## D&D Beyond — Party Inventory

- [Anunci](https://www.dndbeyond.com/posts/2050-new-party-inventory-hoard-treasure-together-on) (9 de setembre de 2025) i [FAQ](https://dndbeyond-support.wizards.com/hc/en-us/articles/40964522619540-Shared-Party-Inventory-FAQ).
- Inventari compartit dins les fitxes d'una campanya: objectes, contenidors, monedes i equipar des de la party. Abans d'aquesta data, els grups es passaven un full de càlcul o una fitxa anomenada «inventari compartit».
- Demana comptes de Wizards, una campanya i la seva interfície. No es pot allotjar al NAS ni posar-la en català.

## Foundry VTT

Aquests mòduls viuen dins Foundry. Per consultar el botí al mòbil cal tenir el món obert.

- [Item Piles](https://foundryvtt.com/packages/item-piles/). Piles, cofres, mercaders i intercanvis sobre el mapa. Resol el botí del món, no la llista persistent de la party.
- [Quartermaster](https://foundryvtt.com/packages/quartermaster) ([codi](https://github.com/Lipton1010/quartermaster)). Cofre compartit, monedes, historial i preparació de botí del DM. Pensat per anar al costat d'Item Piles, dins Foundry 14 i el sistema de D&D 5e.
- [Sephral's Loot Ledger](https://foundryvtt.com/packages/sephrals-loot-ledger). Inventari compartit, repartiment de monedes, historial i un torn de «necessito / vull / passo» després del combat. El client del DM ha d'estar en línia perquè canviï de mans res.

## Aplicacions independents

- [Bag of Holding](https://github.com/DovarFalcone/bag-of-holding) (DovarFalcone). FastAPI, React i Docker. Objectes, contenidors, monedes, personatges i un registre de canvis. L'arquitectura és més gran del que necessitem i el model gira al voltant de qui porta cada cosa.
- [InventarWerk](https://github.com/NamelessGroup/InventarWerk). Diversos inventaris, diners, notes de DM i Docker, amb comptes (Discord) i opció de Postgres. És un producte de compartir inventaris, no una pàgina de taula en català.
- [ttrpg-inventory](https://github.com/beaurancourt/ttrpg-inventory). Inventari de party en temps real, monedes, pes i historial. La base de dades és Firebase, no un fitxer al NAS.
- [Villum](https://github.com/martynvdijke/dnd). Gestor de campanya sencer (wiki, mapes, combat, IA) amb un inventari de party a dins. Docker i SQLite, però arrossega tota la plataforma.
- [Holding of Bags](https://github.com/jfgen/holdingofbags). Tauler de botí amb backend i frontend separats i Postgres. El propi README encara deixa l'historial, les monedes per personatge i un Dockerfile de producció com a feina pendent.
- [Bag of Holding](https://github.com/TClark1011/bag-of-holding) (TClark1011). Next.js i Supabase, pensat per Vercel. No és un sol fitxer SQLite.

## Per què el fem igualment

Cap d'aquestes eines és una pàgina en català, oberta al mòbil a la taula, amb un sol contenidor Docker i la base de dades en un volum del NAS. Tampoc es queden en l'inventari compartit: o bé exigeixen les fitxes, o un VTT, o un compte per persona, o un gestor de campanya sencer. Aquí només hi ha el botí de la party, les cinc monedes, un repartiment entre N jugadors i l'historial.
