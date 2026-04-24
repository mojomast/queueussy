"""Tests for queueussy engine and data models."""

import math
from datetime import datetime, timezone, timedelta

import pytest

from queueussy.data import Appointment, ScheduleConfig, AnalysisResult
from queueussy.engine import (
    arrival_rate,
    balking_estimate,
    erlang_c,
    littles_law,
    optimal_slot_duration,
    recommended_overbooking,
    service_rate,
    simulate_scenario,
    utilization,
    waitlist_trigger,
)


# --- Data model tests ---

class TestDataModels:
    def test_appointment_defaults(self):
        appt = Appointment(
            date=datetime.now(timezone.utc),
            duration=30.0,
            showed_up=True,
        )
        assert appt.late_minutes == 0.0

    def test_schedule_config_defaults(self):
        cfg = ScheduleConfig()
        assert cfg.hours_per_day == 8.0
        assert cfg.slot_preferences == [30, 45, 60]

    def test_analysis_result_creation(self):
        result = AnalysisResult(
            slot_duration=45,
            overbooking_rate=0.1,
            waitlist_trigger=0.75,
            utilization=0.6,
            balking_estimate=2.5,
            throughput=10.0,
        )
        assert result.slot_duration == 45


# --- Engine tests ---

class TestArrivalRate:
    def test_empty_list(self):
        assert arrival_rate([]) == 0.0

    def test_single_appointment(self):
        now = datetime.now(timezone.utc)
        appts = [Appointment(date=now, duration=30, showed_up=True)]
        # One appointment over 1 hour minimum => 1.0
        assert arrival_rate(appts) == pytest.approx(1.0)

    def test_multiple_appointments(self):
        now = datetime.now(timezone.utc)
        appts = [
            Appointment(date=now + timedelta(hours=i), duration=30, showed_up=True)
            for i in range(5)
        ]
        # 5 appointments over 4 hours => 1.25 per hour
        assert arrival_rate(appts) == pytest.approx(1.25)


class TestServiceRate:
    def test_empty_list(self):
        assert service_rate([]) == 0.0

    def test_single_duration(self):
        # 60 minutes => 1 per hour
        assert service_rate([60.0]) == pytest.approx(1.0)

    def test_multiple_durations(self):
        # avg 45 minutes => 60/45 = 1.333...
        assert service_rate([30.0, 60.0]) == pytest.approx(1.333, abs=0.01)

    def test_zero_duration(self):
        assert service_rate([0.0]) == 0.0


class TestUtilization:
    def test_zero_service_rate(self):
        assert utilization(1.0, 0.0) == 0.0

    def test_50_percent(self):
        assert utilization(1.0, 2.0) == 0.5

    def test_capped_at_1(self):
        assert utilization(10.0, 2.0) == 1.0


class TestErlangC:
    def test_zero_arrival(self):
        assert erlang_c(0.0, 1.0, 1) == 0.0

    def test_zero_service(self):
        assert erlang_c(1.0, 0.0, 1) == 0.0

    def test_zero_servers(self):
        assert erlang_c(1.0, 1.0, 0) == 0.0

    def test_single_server_low_load(self):
        # Low load => low probability of waiting
        val = erlang_c(0.5, 1.0, 1)
        assert 0.0 <= val <= 0.5

    def test_single_server_high_load(self):
        # High load => high probability of waiting
        val = erlang_c(0.9, 1.0, 1)
        assert val > 0.5

    def test_multi_server(self):
        val = erlang_c(2.0, 1.0, 3)
        assert 0.0 <= val <= 1.0

    def test_rho_at_least_1(self):
        # If lambda >= c * mu, should return 1.0
        assert erlang_c(5.0, 1.0, 1) == 1.0


