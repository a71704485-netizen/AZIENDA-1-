import asyncio
from datetime import date, timedelta

import server
from salary_math import calculate_salary_hours


def test_target_tailors_salary_report_applies_daily_piece_rates(monkeypatch):
    employee = {"id": "employee-ayanda", "name": "Ayanda Tailor"}
    records = {
        "employees": [employee],
        "attendance": [],
        "piece_production": [
            {"employee_id": employee["id"], "date": "2026-10-26", "pieces": 55},
            {"employee_id": employee["id"], "date": "2026-10-27", "pieces": 70},
            {"employee_id": employee["id"], "date": "2026-10-31", "pieces": 40},
        ],
        "salary_advances": [],
        "salary_cuts": [],
    }

    async def fake_listall(collection, *_args, **_kwargs):
        return records.get(collection, [])

    monkeypatch.setattr(server, "listall", fake_listall)

    result = asyncio.run(
        server.salary_report("2026-10-26", "2026-11-01")
    )["employees"][0]

    assert result["total_pieces"] == 165
    assert result["piece_pay"] == 522.5
    assert [day["pay"] for day in result["piece_days"][:2]] == [137.5, 245]
    assert result["piece_days"][5]["pay"] == 140


def test_five_weekdays_make_40_regular_hours():
    monday = date(2026, 10, 26)
    records = [
        {"date": (monday + timedelta(days=day)).isoformat(), "status": "Present"}
        for day in range(5)
    ]

    result = calculate_salary_hours(records)

    assert sum(day["regular_hours"] for day in result) == 40
    assert sum(day["overtime_hours"] for day in result) == 0


def test_saturday_shift_is_six_regular_hours_even_after_full_weekdays():
    monday = date(2026, 10, 26)
    records = [
        {"date": (monday + timedelta(days=day)).isoformat(), "status": "Present"}
        for day in range(5)
    ]
    records.append({
        "date": (monday + timedelta(days=5)).isoformat(),
        "status": "Present",
        "start_time": "07:00",
        "end_time": "13:00",
    })

    result = calculate_salary_hours(records)

    assert sum(day["regular_hours"] for day in result) == 46
    assert sum(day["overtime_hours"] for day in result) == 0


def test_hours_beyond_each_days_standard_shift_are_overtime():
    result = calculate_salary_hours([{
        "date": "2026-10-26",
        "status": "Present",
        "start_time": "08:00",
        "end_time": "19:00",
    }])

    assert result[0]["regular_hours"] == 8
    assert result[0]["overtime_hours"] == 2


def test_custom_hours_after_17_are_paid_at_twenty_one_rand_per_hour(monkeypatch):
    employee = {
        "id": "employee-1",
        "name": "Worker",
        "weekly_salary": 1000,
    }
    records = {
        "employees": [employee],
        "attendance": [{
            "employee_id": "employee-1",
            "date": "2026-10-26",
            "status": "Present",
            "start_time": "08:00",
            "end_time": "19:00",
        }],
        "piece_production": [],
        "salary_advances": [],
        "salary_cuts": [],
        "deleted_employees": [],
    }

    async def fake_listall(collection, *_args, **_kwargs):
        return records.get(collection, [])

    monkeypatch.setattr(server, "listall", fake_listall)

    report = asyncio.run(server.salary_report("2026-10-26", "2026-11-01"))
    result = report["employees"][0]

    assert result["regular_hours"] == 8
    assert result["overtime_hours"] == 2
    assert result["overtime_pay"] == 42
    assert result["regular_pay"] == 166.67
    assert result["gross_salary"] == 208.67


def test_custom_shift_after_17_does_not_count_post_17_hours_as_regular():
    result = calculate_salary_hours([{
        "date": "2026-10-26",
        "status": "Present",
        "start_time": "12:00",
        "end_time": "19:00",
    }])

    assert result[0]["regular_hours"] == 5
    assert result[0]["overtime_hours"] == 2
    assert result[0]["overtime_after_17_hours"] == 2


def test_only_time_after_17_counts_as_overtime_even_when_shift_starts_early():
    result = calculate_salary_hours([{
        "date": "2026-10-26",
        "status": "Present",
        "start_time": "07:00",
        "end_time": "18:00",
    }])

    assert result[0]["regular_hours"] == 9
    assert result[0]["overtime_hours"] == 1
    assert result[0]["overtime_after_17_hours"] == 1


def test_eight_to_eighteen_weekday_counts_nine_worked_hours_and_one_overtime():
    result = calculate_salary_hours([{
        "date": "2026-10-26",
        "status": "Present",
        "start_time": "08:00",
        "end_time": "18:00",
    }])[0]

    assert result["regular_hours"] == 8
    assert result["overtime_hours"] == 1
    assert result["regular_hours"] + result["overtime_hours"] == 9
    assert result["worked_hours"] == 9


