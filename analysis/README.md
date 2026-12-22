# Analyses on the warehouse

These notebooks answer the project's questions using the tables built by the [data warehouse](../README.md#the-data-warehouse). Each one is a list of questions with room for the code and the conclusions.

| Notebook | Question | Status |
| --- | --- | --- |
| [02 · Response times since 2009](02_response_times_over_time.ipynb) | How have activity and response times changed over 17 years, by season, year and hour? | to do |
| [03 · The 2014 station closures](03_2014_station_closures.ipynb) | Did closing 10 stations slow the fire brigade down? | to do |
| [04 · Weather and traffic](04_weather_and_traffic.ipynb) | Do heat, rain, snow and traffic change the number of calls and the response times? | to do |

**Run them**

- On your computer: `pip install -r requirements.txt matplotlib jupyter`, then `jupyter notebook` from this folder.
- In Google Colab: *File → Open notebook → GitHub*, paste the repository address. The data is read directly from GitHub.

The tables in [`data/gold/`](../data/gold) are refreshed every month, so the notebooks can be re-run as new data comes in.
