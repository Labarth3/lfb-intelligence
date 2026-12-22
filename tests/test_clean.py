"""Cleaning must give the same result whatever the format of the LFB file."""

import pandas as pd

from lfb_warehouse import clean

MOB_HEADER = ("IncidentNumber,CalYear,BoroughName,WardName,HourOfCall,ResourceMobilisationId,"
              "Resource_Code,PerformanceReporting,DateAndTimeMobilised,DateAndTimeMobile,"
              "DateAndTimeArrived,TurnoutTimeSeconds,TravelTimeSeconds,AttendanceTimeSeconds,"
              "DateAndTimeLeft,DateAndTimeReturned,DeployedFromStation_Code,"
              "DeployedFromStation_Name,DeployedFromLocation,PumpOrder,PlusCode_Code,"
              "PlusCode_Description,DelayCodeId,DelayCode_Description")


def test_mobilisations_day_first_csv(tmp_path):
    path = tmp_path / "mob.csv"
    path.write_text(MOB_HEADER + "\n"
                    "000004-01012021,2021,HARINGEY,Muswell Hill,0,5769249,A321,1,"
                    "01/01/2021 00:06:47,01/01/2021 00:07:35,01/01/2021 00:09:48,48,133,181,"
                    "01/01/2021 00:57:30,NULL,A32,Hornsey,Home Station,1,Initial,Initial,NULL,NULL\n"
                    "000005-25012021,2021,REDBRIDGE,MONKHAMS,13,5769250,F351,1,"
                    "25/01/2021 13:07:47,25/01/2021 13:09:41,25/01/2021 13:11:57,114,136,250,"
                    "NULL,NULL,F35,Woodford,Home Station,2,Initial,Initial,12,Not held up\n")
    df = clean.clean_file(path, "mobilisations")
    assert len(df) == 2
    assert df.loc[1, "mobilised_at"] == pd.Timestamp("2021-01-25 13:07:47")
    assert df.loc[0, "attendance_s"] == 181
    assert pd.isna(df.loc[0, "delay_code_id"])
    assert df.loc[1, "delay_code_id"] == 12
    assert df.loc[0, "station_name"] == "Hornsey"


def test_old_incident_csv_with_short_dates(tmp_path):
    path = tmp_path / "inc.csv"
    path.write_text(
        "IncidentNumber,DateOfCall,CalYear,TimeOfCall,HourOfCall,IncidentGroup,"
        "StopCodeDescription,SpecialServiceType,IncGeo_BoroughCode,IncGeo_BoroughName,"
        "Easting_rounded,Northing_rounded,Latitude,Longitude,"
        "FirstPumpArriving_AttendanceTime,Notional Cost (£)\n"
        "235138081.00,01-Jan-09,2009,00:00:37,0,Special Service,Special Service,RTC,"
        "E09000032,WANDSWORTH,528650,176850,51.47581173,-0.148894436,319,255\n"
        "1091.00,15-Feb-09,2009,21:10:46,21,Fire,Primary Fire,NULL,"
        "E09000022,LAMBETH,530450,179050,NULL,NULL,NULL,255\n",
        encoding="utf-8")
    df = clean.clean_file(path, "incidents")
    assert df["incident_number"].tolist() == ["235138081", "1091"]
    assert df.loc[1, "call_at"] == pd.Timestamp("2009-02-15 21:10:46")
    assert pd.isna(df.loc[1, "first_pump_s"])
    # Missing GPS position rebuilt from the British National Grid one.
    assert abs(df.loc[1, "latitude"] - 51.4949) < 0.01
    assert abs(df.loc[1, "longitude"] + 0.1222) < 0.01


def test_month_first_dates_and_12_hour_clock():
    dates = pd.Series(["11/14/2025", "01/02/2025", "12/31/2025"])
    assert clean.parse_datetime(dates).tolist() == [
        pd.Timestamp("2025-11-14"), pd.Timestamp("2025-01-02"), pd.Timestamp("2025-12-31")]
    times = clean._time_of_day(pd.Series(["04:45:57 PM", "12:05:00 AM", "12:30:00 PM", "7:05"]))
    assert [t.total_seconds() for t in times] == [60357, 300, 45000, 25500]


def test_excel_split_over_several_sheets(tmp_path):
    path = tmp_path / "inc.xlsx"
    columns = ["IncidentNumber", "DateOfCall", "TimeOfCall", "IncidentGroup", "IncGeo_BoroughCode"]
    with pd.ExcelWriter(path) as xl:
        pd.DataFrame([["A1", "2018-03-01", "10:00:00", "Fire", "E09000001"]],
                     columns=columns).to_excel(xl, sheet_name="2018", index=False)
        pd.DataFrame([["A2", "2019-03-01", "11:00:00", "False Alarm", "E09000002"]],
                     columns=columns).to_excel(xl, sheet_name="2019", index=False)
        pd.DataFrame({"Notes": ["documentation sheet"]}).to_excel(xl, sheet_name="Notes",
                                                                 index=False)
    df = clean.clean_file(path, "incidents")
    assert df["incident_number"].tolist() == ["A1", "A2"]
    assert df["call_at"].tolist() == [pd.Timestamp("2018-03-01 10:00"),
                                      pd.Timestamp("2019-03-01 11:00")]
    # Columns absent from the file still exist (empty), so all files line up.
    assert "num_calls" in df.columns and df["num_calls"].isna().all()
