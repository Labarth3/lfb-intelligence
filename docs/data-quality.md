# Data quality report

_Generated automatically on 2026-12-22 13:31 UTC by the warehouse job._

**Status: ✅ all checks passed** · data from 01 January 2009 to 30 October 2026

| Check | Level | Value | Expected | Result |
|---|---|---:|---|---|
| Incidents loaded | error | 2,056,817 | >= 100,000 | ✅ |
| Mobilisations loaded | error | 2,902,917 | >= 100,000 | ✅ |
| Mobilisations linked to an incident (%) | error | 99.66 | >= 90% | ✅ |
| Incidents with a known borough (%) | error | 100 | >= 99% | ✅ |
| Months missing since 2009 | error | 0 | 0 | ✅ |
| Call times that disagree with HourOfCall (%) | error | 0 | <= 1% | ✅ |
| Incidents dated in the future | error | 0 | 0 | ✅ |
| Mobilisations without a station | warning | 0 | <= 1% | ✅ |
| Stations not in the reference list | warning | 18 | <= 30 | ✅ |
| Negative or zero attendance times | warning | 8 | <= 1,000 | ✅ |
| Attendance times over 2 hours | warning | 0 | <= 1,000 | ✅ |
| Incidents without first pump time (%) | warning | 7.34 | <= 10% | ✅ |
| Hours of weather missing (%) | warning | 0 | <= 1% | ✅ |

**What each check means**

- **Incidents loaded**: The incident table must not be (almost) empty.
- **Mobilisations loaded**: The mobilisation table must not be (almost) empty.
- **Mobilisations linked to an incident (%)**: Each fire engine sent should match an incident. A drop means the incident numbers are written differently in a new file.
- **Incidents with a known borough (%)**: Borough codes must match the 33 London boroughs.
- **Months missing since 2009**: Every month between January 2009 and the latest data must have incidents.
- **Call times that disagree with HourOfCall (%)**: The time of call is rebuilt from two columns; it must match the hour the LFB gives.
- **Incidents dated in the future**: A date after today means a date format was misread.
- **Mobilisations without a station**: Fire engines whose home station is unknown.
- **Stations not in the reference list**: Engines lent by neighbouring fire services (Surrey, Kent, Essex, Hertfordshire...). A sudden jump would mean station names were spelled differently in a new file.
- **Negative or zero attendance times**: Clock errors in the raw data; excluded from averages by analysts.
- **Attendance times over 2 hours**: Probably engines that were reassigned while travelling.
- **Incidents without first pump time (%)**: Incidents where no engine arrived (cancelled on the way, or handled by phone).
- **Hours of weather missing (%)**: Incidents that could not be matched to the weather of that hour.

## Source files

| File published by the LFB | Covers | Clean rows |
|---|---|---:|
| LFB Incident Data from 2009 to 2017 | 2009-01 → 2017-12 | 988,279 |
| LFB Incident Data from 2018 - 2023 | 2018-01 → 2023-12 | 670,635 |
| LFB Incident data from 2024 onwards.xlsx | 2024-01 → 2026-10 | 397,903 |
| LFB Mobilisation data from January 2009 - 2014 | 2009-01 → 2014-12 | 901,788 |
| LFB Mobilisation data from 2015 - 2020. | 2015-01 → 2020-12 | 883,641 |
| LFB Mobilisation data from 2021 - 2024 | 2021-01 → 2024-12 | 727,857 |
| LFB Mobilisation data 2025 onwards | 2025-01 → 2026-10 | 395,972 |