def test_saturday_seven_to_thirteen_counts_six_hours_without_lunch():
    result = calculate_salary_hours([{
        "date": "2026-10-31",
        "status": "Present",
        "start_time": "07:00",
        "end_time": "13:00",
    }])[0]

    assert result["regular_hours"] == 6
    assert result["overtime_hours"] == 0
    assert result["attendance_fraction"] == 1
    assert result["worked_hours"] == 6


def test_long_custom_shift_ending_by_17_has_no_overtime():
    result = calculate_salary_hours([{
        "date": "2026-10-26",
        "status": "Present",
        "start_time": "06:00",
        "end_time": "16:00",
    }])

    assert result[0]["overtime_hours"] == 0


def test_shift_starting_after_17_counts_only_hours_after_its_start_as_overtime():
    result = calculate_salary_hours([{
        "date": "2026-10-26",
        "status": "Present",
        "start_time": "18:00",
        "end_time": "20:00",
    }])

    assert result[0]["worked_hours"] == 2
    assert result[0]["regular_hours"] == 0
    assert result[0]["overtime_hours"] == 2


def test_standard_weekday_shift_excludes_one_hour_lunch_break():
    result = calculate_salary_hours([{
        "date": "2026-10-26",
        "status": "Present",
        "start_time": "08:00",
        "end_time": "17:00",
    }])

    assert result[0]["regular_hours"] == 8
    assert result[0]["overtime_hours"] == 0


def test_short_custom_shift_earns_pay_proportional_to_regular_hours():
    result = calculate_salary_hours([{
        "date": "2026-10-26",
        "status": "Present",
        "start_time": "08:00",
        "end_time": "12:00",
    }])

    assert result[0]["regular_hours"] == 4
    assert result[0]["attendance_fraction"] == 0.5


def test_manual_overtime_is_used_instead_of_saved_times_only_when_entered():
    result = calculate_salary_hours([{
        "date": "2026-10-26",
        "status": "Present",
        "start_time": "08:00",
        "end_time": "13:00",
        "overtime_hours": 2,
    }])

    assert result[0]["regular_hours"] == 3
    assert result[0]["overtime_hours"] == 2


def test_manual_overtime_without_clock_times_is_separate_from_scheduled_hours():
    result = calculate_salary_hours([{
        "date": "2026-10-26",
        "status": "Present",
        "overtime_hours": 2,
    }])

    assert result[0]["regular_hours"] == 8
    assert result[0]["overtime_hours"] == 2


def test_report_pays_manual_overtime_separately_from_regular_hours(monkeypatch):
    employee = {
        "id": "employee-manual-overtime",
        "name": "Worker",
        "weekly_salary": 1000,
    }
    records = {
        "employees": [employee],
        "attendance": [{
            "employee_id": employee["id"],
            "date": "2026-10-26",
            "status": "Present",
            "start_time": "08:00",
            "end_time": "13:00",
            "overtime_hours": 2,
        }],
        "piece_production": [],
        "salary_advances": [],
        "salary_cuts": [],
    }

    async def fake_listall(collection, *_args, **_kwargs):
        return records.get(collection, [])

    monkeypatch.setattr(server, "listall", fake_listall)

    result = asyncio.run(
        server.salary_report("2026-10-26", "2026-10-31")
    )["employees"][0]

    assert result["worked_hours"] == 5
    assert result["regular_hours"] == 3
    assert result["overtime_hours"] == 2
    assert result["regular_pay"] == 166.67
    assert result["overtime_pay"] == 42
    assert result["gross_salary"] == 208.67


def test_half_day_without_times_defaults_to_four_hours():
    result = calculate_salary_hours([{"date": "2026-10-26", "status": "Half Day"}])

    assert result[0]["regular_hours"] == 4
    assert result[0]["overtime_hours"] == 0


def test_saturday_without_times_defaults_to_six_hours():
    result = calculate_salary_hours([{"date": "2026-10-31", "status": "Present"}])

    assert result[0]["regular_hours"] == 6
    assert result[0]["overtime_hours"] == 0


def test_six_day_schedule_totals_46_worked_hours():
    monday = date(2026, 10, 26)
    records = [
        {"date": (monday + timedelta(days=day)).isoformat(), "status": "Present"}
        for day in range(6)
    ]

    result = calculate_salary_hours(records)

    assert sum(day["regular_hours"] for day in result) == 46
    assert sum(day["overtime_hours"] for day in result) == 0


