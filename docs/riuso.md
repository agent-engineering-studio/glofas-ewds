# Per un ente pubblico

Questa pagina è per chi lavora in un Comune, in una Provincia o in una
protezione civile e vuole mettere sul proprio sito il fiume del territorio.

## Che cosa ottieni

Una pagina web, in italiano e in inglese, costruita con Bootstrap Italia, che
per un luogo mostra:

- **il fiume più vicino** e quanto ci si può fidare del modello su quel fiume;
- **la portata dell'ultimo giorno** rispetto alla storia di quello stesso fiume;
- **il picco previsto** per la settimana, il periodo di ritorno che raggiunge,
  quanti dei 51 scenari della previsione lo confermano;
- **quanto sono vecchi i dati**, in alto, prima dei numeri.

I numeri vengono da GloFAS, il modello dei fiumi del servizio Copernicus per la
gestione delle emergenze. La pagina non li calcola: li legge.

## Che cosa non è

**Non è un sistema di allerta e non lo deve diventare.** Non mostra aree
allagate, non mostra la pioggia, non dà un livello di rischio. L'allerta
ufficiale è il bollettino della protezione civile: la pagina lo dice in ogni
schermata.

E c'è un limite da conoscere prima di pubblicarla: **GloFAS non vede le
alluvioni lampo.** Su 41 alluvioni italiane note dal 1997, il modello ha
raggiunto la propria soglia dei 2 anni in 25 delle 28 dovute a piogge di più
giorni e in 4 delle 13 dovute a temporali di poche ore. A Senigallia, il 15
settembre 2022, il modello dà 0,4 m³/s su una cella la cui piena da 2 anni è
33,4 m³/s. Su un torrente la pagina lo scrive: fiducia «scarsa», con il conto
delle alluvioni note.

## Come si installa

Serve solo Docker.

```bash
git clone https://github.com/agent-engineering-studio/glofas-ewds
cd glofas-ewds
docker compose up
```

La pagina è su <http://localhost:3008>, con sei luoghi di esempio. Per il tuo:

```bash
docker compose run --rm cli init --place "Nome del Comune,longitudine,latitudine"
```

Il comando scarica una volta le soglie ufficiali (circa 520 MB), trova la cella
del fiume e scarica cinque anni di storia e la previsione. Poi nel file `.env`:

```bash
GLOFAS_EWDS_PLACE=nome-del-comune
```

Per tenere i dati aggiornati, una volta al giorno:

```bash
docker compose run --rm update
```

## Che cosa resta a chi pubblica

- **L'HTTPS e il proxy** davanti alla pagina: vedi `SECURITY.md`.
- **L'aggiornamento quotidiano**: se non gira, la pagina lo dice («i dati hanno
  N giorni»), ma resta vecchia.
- **La fonte dei dati.** Senza account la pagina legge Open-Meteo, un servizio
  terzo che distribuisce gli stessi numeri di GloFAS 4 con la sua licenza
  (CC BY 4.0, uso non commerciale, 10.000 chiamate al giorno). Per un sito
  istituzionale conviene la fonte ufficiale, l'Early Warning Data Store di
  Copernicus: account gratuito, `--source ewds`.
- **La citazione.** Chi pubblica dati derivati da GloFAS deve scrivere
  «Contiene informazioni modificate del Copernicus Emergency Management
  Service [anno]».

## Dati personali e intelligenza artificiale

La pagina non raccoglie dati personali, non ha login e non usa cookie. Non
chiama nessun modello di intelligenza artificiale. La libreria offre a chi
costruisce un assistente i fatti (`Facts`), con le regole per citarli
(`ANSWER_RULES`), solo con numeri calcolati dai dati, e un controllo (`check_text`) che rifiuta un testo con numeri che nei dati non ci
sono.

## Catalogo del riuso

Il file `publiccode.yml` descrive il software per il catalogo di Developers
Italia. Licenza Apache-2.0.
