# Costellazioni mnemoniche

Rete interattiva degli artefatti mnemonici del Fondo Young (Biblioteca dell’Università degli Studi della Repubblica di San Marino) e di casi esterni, letti secondo il framework di Brigi e Dall’Osso.

Il sito è una sola pagina, `index.html`. I dati arrivano da una tabella Airtable: una GitHub Action li legge ogni notte, li salva in `data.json` e `data.js` e pubblica il sito su GitHub Pages. Il token di Airtable resta nei segreti del repository e non compare mai nel sito.

## Cosa c’è nel repository

| File | A cosa serve |
|---|---|
| `index.html` | La pagina del sito |
| `data.js`, `data.json` | I dati degli oggetti, scritti dall’automazione (non modificarli a mano: vengono sovrascritti) |
| `img/` | Le immagini degli oggetti (`ID_1.jpg`, `ID_2.jpg`…) e in `img/thumb/` le miniature dei pallini |
| `scripts/airtable_to_json.py` | Il programma che legge Airtable e scrive i dati |
| `.github/workflows/aggiorna-dati.yml` | L’automazione che lo esegue e pubblica il sito |

## Configurazione (una volta sola)

1. **Token Airtable.** Su airtable.com/create/tokens crea un token con il permesso `data.records:read`, con accesso solo alla base di Costellazioni mnemoniche. Copialo.
2. **Segreto su GitHub.** Nel repository: Settings → Secrets and variables → Actions → scheda *Secrets* → New repository secret. Nome `AIRTABLE_TOKEN`, valore il token.
3. **Variabili su GitHub.** Nella stessa pagina, scheda *Variables* → New repository variable:
   - `AIRTABLE_BASE_ID`: la parte dell’indirizzo della base che comincia con `app` (es. `appAbC123…`);
   - `AIRTABLE_TABLE`: la parte che comincia con `tbl`, oppure il nome della tabella;
   - `AIRTABLE_VIEW` (facoltativa): il nome di una vista, se vuoi pubblicare solo alcuni record.
4. **GitHub Pages.** Settings → Pages → Build and deployment → Source: **GitHub Actions**.
5. **Primo aggiornamento.** Actions → *Aggiorna i dati da Airtable* → Run workflow. Dopo un paio di minuti il sito è online all’indirizzo indicato in Settings → Pages.

## Lavorare sui dati

Si lavora solo su Airtable. Il sito si aggiorna da solo ogni notte; per vederlo subito, Actions → *Aggiorna i dati da Airtable* → Run workflow.

I nomi delle colonne devono restare quelli della tabella importata: `ID`, `Origine`, `Tipologia`, `Nome`, `Name (EN)`, `Categoria`, `Category (EN)`… fino a `Riferimento 1`/`Link 1`, `File immagini`, `Crediti immagine`. Si possono aggiungere colonne: quelle che il programma non conosce vengono ignorate.

- **Nuovo oggetto:** una riga nuova con un `ID` che non esiste ancora (`YF41`, `EX25`…). Gli ID non si cambiano dopo la pubblicazione.
- **Assi del framework:** valori separati da virgola, scritti esattamente come nella legenda (es. `Ordine, Associazione`). Vanno bene anche campi a scelta multipla di Airtable.
- **Tipologia:** `Artefatto`, `Pratica` o `Sistema di conoscenza`.
- **Origine:** `Fondo Young` oppure `Esterno`.
- **Epoca:** anni in `Epoca inizio` ed `Epoca fine` (negativi per gli anni avanti Cristo); vuoti se senza datazione.
- **Riferimenti:** titolo in `Riferimento N`, indirizzo completo in `Link N` (fino a 12).

## Immagini

Due modi, a scelta:

- **Nel repository:** carica il file in `img/` con il nome `ID_1.jpg` (poi `ID_2.jpg`…) e scrivi quei nomi, separati da virgola, nella colonna `File immagini`. La miniatura del pallino viene creata da sola.
- **In Airtable:** aggiungi alla tabella un campo di tipo *Allegato* chiamato `Immagini`. L’automazione scarica i file nel repository: in Airtable i link agli allegati scadono dopo poche ore, quindi il sito non li usa direttamente.

Per le immagini che non sono vostre, indica la fonte nella colonna `Crediti immagine`, con l’indirizzo in fondo (es. `Immagine: … Restauro di Adam Cuerden. https://…`).

## Provare in locale

```
python3 scripts/airtable_to_json.py --from-json righe.json
```

dove `righe.json` è un elenco di record con gli stessi nomi di colonna. Poi apri `index.html` nel browser.