def test_fixed_weekly_salary_1100_for_four_days_and_five_overtime_hours(monkeypatch):
    employee = {
        "id": "employee-fixed",
        "name": "Fixed Worker",
        "weekly_salary": 1100,
        "overtime_rate": 50,
    }
    records = {
        "employees": [employee],
        "attendance": [
            {
                "employee_id": "employee-fixed",
                "date": f"2026-10-{day:02d}",
                "status": "Present",
                "overtime_hours": 5 if day == 29 else 0,
            }
            for day in range(26, 30)
        ],
        "piece_production": [],
        "salary_advances": [],
        "salary_cuts": [],
    }

    async def fake_listall(collection, *_args, **_kwargs):
        return records.get(collection, [])

    monkeypatch.setattr(server, "listall", fake_listall)

    result = asyncio.run(
        server.salary_report("2026-10-26", "2026-10-31")
    )["employees"][0]

    assert result["weekly_salary"] == 1100
    assert result["present_days"] == 4
    assert result["regular_pay"] == 733.33
    assert result["overtime_hours"] == 5
    assert result["overtime_pay"] == 250
    assert result["gross_salary"] == 983.33


def test_fixed_weekly_salary_six_days_is_full_salary(monkeypatch):
    employee = {
        "id": "employee-fixed",
        "name": "Fixed Worker",
        "weekly_salary": 1100,
    }
    records = {
        "employees": [employee],
        "attendance": [
            {"employee_id": "employee-fixed", "date": f"2026-10-{day:02d}", "status": "Present"}
            for day in range(26, 32)
        ],
        "piece_production": [],
        "salary_advances": [],
        "salary_cuts": [],
    }

    async def fake_listall(collection, *_args, **_kwargs):
        return records.get(collection, [])

    monkeypatch.setattr(server, "listall", fake_listall)

    result = asyncio.run(
        server.salary_report("2026-10-26", "2026-10-31")
    )["employees"][0]

    assert result["regular_pay"] == 1100
    assert result["gross_salary"] == 1100
    assert result["overtime_pay"] == 0


def test_salary_report_pays_only_hours_after_17_as_overtime(monkeypatch):
    employee = {
        "id": "employee-1",
        "name": "Worker",
        "weekly_salary": 1000,
        "hourly_rate": 20,
        "hours_per_week": 45,
        "work_days_per_week": 5,
    }
    attendance = [
        {
            "employee_id": "employee-1", "date": "2026-10-26", "status": "Present",
            "start_time": "08:00", "end_time": "19:00",
        },
        {
            "employee_id": "employee-1", "date": "2026-10-27", "status": "Half Day",
            "overtime_hours": 1,
        },
        {"employee_id": "employee-1", "date": "2026-10-28", "status": "Absent"},
        {
            "employee_id": "employee-1", "date": "2026-10-31", "status": "Present",
            "start_time": "08:00", "end_time": "15:00",
        },
    ]
    records = {
        "employees": [employee],
        "attendance": attendance,
        "piece_production": [],
        "salary_advances": [],
        "salary_cuts": [],
    }

    async def fake_listall(collection, *_args, **_kwargs):
        return records.get(collection, [])

    monkeypatch.setattr(server, "listall", fake_listall)

    report = asyncio.run(server.salary_report("2026-10-26", "2026-11-01"))
    result = report["employees"][0]

    assert result["present_days"] == 2
    assert result["half_days"] == 1
    assert result["regular_hours"] == 20
    assert result["worked_hours"] == 22
    assert result["regular_pay"] == 416.67
    assert result["overtime_hours"] == 3
    assert result["overtime_pay"] == 63
    assert result["gross_salary"] == 479.67
    assert result["work_days_per_week"] == 6
    assert result["hours_per_week"] == 45
    assert [day["pay"] for day in result["days"]] == [208.67, 104.33, 0, 166.67]


def test_full_six_day_attendance_earns_the_fixed_weekly_salary(monkeypatch):
    employee = {
        "id": "employee-1",
        "name": "Anele Fabric",
        "weekly_salary": 800,
        "hours_per_week": 45,
    }
    monday = date(2026, 10, 26)
    records = {
        "employees": [employee],
        "attendance": [
            {
                "employee_id": "employee-1",
                "date": (monday + timedelta(days=offset)).isoformat(),
                "status": "Present",
                "start_time": "08:00",
                "end_time": "12:00",
            }
            for offset in range(6)
        ],
        "piece_production": [],
        "salary_advances": [],
        "salary_cuts": [],
    }

    async def fake_listall(collection, *_args, **_kwargs):
        return records.get(collection, [])

    monkeypatch.setattr(server, "listall", fake_listall)

    report = asyncio.run(server.salary_report("2026-10-26", "2026-11-01"))
    result = report["employees"][0]

    assert result["regular_hours"] == 24
    assert result["regular_pay"] == 800
    assert result["overtime_hours"] == 0
    assert result["gross_salary"] == 800


