# VOD Studio – Streaming Business Simulator

Simulatore economico interattivo per una piattaforma VOD, realizzato in Python con Streamlit, Pandas e Plotly.
Mostra come la **coerenza tra preferenze del pubblico e investimenti produttivi** influenzi acquisizione,
churn, ricavi ed EBITDA su un orizzonte di 36 mesi.

> Simulatore di scenario a scopo dimostrativo e didattico. Non è una previsione dell'andamento reale
> di Netflix, Disney+ o altre piattaforme.

## Installazione su Windows

1. Installa **Python 3.10 o superiore** da <https://www.python.org/downloads/>
   (nel programma di installazione spunta **"Add Python to PATH"**).
2. Estrai la cartella del progetto, ad esempio in `C:\vod_studio`.
3. Apri il **Prompt dei comandi** (o PowerShell) nella cartella del progetto ed esegui:

```
py -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

## Avvio

```
streamlit run app.py
```

Il browser si apre automaticamente su <http://localhost:8501>.

**Scorciatoia:** facendo doppio clic su `run.bat` l'ambiente viene creato (solo la prima volta) e l'app parte.

## Come si usa

| Sezione | Cosa fai |
|---|---|
| **01 · Define your audience** | Scegli i generi apprezzati dal pubblico e dai un peso a ciascuno. I pesi sono normalizzati al 100%. |
| **02 · Choose your productions** | Distribuisci il budget delle produzioni originali tra i generi (Strategia A ed eventualmente B). Vedi subito l'indice di coerenza e il confronto domanda/catalogo. |
| **03 · Financial analysis** | Modifica i parametri economici e i coefficienti comportamentali; leggi KPI, grafici e confronto A/B su 36 mesi. |

Il pulsante **Ripristina valori iniziali** nella sidebar riporta tutto ai valori di partenza.
I dati mensili possono essere scaricati in CSV dalla sezione 03.

## Test

```
pytest
```

I test (in `tests/test_model.py`) verificano normalizzazione, indice di coerenza, ricorsione degli utenti,
assenza di doppi conteggi dei costi, effetti graduali, CLV, break-even e validazione dei parametri.

## Struttura

```
app.py                  interfaccia Streamlit (3 sezioni, KPI cards, grafici)
model.py                motore economico (nessuna dipendenza da Streamlit)
charts.py               grafici Plotly
tests/test_model.py     test automatici
requirements.txt        dipendenze
run.bat                 avvio rapido su Windows
.streamlit/config.toml  tema grafico
```
