"""Reading the incident reports published on the LFB website."""

from datetime import date

from lfb_warehouse import reports

PAGE = """
<div class="article-card bg-grey">
  <div class="article-card__content">
    <h2 class="article-card__title"><a href="https://www.london-fire.gov.uk/incidents/2026/december/basement-shop-fire-maida-vale/">Basement shop fire - Maida Vale</a></h2>
    <p class="article-card__desc">Six fire engines and around 40 firefighters were called to a basement shop fire on Shirland Road in Maida Vale.</p>
    <div class="article-card__details">
      <div class="article-card__published"><span class="article-card__date">21/12/2026</span> <span class="article-card__time">9:17 PM</span></div>
      <div class="article-card__loc">Westminster</div>
      <div class="article-card__type">House or flat fire</div>
    </div>
  </div>
</div>
<div class="article-card">
  <div class="article-card__content">
    <h2 class="article-card__title"><a href="https://www.london-fire.gov.uk/incidents/2026/december/flat-fire/">Flat fire - Barbican</a></h2>
    <p class="article-card__desc">Around 70 firefighters tackled a fire.</p>
    <div class="article-card__details">
      <span class="article-card__date">Yesterday</span> <span class="article-card__time">12:05 AM</span>
      <div class="article-card__loc">The City of London</div>
      <div class="article-card__type">House or flat fire</div>
    </div>
  </div>
</div>
"""

CODES = {"Westminster": "E09000033", "City of London": "E09000001"}


def test_parse_page():
    rows = reports.parse_page(PAGE, CODES)
    assert len(rows) == 2
    first, second = rows
    assert first["published_date"] == "2026-12-21"
    assert first["published_time"] == "21:17"
    assert first["borough_code"] == "E09000033"
    assert first["fire_engines"] == 6
    assert first["firefighters"] == 40
    assert second["borough"] == "City of London"
    assert second["borough_code"] == "E09000001"
    assert second["fire_engines"] is None
    assert second["firefighters"] == 70
    assert second["published_time"] == "00:05"


def test_relative_dates():
    today = date(2026, 12, 24)
    assert reports.parse_date("Today", today) == "2026-12-24"
    assert reports.parse_date("Yesterday", today) == "2026-12-23"
    assert reports.parse_date("03/01/2021", today) == "2021-01-03"


def test_number_words():
    assert reports.count_in(reports.ENGINES_RE, "Fifteen fire engines and 100 firefighters") == 15
    assert reports.count_in(reports.ENGINES_RE, "A fire engine and six firefighters") is None
    assert reports.count_in(reports.FIREFIGHTERS_RE, "Twenty-five firefighters") == 25
    assert reports.count_in(reports.ENGINES_RE, "One fire engine was called") == 1