def test_weekly_salary_is_proportional_to_present_and_half_days(monkeypatch):
    employee = {
        "id": "employee-1",
        "name": "Anele Fabric",
        "weekly_salary": 800,
    }
    monday = date(2026, 10, 26)
    statuses = ["Present", "Present", "Present", "Present", "Half Day", "Absent"]
    records = {
        "employees": [employee],
        "attendance": [
            {
                "employee_id": employee["id"],
                "date": (monday + timedelta(days=offset)).isoformat(),
                "status": status,
            }
            for offset, status in enumerate(statuses)
        ],
        "piece_production": [],
        "salary_advances": [],
        "salary_cuts": [],
    }

    async def fake_listall(collection, *_args, **_kwargs):
        return records.get(collection, [])

    monkeypatch.setattr(server, "listall", fake_listall)

    result = asyncio.run(
        server.salary_report("2026-10-26", "2026-10-31")
    )["employees"][0]

    assert result["regular_pay"] == 600
    assert result["gross_salary"] == 600


def test_five_weekdays_earn_five_sixths_of_fixed_weekly_salary(monkeypatch):
    employee = {
        "id": "employee-1",
        "name": "Anele Fabric",
        "weekly_salary": 1000,
        "hours_per_week": 45,
    }
    monday = date(2026, 10, 26)
    records = {
        "employees": [employee],
        "attendance": [
            {
                "employee_id": "employee-1",
                "date": (monday + timedelta(days=offset)).isoformat(),
                "status": "Present",
            }
            for offset in range(5)
        ],
        "piece_production": [],
        "salary_advances": [],
        "salary_cuts": [],
    }

    async def fake_listall(collection, *_args, **_kwargs):
        return records.get(collection, [])

    monkeypatch.setattr(server, "listall", fake_listall)

    report = asyncio.run(server.salary_report("2026-10-26", "2026-11-01"))
    result = report["employees"][0]

    assert result["regular_hours"] == 40
    assert result["regular_pay"] == 833.33
    assert result["gross_salary"] == 833.33


def test_monthly_fixed_employees_are_recognized_by_name():
    assert server.is_monthly_fixed_salary_employee({"name": "YASSINE"})
    assert server.is_monthly_fixed_salary_employee({"name": "MR. YASEEN"})
    assert server.is_monthly_fixed_salary_employee({"name": "Yassine Uncle"})
    assert server.is_monthly_fixed_salary_employee({"name": "AMEENA"})
    assert server.is_monthly_fixed_salary_employee({"name": "Amina"})
    assert not server.is_monthly_fixed_salary_employee({"name": "Yaseen"})


def test_fixed_manager_and_housemaid_are_always_present_for_salary_only(monkeypatch):
    records = {
        "employees": [
            {"id": "yassine", "name": "Yassine Uncle", "monthly_salary": 18000},
            {"id": "ameena", "name": "AMEENA", "monthly_salary": 9000},
        ],
        "attendance": [],
        "piece_production": [],
        "salary_advances": [],
        "salary_cuts": [],
    }

    async def fake_listall(collection, *_args, **_kwargs):
        return records.get(collection, [])

    monkeypatch.setattr(server, "listall", fake_listall)

    report = asyncio.run(server.salary_report("2026-11-01", "2026-11-30", include_monthly_salaries=True))
    assert all(result["present_days"] == 0 for result in report["employees"])


def test_monthly_fixed_salary_is_paid_once_for_a_complete_month(monkeypatch):
    employee = {
        "id": "employee-monthly",
        "name": "MR. YASEEN",
        "monthly_salary": 12000,
        "weekly_salary": 1000,
    }
    records = {
        "employees": [employee],
        "attendance": [],
        "piece_production": [],
        "salary_advances": [],
        "salary_cuts": [],
    }

    async def fake_listall(collection, *_args, **_kwargs):
        return records.get(collection, [])

    monkeypatch.setattr(server, "listall", fake_listall)

    report = asyncio.run(server.salary_report("2026-10-01", "2026-10-31"))
    result = report["employees"][0]

    assert result["pay_frequency"] == "monthly_fixed"
    assert result["monthly_salary"] == 12000
    assert result["gross_salary"] == 12000
    assert result["regular_pay"] == 0
    assert result["overtime_pay"] == 0


def test_monthly_fixed_salary_is_not_repeated_in_a_partial_month(monkeypatch):
    records = {
        "employees": [{"id": "employee-monthly", "name": "AMEENA", "monthly_salary": 9000}],
        "attendance": [],
        "piece_production": [],
        "salary_advances": [],
        "salary_cuts": [],
    }

    async def fake_listall(collection, *_args, **_kwargs):
        return records.get(collection, [])

    monkeypatch.setattr(server, "listall", fake_listall)

    report = asyncio.run(server.salary_report("2026-10-26", "2026-11-01"))

    assert report["employees"][0]["gross_salary"] == 0
    assert report["employees"][0]["is_full_month_period"] is False