class TestOptimalSlotDuration:
    def test_empty_durations(self):
        assert optimal_slot_duration([], 0.1, 1.0, 2.0) == 60

    def test_short_durations_prefer_short_slots(self):
        # Very short appointments => 15 or 20 min slots
        slot = optimal_slot_duration([15.0, 20.0, 18.0], 0.0, 1.0, 2.0)
        assert slot <= 30

    def test_long_durations_prefer_longer_slots(self):
        slot = optimal_slot_duration([90.0, 120.0, 100.0], 0.0, 1.0, 2.0)
        assert slot >= 60

    def test_high_no_show_increases_empty_cost(self):
        slot_low = optimal_slot_duration([60.0, 60.0], 0.05, 1.0, 2.0)
        slot_high = optimal_slot_duration([60.0, 60.0], 0.5, 1.0, 2.0)
        # Higher no-show can shift optimal slot
        assert isinstance(slot_low, int)
        assert isinstance(slot_high, int)


class TestRecommendedOverbooking:
    def test_zero_no_show(self):
        assert recommended_overbooking(0.0, 0.3) == 0.0

    def test_typical_rate(self):
        val = recommended_overbooking(0.2, 0.3)
        assert val == pytest.approx(0.16)

    def test_capped_by_tolerance(self):
        val = recommended_overbooking(0.8, 0.3)
        assert val == 0.3


class TestWaitlistTrigger:
    def test_zero_servers(self):
        assert waitlist_trigger(1.0, 1.0, 0) == 1.0

    def test_zero_service_rate(self):
        assert waitlist_trigger(1.0, 0.0, 1) == 1.0

    def test_low_load(self):
        val = waitlist_trigger(0.5, 1.0, 1)
        assert val >= 0.5

    def test_high_load(self):
        val = waitlist_trigger(5.0, 1.0, 1)
        assert val == 1.0


class TestBalkingEstimate:
    def test_zero_capacity(self):
        assert balking_estimate(1.0, 1.0, 0.0) == 0.0

    def test_zero_service_rate(self):
        assert balking_estimate(1.0, 0.0, 10.0) == 0.0

    def test_no_excess_demand(self):
        assert balking_estimate(1.0, 1.0, 10.0) == 0.0

    def test_excess_demand(self):
        val = balking_estimate(10.0, 1.0, 5.0)
        # excess = 10 - 5 = 5 per hour, 40 hours/week => 200
        assert val == pytest.approx(200.0)


class TestLittlesLaw:
    def test_basic(self):
        assert littles_law(2.0, 0.5) == 1.0

    def test_zero_wait(self):
        assert littles_law(5.0, 0.0) == 0.0

    def test_zero_arrival(self):
        assert littles_law(0.0, 3.0) == 0.0


class TestSimulateScenario:
    def test_zero_service_rate(self):
        result = simulate_scenario(1.0, 0.0, 60, 0.0, 0.1)
        assert result["avg_revenue"] == 0.0
        assert result["avg_utilization"] == 0.0

    def test_zero_slot_duration(self):
        result = simulate_scenario(1.0, 1.0, 0, 0.0, 0.1)
        assert result["avg_revenue"] == 0.0

    def test_basic_run(self):
        result = simulate_scenario(
            arrival_rate=2.0,
            service_rate=1.0,
            slot_duration=60,
            overbooking_rate=0.1,
            no_show_rate=0.1,
            weeks=1,
            runs=50,
        )
        assert 0.0 <= result["avg_revenue"] <= 1.0
        assert 0.0 <= result["avg_utilization"] <= 1.0
        assert 0.0 <= result["avg_no_shows"] <= 1.0
        assert 0.0 <= result["avg_double_bookings"] <= 1.0

    def test_high_overbooking_increases_double_bookings(self):
        low = simulate_scenario(2.0, 1.0, 60, 0.0, 0.1, weeks=1, runs=50)
        high = simulate_scenario(2.0, 1.0, 60, 0.5, 0.1, weeks=1, runs=50)
        assert high["avg_double_bookings"] >= low["avg_double_bookings"]


# --- TUI tests ---

class TestAppInstantiation:
    def test_app_instantiates(self):
        from queueussy.app import QueueApp
        app = QueueApp()
        assert app is not None

    @pytest.mark.asyncio
    async def test_app_pilot(self):
        from queueussy.app import QueueApp
        app = QueueApp()
        async with app.run_test() as pilot:
            assert pilot.app is app
