# Volve Field Analytics

A production analytics dashboard for Volve, an oil field in the Norwegian North Sea that produced from 2008 to 2016. Equinor, its operator, released the field's data in 2018. The dashboard covers the field's production, water injection and pressure over its whole life, for the field and for each of its seven wells, and it marks the places where the data can't be trusted.

**[Open the dashboard](https://volve-oilfield-analysis-ksa.streamlit.app)**. If the app has been idle, it asks to be woken up first.

![The Field Overview page: headline figures for August 2016 and the field's production since 2008](docs/images/field-overview.png)

## What the dashboard shows

**Field Overview.** Oil, water and gas rates; voidage replacement; water cut and gas-oil ratio; oil gained per unit of water injected; and each producer's oil rate against its cumulative oil. The headline figures describe the last complete month in the selected date range.

**Well Diagnostics.** Each well on its own: production with its events marked, water cut and gas-oil ratio, water cut against cumulative oil, and downhole pressure. The producers side by side, with uptime measured over each well's own life. And the reservoir pressure record, built from the readings taken while a well was shut in for a whole day.

Every chart says what it plots, and the main charts say what they show.

![F-12's downhole pressure: flowing and shut-in readings until the gauge failed on 12 October 2010](docs/images/f12-downhole-pressure.png)

## What the data shows

- **Shut-in pressure rose, then held.** F-14's shut-in pressure rose from 256–271 bar in 2008 and 2009 to 291–303 bar from August 2010 onwards, consistent with injection holding the pressure up around the well.
- **Whether injection replaced what was produced depends on a number the file doesn't hold.** Over the field's life, 30.3 million Sm³ of water was injected against 25.4 million Sm³ of oil and water produced: a voidage replacement ratio of 1.20 in surface volumes. In reservoir volumes it falls below 1 if the oil formation volume factor is above 1.496.
- **For much of the field's life, the wells report one gas-oil ratio.** On 15 June 2015, five wells with water cuts from 7% to 94% reported gas-oil ratios within 0.01% of each other. That points to gas being booked to each well by one field-wide ratio, so a single well's ratio in those periods says nothing about the well.
- **Oil rate fell as water cut rose.** The main producers' monthly rate tracks their oil fraction, with a correlation of 0.99 for F-12 from January 2009 to November 2014 and 0.95 for F-14 over its life.
- **Some of the data can't be trusted.** F-12's downhole gauge failed on 12 October 2010 and gave no reading after that. F-12 also reported 8,020 Sm³ of water on each of 24 and 25 May 2008, against under 30 Sm³ on the three days either side, at an unchanged choke and wellhead pressure: its own instruments rule the volume out. The dashboard shows both, with a note.

## How it is built

The analysis and the display are kept apart.

- `volve/` is the analysis package. It loads every row of the file, including the days a well was shut in, and classes each well-day by its hours on stream and what flowed, and each gauge-day as live, failed, frozen, dropout, partial outage, commissioning, missing or not fitted. Rates, field and well series, voidage and pressure are all computed from those classes.
- `dashboard/` holds the charts, the colours and all the page text.
- `app.py` is the Streamlit page. It displays what the package returns.
- `tests/` checks the package, the charts and the running app. Every figure quoted on the page has a test, and [`docs/evidence-register.md`](docs/evidence-register.md) lists each sentence with its evidence and its test.

## Run it locally

You need Python 3.12 or later.

```bash
git clone https://github.com/ser-arthur/volve-field-data-analysis.git
cd volve-field-data-analysis
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

To run the tests and the lint checks:

```bash
pip install -r requirements-dev.txt
pytest
ruff check . && ruff format --check .
```

## Notebook

[`volve-walkthrough.ipynb`](volve-walkthrough.ipynb) works through the data with the same package: the day and gauge classes, production and voidage, the shut-in pressure record, the shared gas-oil ratio, oil rate against water cut, and the readings that can't be trusted. It is saved with its outputs, so it reads on GitHub without being run. To run it:

```bash
pip install -r requirements-notebook.txt
jupyter lab volve-walkthrough.ipynb
```

Its charts are drawn as images by Kaleido, which uses Chrome. If Kaleido can't find Chrome, `plotly_get_chrome` installs a copy for it.

## Data

The data is the production data file from [Equinor's Volve data release](https://www.equinor.com/energy/volve-data-sharing). `oilwell_production_data.xlsx` is a prepared copy of that file: it adds gas-oil and water-oil ratio columns to the daily sheet, and a sheet for each well. The dashboard reads the daily sheet and computes its own ratios from the volumes; the tests check the daily volumes against the monthly sheet.

The data is licensed by Equinor under the [Equinor Open Data Licence](https://www.equinor.com/content/dam/statoil/documents/what-we-do/Equinor-HRS-Terms-and-conditions-for-licence-to-data-Volve.pdf), which is based on CC BY 4.0. It requires credit to Equinor and the Volve licence partners and a link to its terms, and it doesn't allow the data to be sold.

## Licence

The code is licensed under the [Apache License 2.0](LICENSE). The data file stays under the Equinor Open Data Licence, and the fonts in `static/fonts` under the SIL Open Font License, with their texts in `static/fonts/licenses`. See [NOTICE](NOTICE).