def test_monthly_fixed_salary_can_be_explicitly_included_in_a_weekly_report(monkeypatch):
    employee = {
        "id": "employee-yaseen",
        "name": "Yassine Uncle",
        "monthly_salary": 18000,
    }
    records = {
        "employees": [employee],
        "attendance": [],
        "piece_production": [],
        "salary_advances": [{
            "employee_id": employee["id"],
            "date": "2026-10-31",
            "amount": 1200,
        }],
        "salary_cuts": [],
    }

    async def fake_listall(collection, *_args, **_kwargs):
        return records.get(collection, [])

    monkeypatch.setattr(server, "listall", fake_listall)

    report = asyncio.run(server.salary_report(
        "2026-11-02",
        "2026-11-07",
        include_monthly_salaries=True,
    ))
    result = report["employees"][0]

    assert result["pay_frequency"] == "monthly_fixed"
    assert result["monthly_salary"] == 18000
    assert result["gross_salary"] == 18000
    assert result["cut"] == 0
    assert result["net_salary"] == 18000
    assert result["balance_before_period"] == 1200
    assert result["balance_after_period"] == 1200
    assert result["is_full_month_period"] is False


def test_salary_payroll_keys_are_unique_by_week_or_calendar_month():
    assert server.salary_payroll_key("weekly", "2026-11-02", "2026-11-07") == "weekly:2026-11-02"
    assert server.salary_payroll_key("weekly", "2026-11-30", "2026-12-05") == "weekly:2026-11-30"
    assert server.salary_payroll_key("monthly", "2026-11-01", "2026-11-30") == "monthly:2026-11"


def test_empty_cross_month_week_still_returns_salary_rows_and_queries_inclusive_dates(monkeypatch):
    employee = {
        "id": "employee-empty-week",
        "name": "Worker One",
        "weekly_salary": 600,
    }
    records = {
        "employees": [employee],
        "attendance": [],
        "piece_production": [],
        "salary_advances": [],
        "salary_cuts": [],
    }
    queries = {}

    async def fake_listall(collection, flt=None, *_args, **_kwargs):
        queries[collection] = flt
        return records.get(collection, [])

    monkeypatch.setattr(server, "listall", fake_listall)

    report = asyncio.run(server.salary_report("2026-11-30", "2026-12-05"))

    assert report["start_date"] == "2026-11-30"
    assert report["end_date"] == "2026-12-05"
    assert queries["attendance"] == {
        "date": {"$gte": "2026-11-30", "$lte": "2026-12-05"},
    }
    assert report["employees"][0]["employee_id"] == employee["id"]
    assert report["employees"][0]["days"] == []


def test_monthly_fixed_employee_names_cannot_be_paid_in_two_weekly_periods():
    employee = {"name": "Yassine Uncle", "monthly_salary": 18000}
    assert server.is_monthly_fixed_salary_employee(employee)

    ameena = {"name": "AMEENA", "monthly_salary": 9000}
    assert server.is_monthly_fixed_salary_employee(ameena)


def test_yaseen_uncle_november_salary_does_not_apply_an_automatic_balance_deduction(monkeypatch):
    employee = {
        "id": "employee-yaseen",
        "name": "Yassine Uncle",
        "monthly_salary": 18000,
        "weekly_salary": 1200,
    }
    records = {
        "employees": [employee],
        "attendance": [],
        "piece_production": [],
        "salary_advances": [{
            "employee_id": employee["id"],
            "date": "2026-10-31",
            "amount": 1200,
        }],
        "salary_cuts": [],
    }

    async def fake_listall(collection, *_args, **_kwargs):
        return records.get(collection, [])

    monkeypatch.setattr(server, "listall", fake_listall)

    report = asyncio.run(server.salary_report("2026-11-01", "2026-11-30"))
    result = report["employees"][0]

    assert result["pay_frequency"] == "monthly_fixed"
    assert result["monthly_salary"] == 18000
    assert result["gross_salary"] == 18000
    assert result["cut"] == 0
    assert result["net_salary"] == 18000
    assert result["balance_before_period"] == 1200
    assert result["balance_after_period"] == 1200


def test_yaseen_uncle_monthly_report_uses_only_the_manual_balance_deduction(monkeypatch):
    employee = {"id": "employee-yaseen", "name": "Yaseen Uncle", "monthly_salary": 18000}
    records = {
        "employees": [employee],
        "attendance": [],
        "piece_production": [],
        "salary_advances": [{"employee_id": employee["id"], "date": "2026-10-31", "amount": 1200}],
        "salary_cuts": [{
            "employee_id": employee["id"], "start_date": "2026-11-02", "end_date": "2026-11-07",
            "amount": 400,
        }],
    }

    async def fake_listall(collection, *_args, **_kwargs):
        return records.get(collection, [])

    monkeypatch.setattr(server, "listall", fake_listall)

    result = asyncio.run(server.salary_report("2026-11-01", "2026-11-30"))["employees"][0]

    assert result["monthly_salary"] == 18000
    assert result["cut"] == 400
    assert result["net_salary"] == 17600
    assert result["balance_after_period"] == 800


