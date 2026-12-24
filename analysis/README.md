# Analyses on the warehouse

These notebooks answer the project's questions using the tables built by the [data warehouse](../README.md#the-data-warehouse). Each one answers a list of questions with the code, the results and a plain-English conclusion. The same notebooks without the answers, to practise, are in [`exercises/`](exercises/).

| Notebook | Question | Main finding |
| --- | --- | --- |
| [02 · Response times since 2009](02_response_times_over_time.ipynb) | How have activity and response times changed over 17 years, by season, year and hour? | Still within the 6-minute London average, but slower every year since 2020 (5 min 01 s → 5 min 29 s in 2025), and the extra time is spent on the road. |
| [03 · The 2014 station closures](03_2014_station_closures.ipynb) | Did closing 10 stations slow the fire brigade down? | Within 1 km of a closed station, the first engine took 95 s longer afterwards, against 8 s around the stations that stayed open. |
| [04 · Weather and traffic](04_weather_and_traffic.ipynb) | Do heat, rain, snow and traffic change the number of calls and the response times? | Heat doubles the number of fires; heavy rain doubles flooding calls; response times barely move except on the snowiest days. |

**Run them**

- On your computer: `pip install -r requirements.txt matplotlib jupyter`, then `jupyter notebook` from this folder.
- In Google Colab: *File → Open notebook → GitHub*, paste the repository address. The data is read directly from GitHub.

The tables in [`data/gold/`](../data/gold) are refreshed every month, so the notebooks can be re-run as new data comes in.
