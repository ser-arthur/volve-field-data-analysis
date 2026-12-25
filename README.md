# Volve Field Analytics

Volve is an oil field in the Norwegian North Sea. It produced from 2008 to 2016, and in 2018 its operator, Equinor, released the field's data to the public. This project takes the daily production file from that release, works out which of its readings can be trusted, and uses them to follow the field over its whole life: how much it produced, when water reached the wells, how each well declined, and whether injecting water held up the pressure underground.

- **[Dashboard](https://ser-arthur.github.io/volve-field-data-analysis/)**: every chart, for any well and any dates, on a computer or a phone.
- **[Notebook](volve-walkthrough.ipynb)**: the full analysis in order, from the source file to the results, with the purpose of each chart.

[![The dashboard's page for one well, F-12, with its oil and water production from 2008 to 2016](docs/images/dashboard.png)](https://ser-arthur.github.io/volve-field-data-analysis/#wells?well=F-12)

## The wells

The reservoir is the layer of rock, deep underground, that holds the oil. Producers are wells that bring oil, gas and water up from it. Injectors pump water down into it to keep its pressure up. At Volve, F-4 and F-5 were the injectors, and F-5 was switched to producing in April 2016.

| Well | Active | Volume (million Sm³) |
|---|---|---|
| F-12 | Feb 2008 to Aug 2016 | 4.58 oil |
| F-14 | Jul 2008 to Jul 2016 | 3.94 oil |
| F-11 | Jul 2013 to Sep 2016 | 1.15 oil |
| F-15 D | Jan 2014 to Jul 2016 | 0.15 oil |
| F-1 C | Apr 2014 to Apr 2016 | 0.18 oil |
| F-4 | Apr 2008 to Sep 2016 | 16.24 water |
| F-5 | Aug 2008 to Apr 2016 | 14.09 water |
| F-5 | Apr 2016 to Aug 2016 | 0.04 oil |

Sm³ is a standard cubic metre, a volume measured at surface conditions. One Sm³ of oil is about 6.3 barrels.

## Preparing the data

The file has 15,634 daily rows, one per well per day. Each gives the oil, gas and water produced, the water injected and the hours the well was open. For most of the producers it also gives pressures and temperatures from gauges at the top and bottom of the well.

### Checking the totals

Added up by well and month, the daily rows match the operator's own monthly totals in every case. The field's oil comes to 10.04 million Sm³, or 63 million barrels, and the best month averaged 8,924 Sm³ a day, or 56,000 barrels. Both agree with the figures [Equinor published](https://www.equinor.com/news/archive/14jun2018-disclosing-volve-data).

### Labelling each day and each reading

A zero in this file can mean that a well was closed or that a gauge had failed. A pressure that repeats for days can come from a gauge that has stopped updating. Fixed rules therefore label every day by the hours the well was open and whether it was producing or injecting, and label every reading from the pressure gauges at the bottom of the wells as live or as one of several faults. The pressure charts use only the live readings.

![Labels for the five downhole gauges from 2008 to 2016. F-12's is marked failed from October 2010 to the end](docs/images/gauge-labels.png)

Each bar is one well's gauge, coloured by the label of each day's reading:

- **Live:** a working reading.
- **Commissioning:** taken before the well first produced.
- **Partial outage:** the gauge worked for only part of the day.
- **Dropout:** zeros for a short time.
- **Frozen:** the same value for three days or more.
- **Failed:** zeros to the end of the record.

The checks found three problems that would mislead anyone using the file as it is:

- **F-12's pressure gauge failed on 12 October 2010.** The file shows zero in the 2,095 rows that follow. Averaging every number gives F-12 a pressure of 81 bar, while its live readings average 258. Across all five gauges, 72% of the readings are live.
- **F-12's water on 24 and 25 May 2008 can't be right.** The file gives 8,020 Sm³ for each day, against under 30 on the three days either side, while the well's valve opening and the pressure at the top of the well barely changed. The dashboard shows the volumes as reported and marks them as suspect.
- **For 63 of the 98 months from July 2008 to August 2016, each well's gas looks calculated.** In those months the wells report the same gas-oil ratio, the volume of gas produced with each unit of oil. On 15 June 2015, for example, five wells agreed to within 0.01%. Wells measured separately wouldn't agree that closely, which points to each well's gas having been worked out from one ratio for the whole field. It can't be used to compare the wells.

## What the data shows

### Production

Oil peaked in December 2008, in the field's first year, from F-12 and F-14 alone. Water reached F-14 in June 2009 and F-12 in October 2009. From June 2010 to the end, the field produced more water than oil. Its water cut, the share of water in the oil and water produced, was 84% by July 2013.

New wells then brought some of the oil back. F-11 started in July 2013, F-15 D and F-1 C followed in 2014, and F-12 recovered in 2015. The field's oil rose from 558 thousand Sm³ in 2013 to 862 thousand in 2015, then declined until production ended in September 2016.

![The field's oil, water and gas rates by month, 2008 to 2016](docs/images/production.png)

*Monthly average rates, with oil and water stacked. Each triangle marks the month a well's water cut reached 5% and stayed there for three months.*

### How the wells declined

F-12 and F-14 produced 85% of the field's oil. F-11 started five years later and flowed faster than any other well in every year from then on. The chart below sets each well's oil rate while it was flowing against its cumulative oil, the total it had produced by then. This puts wells that started years apart on the same footing, and leaves out the time they were closed.

![Each producer's monthly oil rate while flowing against its cumulative oil](docs/images/oil-rate-by-cumulative-oil.png)

*Each point is one month. The rate is on a log scale, so equal steps down are equal percentage falls.*

In the two largest wells, the oil rate fell as the water cut rose. F-12's monthly rate follows the share of oil in its liquid with a correlation of 0.99 from January 2009 to November 2014, and F-14's with 0.95 over its whole life. Between 2009 and 2014, F-12's oil fell from 4,582 to 202 Sm³ per day of flow, while its oil and water together stayed near 5,000. A forecast of its oil depends mainly on a forecast of its water cut.

F-12 recovered after it was closed for December 2014. Its water cut was 96% before and 31% after, and it flowed less than a third of the liquid it had before. The file records no work on the well, but the two changes together suggest that a section letting in most of the water had been sealed off. F-12 then produced another 0.25 million Sm³ of oil before it stopped in August 2016, by which time its water cut was back up to 88%.

### Injection and reservoir pressure

Over the field's life, 30.3 million Sm³ of water was injected and 25.4 million Sm³ of oil and water was produced, a voidage replacement ratio of 1.20. Above 1, more goes into the reservoir than comes out, measured at the surface. As the water cut rose, each Sm³ injected came with less oil: 0.73 Sm³ in 2008, and between 0.15 and 0.27 from 2012 onwards.

While a well flows, the pressure at its gauge is below the pressure in the reservoir around it. When the well is closed, or shut in, the reading climbs back. Readings from days when a well was closed all day are therefore the closest the file comes to measuring the reservoir, and the analysis follows them over time.

![Pressure in F-12 and F-14 on days they were closed all day, 2008 to 2016](docs/images/shut-in-pressure.png)

*Each point is one closed day. Filled points had settled to within 1 bar of the day before, and open points were still changing.*

F-14's readings rose from 256–271 bar in 2008 and 2009 to 291–303 bar from August 2010, and stayed there until it stopped producing in 2016. F-12's rose with them until its gauge failed. Both are consistent with injection holding up the pressure around the wells.

The speed of the climb gives a sense of how easily fluid moves through the rock near a well. F-12 and F-14 level off within about a day. When F-15 D was closed in November 2014, its pressure went from 243 bar on the first full day to 306 on the 36th, and was still rising.

### What the file can't settle

- **Whether injection replaced the full volume taken out.** Oil takes up more space underground than at the surface, by a factor the file doesn't give. The factor runs [from about 1 to nearly 3](https://petrowiki.spe.org/Oil_formation_volume_factor) for different oils. If Volve's was above 1.496, less went in than came out.
- **Whether the pressure ever fell far enough for gas to come out of the oil underground.** The field produced between 137 and 169 Sm³ of gas per Sm³ of oil throughout, which is consistent with the pressure staying high enough. The file doesn't give the pressure at which gas would start to form.

## The dashboard

The dashboard has four pages, each with monthly averages or daily values.

| Page | What it covers |
|---|---|
| Field Overview | Production, voidage replacement, water cut and gas-oil ratio, oil per unit of water injected, and the decline of each producer |
| Well Diagnostics | One well at a time: production with its stops and known events, water cut, and downhole pressure |
| Well Comparison | The producers side by side: oil rate, water cut, total oil, time on stream, and what each well was doing every day |
| Reservoir Pressure | Pressure in closed wells: over time, after each closure, and between wells closed on the same day |

![Three dashboard pages on a phone: field production, one well's water cut, and pressure after closing](docs/images/dashboard-phone.png)

## The repository

| Path | Contents |
|---|---|
| `volve/` | The analysis package: loading, labelling, rates, wells and pressure |
| `dashboard/` | The charts for the notebook, the page text, and the export that feeds the dashboard |
| `site/` | The dashboard, a static site written in TypeScript |
| `volve-walkthrough.ipynb` | The notebook, saved with its charts |
| `tests/` | Tests for the analysis, the charts and the figures quoted in the text |
| `docs/evidence-register.md` | Each statement on the dashboard, with its evidence and its test |
| `app.py` | An earlier version of the dashboard, built with Streamlit |

## Running it locally

You need Python 3.12 or later, and Node.js 22 or later for the dashboard.

```bash
git clone https://github.com/ser-arthur/volve-field-data-analysis.git
cd volve-field-data-analysis
python3 -m venv .venv
source .venv/bin/activate
```

**Dashboard**

```bash
pip install -r requirements.txt
python -m dashboard.export
cd site
npm ci
npm run dev
```

**Notebook**

```bash
pip install -r requirements-notebook.txt
jupyter lab volve-walkthrough.ipynb
```

The notebook's charts are drawn with Kaleido, which needs Chrome. If it can't find Chrome, `plotly_get_chrome` installs a copy.

**Tests**

```bash
pip install -r requirements-dev.txt
pytest
ruff check . && ruff format --check .
```

## Data and licence

The data comes from [Equinor's Volve data release](https://www.equinor.com/energy/volve-data-sharing). `oilwell_production_data.xlsx` is a prepared copy of the production file, with ratio columns added to the daily sheet and a separate sheet for each well. The analysis reads the volumes from the daily sheet and calculates its own ratios.

The data belongs to Equinor and the Volve licence partners, and is used under the [Equinor Open Data Licence](https://www.equinor.com/content/dam/statoil/documents/what-we-do/Equinor-HRS-Terms-and-conditions-for-licence-to-data-Volve.pdf). The licence requires credit and a link to its terms, and doesn't allow the data to be sold.

The code is under the [Apache License 2.0](LICENSE). The fonts in `static/fonts` are under the SIL Open Font License. See [NOTICE](NOTICE).