def test_yaseen_uncle_is_not_paid_monthly_in_a_partial_november_period(monkeypatch):
    employee = {"id": "employee-yaseen", "name": "Yaseen Uncle", "monthly_salary": 18000}
    records = {
        "employees": [employee],
        "attendance": [],
        "piece_production": [],
        "salary_advances": [],
        "salary_cuts": [],
    }

    async def fake_listall(collection, *_args, **_kwargs):
        return records.get(collection, [])

    monkeypatch.setattr(server, "listall", fake_listall)

    result = asyncio.run(server.salary_report("2026-11-02", "2026-11-07"))["employees"][0]

    assert result["pay_frequency"] == "monthly_fixed"
    assert result["monthly_salary"] == 18000
    assert result["gross_salary"] == 0
    assert result["cut"] == 0


def test_salary_report_sums_duplicate_cuts_for_the_selected_period(monkeypatch):
    employee = {"id": "employee-1", "name": "Worker", "weekly_salary": 600}
    period_cuts = [
        {"employee_id": employee["id"], "start_date": "2026-11-02", "end_date": "2026-11-07", "amount": amount}
        for amount in (100, 200)
    ]
    records = {
        "employees": [employee],
        "attendance": [{
            "employee_id": employee["id"], "date": (date(2026, 11, 2) + timedelta(days=offset)).isoformat(),
            "status": "Present",
        } for offset in range(6)],
        "piece_production": [],
        "salary_advances": [],
        "salary_cuts": period_cuts,
    }

    async def fake_listall(collection, *_args, **_kwargs):
        return records.get(collection, [])

    monkeypatch.setattr(server, "listall", fake_listall)

    first = asyncio.run(server.salary_report("2026-11-02", "2026-11-07"))["employees"][0]
    second = asyncio.run(server.salary_report("2026-11-02", "2026-11-07"))["employees"][0]

    assert first["cut"] == second["cut"] == 300


def test_missing_monthly_salary_is_not_replaced_by_a_weekly_default_and_unmatched_attendance_is_reported(monkeypatch):
    employee = {
        "id": "employee-yassine",
        "name": "Yassine Uncle",
        "weekly_salary": 5300,
    }
    records = {
        "employees": [employee],
        "attendance": [{
            "employee_id": "missing-employee",
            "employee_name": "Unmatched worker",
            "date": "2026-11-03",
            "status": "Present",
        }],
        "piece_production": [],
        "salary_advances": [],
        "salary_cuts": [],
        "deleted_employees": [],
    }

    async def fake_listall(collection, *_args, **_kwargs):
        return records.get(collection, [])

    monkeypatch.setattr(server, "listall", fake_listall)

    report = asyncio.run(server.salary_report("2026-11-02", "2026-11-07", include_monthly_salaries=True))

    assert report["employees"][0]["pay_frequency"] == "monthly_fixed"
    assert report["employees"][0]["gross_salary"] == 5300
    assert report["employees"][0]["salary_rate_missing"] is False
    assert report["unmatched_attendance_records"] == [{
        "employee_id": "missing-employee",
        "employee_name": "Unmatched worker",
        "date": "2026-11-03",
        "status": "Present",
    }]


def test_salary_report_resolves_unique_employee_name_references_in_memory(monkeypatch):
    employee = {
        "id": "employee-current",
        "name": "Worker One",
        "pay_mode": "standard",
        "weekly_salary": 600,
        "active": True,
    }
    records = {
        "employees": [employee],
        "attendance": [{
            "employee_id": "old-attendance-id",
            "employee_name": "  WORKER   ONE ",
            "date": "2026-11-03",
            "status": "Present",
        }],
        "piece_production": [{
            "employee_id": "old-piecework-id",
            "employee_name": "Worker One",
            "date": "2026-11-03",
        }],
        "salary_advances": [],
        "salary_cuts": [],
        "deleted_employees": [],
    }

    async def fake_listall(collection, *_args, **_kwargs):
        return records.get(collection, [])

    monkeypatch.setattr(server, "listall", fake_listall)
    report = asyncio.run(server.salary_report("2026-11-02", "2026-11-07"))

    assert report["unmatched_attendance_records"] == []
    assert report["unmatched_piecework_records"] == []
    assert report["resolved_attendance_reference_count"] == 1
    assert report["resolved_piecework_reference_count"] == 1
    assert len(report["employees"][0]["days"]) == 1


