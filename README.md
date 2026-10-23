# AerisAI: Hyperlocal PM2.5 Forecasting for Noida, Ghaziabad and East Delhi

AerisAI forecasts PM2.5 (fine particulate matter) **6, 12 and 24 hours ahead** at 12 government monitoring stations in the Delhi-NCR region. An interactive map shows each station's forecast next to what actually happened.

> College data science project. Author: [your name], [course], [university].

## What it does

- Collects hourly pollution data (OpenAQ) and weather data (Open-Meteo) for 12 stations.
- Cleans the data and builds time, lag, wind and neighbouring-station features.
- Trains LightGBM models and evaluates them honestly on a held-out period, against simple baselines.
- Shows a backtest map (Streamlit + Folium): pick a date, hour and horizon, and compare forecast vs reality.

## Data

| Source | What | Notes |
|---|---|---|
| OpenAQ API v3 | Hourly PM2.5 and PM10 from CPCB, UPPCB, IMD and DPCC stations | Free API key required |
| Open-Meteo archive API | Temperature, humidity, wind speed and direction at each station's coordinates | Reanalysis (model-based), not station measurements |

- Period: 1 Mar 2025 to 6 Oct 2026. 12 stations x 14,040 hours = 168,480 station-hours.
- Stations: Anand Vihar and IHBAS Dilshad Garden (Delhi); Indirapuram, Vasundhara, Sanjay Nagar and Loni (Ghaziabad); Sector 1, Sector 62, Sector 116 and Sector 125 (Noida); Knowledge Park III and V (Greater Noida).
- Traffic data was not used (no free source). Hour of day and a rush-hour flag act as a proxy.

## Method

1. **Cleaning.** Built a complete hourly grid per station. Impossible values were set to missing (164 PM2.5 values <= 0, 5 above 1,000 ug/m3, 1 PM10 value above 2,000). Gaps of 3 hours or less were interpolated (3,856 PM2.5 hours); longer gaps were left missing (10.3% of PM2.5 remains missing).
2. **Features.** Current PM2.5 and PM10, weather, wind as east/north vector components, hour/day/month as sine-cosine pairs, weekend and rush-hour flags, PM2.5 lags (1, 2, 3, 6, 12, 24, 48 h) and 6 h / 24 h rolling means.
3. **Targets.** PM2.5 6, 12 and 24 hours in the future.
4. **Time-based split** with a 24 h purge so no target reaches into the next period:
   - Train: 1 Mar 2025 to 31 May 2026
   - Validation: 1 Jun to 31 Jul 2026
   - Test: 1 Aug to 5 Oct 2026 (used once, after all decisions were made)
5. **Models.** Baselines: persistence ("nothing changes"), same hour yesterday, linear regression. Main model: LightGBM, one model per horizon pooled over all stations, 3 random seeds averaged. Early stopping on validation, then refit on all data before the test period.
6. **Evaluation.** MAE and RMSE, plus a skill score (percentage improvement over the best simple baseline) with a 95% interval from resampling whole days.

## Results (test period, 1 Aug to 5 Oct 2026)

| Method | MAE 6h | MAE 12h | MAE 24h |
|---|---|---|---|
| Persistence | 18.97 | 21.24 | 20.02 |
| Same hour yesterday | 19.78 | 19.98 | 20.02 |
| Linear regression | 18.79 | 20.45 | 18.14 |
| **LightGBM (chosen)** | **15.08** | **16.60** | 18.32 |

Skill versus the best simple baseline: **20.5%** at 6 h (95% interval 16.5 to 24.0), **16.9%** at 12 h (12.5 to 20.7), **8.5%** at 24 h (1.4 to 13.9).

High-pollution hours (PM2.5 above 90 ug/m3, "Poor" or worse):

| Horizon | Real events caught (model / baseline) | Alerts that were real (model / baseline) |
|---|---|---|
| 6 h | 36.5% / 33.4% | 56.7% / 32.7% |
| 12 h | 25.0% / 32.2% | 56.6% / 37.3% |
| 24 h | 18.8% / 33.7% | 54.7% / 37.6% |

## Findings

- LightGBM beats all baselines at 6 and 12 hours. At 24 hours it ties linear regression (18.32 vs 18.14, within seed noise).
- **Neighbouring-station and upwind-wind features did not give a reliable improvement.** This was checked on validation, on four rolling-origin folds (including Jan to Mar 2026) and on the test set. Forecast accuracy therefore does not demonstrate pollution transport between stations in this dataset.
- Month-of-year features helped slightly in some folds but hurt badly in the Oct to Dec 2025 fold, so they were left out of the final model.
- The model's forecasts are smoother than reality and miss most sharp spikes. Its alerts are more reliable than the baseline's, but it catches fewer events at 12 and 24 hours.
- Skill differs by station: at 24 h it ranges from 2.2% to 18.3%. IHBAS Dilshad Garden is worse than the baseline at 6 h (-5.7%); the cause was not investigated.

## Limitations

- Test period is monsoon and early post-monsoon (mean PM2.5 43.7 vs 89.3 in training). Winter performance was only checked in one cross-validation fold.
- Only one winter exists in the data, and a shared data outage (about 10 days in January 2026) appears at all stations.
- Weather comes from a reanalysis grid, not from station sensors. Traffic is not modelled.
- 870 hourly rows have PM2.5 above PM10 (sensor noise); they were kept.
- Categories apply CPCB-style PM2.5 bands to hourly values; the official AQI uses 24-hour averages.
- The map is a backtest on stored predictions, not a live service.

## Future work

Models aimed at high-pollution events (quantile regression or a classifier), more years of data, graph neural networks, live data feeds, traffic data.

## Run it

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app/app.py
```

To rebuild the data you need a free OpenAQ API key in a `.env` file:

```
OPENAQ_API_KEY=your_key_here
```

## Repository layout

```
app/app.py                 Streamlit map app
app/data/backtest.csv      Stored test-period forecasts used by the app
notebooks/01_pollution_discovery.ipynb   Station discovery and OpenAQ download
notebooks/02_clean_merge.ipynb           Cleaning, features, models, evaluation
models/                    Saved LightGBM models
reports/                   Figures
data/raw, data/processed   Not committed (re-create with the notebooks)
```