def test_salary_report_does_not_guess_ambiguous_employee_name_matches(monkeypatch):
    records = {
        "employees": [
            {"id": "employee-a", "name": "Worker One", "pay_mode": "standard", "weekly_salary": 600},
            {"id": "employee-b", "name": " worker   one ", "pay_mode": "standard", "weekly_salary": 600},
        ],
        "attendance": [{
            "employee_id": "old-id",
            "employee_name": "Worker One",
            "date": "2026-11-03",
            "status": "Present",
        }],
        "piece_production": [],
        "salary_advances": [],
        "salary_cuts": [],
        "deleted_employees": [],
    }

    async def fake_listall(collection, *_args, **_kwargs):
        return records.get(collection, [])

    monkeypatch.setattr(server, "listall", fake_listall)
    report = asyncio.run(server.salary_report("2026-11-02", "2026-11-07"))

    assert report["resolved_attendance_reference_count"] == 0
    assert report["unmatched_attendance_records"][0]["employee_id"] == "old-id"


def test_salary_report_prefers_explicit_merged_employee_reference(monkeypatch):
    records = {
        "employees": [
            {"id": "employee-a", "name": "Worker One", "pay_mode": "standard", "weekly_salary": 600},
            {"id": "employee-b", "name": "Worker One", "pay_mode": "standard", "weekly_salary": 600},
        ],
        "attendance": [{
            "employee_id": "archived-employee",
            "employee_name": "Worker One",
            "date": "2026-11-03",
            "status": "Present",
        }],
        "piece_production": [],
        "salary_advances": [],
        "salary_cuts": [],
        "deleted_employees": [{
            "id": "archived-employee",
            "merged_into_employee_id": "employee-b",
        }],
    }

    async def fake_listall(collection, *_args, **_kwargs):
        return records.get(collection, [])

    monkeypatch.setattr(server, "listall", fake_listall)
    report = asyncio.run(server.salary_report("2026-11-02", "2026-11-07"))

    assert report["unmatched_attendance_records"] == []
    assert len(report["employees"][1]["days"]) == 1
    assert report["employees"][0]["days"] == []


def test_explicit_monthly_salary_without_monthly_rate_remains_incomplete(monkeypatch):
    records = {
        "employees": [{
            "id": "employee-monthly",
            "name": "Worker One",
            "pay_mode": "monthly",
            "weekly_salary": 5300,
            "active": True,
        }],
        "attendance": [],
        "piece_production": [],
        "salary_advances": [],
        "salary_cuts": [],
    }

    async def fake_listall(collection, *_args, **_kwargs):
        return records.get(collection, [])

    monkeypatch.setattr(server, "listall", fake_listall)
    report = asyncio.run(server.salary_report("2026-11-02", "2026-11-07"))

    assert report["employees"][0]["salary_rate_missing"] is True
    assert report["employees"][0]["gross_salary"] == 0


def test_salary_reference_resolution_stays_within_each_active_company(monkeypatch):
    company_ids = (
        server.DEFAULT_COMPANY_ID,
        server.MANUFACTURING_COMPANY_ID,
        server.WHOLESALERS_COMPANY_ID,
        server.IMRAAN_PLASTICS_COMPANY_ID,
    )
    for company_id in company_ids:
        employee = {
            "id": f"employee-{company_id}",
            "name": "Worker One",
            "pay_mode": "standard",
            "weekly_salary": 600,
        }
        records = {
            "employees": [employee],
            "attendance": [{
                "employee_id": f"legacy-{company_id}",
                "employee_name": "Worker One",
                "date": "2026-11-03",
                "status": "Present",
            }],
            "piece_production": [],
            "salary_advances": [],
            "salary_cuts": [],
            "deleted_employees": [],
        }

        async def fake_listall(collection, *_args, **_kwargs):
            assert server.active_company_id.get() == company_id
            return records.get(collection, [])

        monkeypatch.setattr(server, "listall", fake_listall)
        token = server.active_company_id.set(company_id)
        try:
            report = asyncio.run(server.salary_report("2026-11-02", "2026-11-07"))
        finally:
            server.active_company_id.reset(token)

        assert report["unmatched_attendance_records"] == []
        assert report["employees"][0]["employee_id"] == employee["id"]


def test_monthly_report_includes_manual_cuts_from_each_weekly_payroll(monkeypatch):
    employee = {"id": "employee-weekly", "name": "Worker", "weekly_salary": 600}
    attendance = [
        {
            "employee_id": employee["id"],
            "date": (date(2026, 11, 2) + timedelta(days=week * 7 + day)).isoformat(),
            "status": "Present",
        }
        for week in range(2)
        for day in range(6)
    ]
    records = {
        "employees": [employee],
        "attendance": attendance,
        "piece_production": [],
        "salary_advances": [],
        "salary_cuts": [
            {"employee_id": employee["id"], "start_date": "2026-11-02", "end_date": "2026-11-07", "amount": 100},
            {"employee_id": employee["id"], "start_date": "2026-11-09", "end_date": "2026-11-14", "amount": 200},
        ],
    }

    async def fake_listall(collection, *_args, **_kwargs):
        return records.get(collection, [])

    monkeypatch.setattr(server, "listall", fake_listall)

    result = asyncio.run(server.salary_report("2026-11-01", "2026-11-30"))["employees"][0]

    assert result["gross_salary"] == 1200
    assert result["cut"] == 300
    assert result["net_salary"] == 900


def test_salary_report_live_balance_includes_new_advance_in_current_week(monkeypatch):
    employee = {"id": "employee-live-balance", "name": "Worker", "weekly_salary": 600}
    records = {
        "employees": [employee],
        "attendance": [],
        "piece_production": [],
        "salary_advances": [
            {"employee_id": employee["id"], "date": "2026-11-23", "amount": 500},
            {"employee_id": employee["id"], "date": "2026-11-25", "amount": 300},
            {"employee_id": employee["id"], "date": "2026-11-30", "amount": 1000},
        ],
        "salary_cuts": [],
    }

    async def fake_listall(collection, *_args, **_kwargs):
        return records.get(collection, [])

    monkeypatch.setattr(server, "listall", fake_listall)

    result = asyncio.run(server.salary_report("2026-11-23", "2026-11-28"))["employees"][0]

    # The current total balance must include additions dated inside this week,
    # while the opening balance remains a historical period-start snapshot.
    assert result["balance"] == 1800
    assert result["available_balance"] == 800
    assert result["balance_before_period"] == 0
    assert result["balance_after_period"] == 800
    assert result["period_remaining_balance"] == 800


def test_salary_report_replays_multiple_balance_replacements_and_later_activity(monkeypatch):
    employee = {"id": "employee-replaced-balance", "name": "Worker", "weekly_salary": 600}
    records = {
        "employees": [employee],
        "attendance": [],
        "piece_production": [],
        "salary_advances": [{
            "id": "advance-before-replacement",
            "employee_id": employee["id"],
            "date": "2026-10-01",
            "created_at": "2026-10-01T10:00:00+00:00",
            "amount": 2500,
        }, {
            "id": "advance-after-replacement",
            "employee_id": employee["id"],
            "date": "2026-11-02",
            "created_at": "2026-11-02T10:00:00+00:00",
            "amount": 200,
        }, {
            "id": "advance-after-second-replacement",
            "employee_id": employee["id"],
            "date": "2026-11-05",
            "created_at": "2026-11-05T10:00:00+00:00",
            "amount": 100,
        }],
        "salary_cuts": [{
            "id": "cut-after-replacement",
            "employee_id": employee["id"],
            "start_date": "2026-11-02",
            "end_date": "2026-11-03",
            "created_at": "2026-11-03T10:00:00+00:00",
            "amount": 150,
        }, {
            "id": "cut-after-second-replacement",
            "employee_id": employee["id"],
            "start_date": "2026-11-02",
            "end_date": "2026-11-06",
            "created_at": "2026-11-06T10:00:00+00:00",
            "amount": 50,
        }],
        "salary_balance_modifications": [{
            "id": "replacement-one",
            "employee_id": employee["id"],
            "date": "2026-11-01",
            "created_at": "2026-11-01T10:00:00+00:00",
            "previous_balance": 2500,
            "new_balance": 1000,
            "modified_by": "admin-1",
            "modified_by_email": "admin@example.com",
        }, {
            "id": "replacement-two",
            "employee_id": employee["id"],
            "date": "2026-11-04",
            "created_at": "2026-11-04T10:00:00+00:00",
            "previous_balance": 1050,
            "new_balance": 900,
            "modified_by": "admin-1",
            "modified_by_email": "admin@example.com",
        }],
    }

    async def fake_listall(collection, *_args, **_kwargs):
        return records.get(collection, [])

    monkeypatch.setattr(server, "listall", fake_listall)

    result = asyncio.run(server.salary_report(
        "2026-11-02", "2026-11-07",
    ))["employees"][0]

    assert result["balance"] == 950
    assert result["balance_before_period"] == 1000
    assert result["balance_after_period"] == 950
    assert [entry["type"] for entry in result["balance_history"]] == [
        "advance", "modification", "advance", "cut", "modification",
        "advance", "cut",
    ]
    assert result["balance_history"][1]["previous_balance"] == 2500
    assert result["balance_history"][1]["new_balance"] == 1000
    assert result["balance_history"][4]["previous_balance"] == 1050
    assert result["balance_history"][4]["new_balance"] == 900
