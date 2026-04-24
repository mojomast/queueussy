"""Queueing theory engine for appointment scheduling."""

import math
import random
from typing import List, Tuple

from queueussy.data import Appointment


def arrival_rate(historical_dates: List[Appointment]) -> float:
    """Estimate Poisson arrival rate λ (clients per hour) from historical data."""
    if not historical_dates:
        return 0.0
    # Sort by date to find time span
    sorted_dates = sorted(historical_dates, key=lambda a: a.date)
    first = sorted_dates[0].date
    last = sorted_dates[-1].date
    # Time span in hours (minimum 1 hour to avoid division by zero)
    hours = max(1.0, (last - first).total_seconds() / 3600.0)
    # Assume appointments are spread across working days; use total count / hours
    return len(historical_dates) / hours


def service_rate(durations: List[float]) -> float:
    """Estimate service rate μ (clients per hour) from appointment durations."""
    if not durations:
        return 0.0
    avg_duration = sum(durations) / len(durations)
    if avg_duration <= 0:
        return 0.0
    # μ = 1 / avg_duration_in_hours
    return 60.0 / avg_duration


def utilization(arrival_rate: float, service_rate: float) -> float:
    """Calculate utilization ρ = λ / μ."""
    if service_rate == 0:
        return 0.0
    return min(arrival_rate / service_rate, 1.0)


def erlang_c(arrival_rate: float, service_rate: float, servers: int) -> float:
    """Calculate Erlang C probability of waiting in an M/M/c queueussy."""
    if servers <= 0 or arrival_rate <= 0 or service_rate <= 0:
        return 0.0

    rho = arrival_rate / (servers * service_rate)
    if rho >= 1.0:
        return 1.0

    # Compute Erlang C numerator and denominator
    def _erlang_b(m: int, a: float) -> float:
        """Erlang B via recursive formula."""
        if m == 0:
            return 1.0
        inv_b = 1.0
        for i in range(1, m + 1):
            inv_b = i / a * inv_b + 1.0
        return 1.0 / inv_b

    a = arrival_rate / service_rate
    erlang_b = _erlang_b(servers, a)
    erlang_c_val = erlang_b / (1.0 - rho + rho * erlang_b)
    return max(0.0, min(1.0, erlang_c_val))


def optimal_slot_duration(
    durations: List[float],
    no_show_rate: float,
    cost_empty: float,
    cost_double: float,
) -> int:
    """Recommend optimal slot duration in minutes."""
    if not durations:
        return 60

    avg_duration = sum(durations) / len(durations)
    candidates = [15, 20, 30, 45, 60, 90, 120]

    best_duration = 60
    best_score = float("-inf")

    for slot in candidates:
        # Expected slots per hour
        slots_per_hour = 60.0 / slot
        # No-show probability means some slots go empty
        expected_empty_rate = no_show_rate * slots_per_hour
        # Double-booking risk increases as slot gets shorter relative to avg duration
        overlap_risk = max(0.0, (avg_duration - slot) / max(avg_duration, 1.0))
        expected_double_rate = overlap_risk * slots_per_hour

        # Net score: higher is better (revenue-like)
        # Filling slots is good, empty and double-booked are bad
        score = (
            slots_per_hour * 1.0
            - expected_empty_rate * cost_empty
            - expected_double_rate * cost_double
        )

        if score > best_score:
            best_score = score
            best_duration = slot

    return best_duration


def recommended_overbooking(no_show_rate: float, tolerance: float) -> float:
    """Recommend overbooking factor based on no-show rate."""
    if no_show_rate <= 0:
        return 0.0
    # Simple heuristic: overbook by a fraction of the no-show rate, capped by tolerance
    return min(no_show_rate * 0.8, tolerance)


def waitlist_trigger(arrival_rate: float, service_rate: float, servers: int) -> float:
    """Return utilization threshold at which to start a waitlist."""
    if servers <= 0 or service_rate <= 0:
        return 1.0
    rho = arrival_rate / (servers * service_rate)
    # Trigger waitlist when probability of waiting exceeds 20%
    prob_wait = erlang_c(arrival_rate, service_rate, servers)
    if prob_wait > 0.2:
        return min(rho, 1.0)
    # Otherwise suggest a threshold slightly above current utilization
    return min(rho + 0.1, 1.0)


def balking_estimate(
    arrival_rate: float, service_rate: float, capacity: float
) -> float:
    """Estimate clients lost per week due to balking (fully booked)."""
    if capacity <= 0 or service_rate <= 0:
        return 0.0
    # Effective service capacity per hour
    effective_capacity = capacity * service_rate
    if arrival_rate <= effective_capacity:
        return 0.0
    # Excess demand per hour
    excess = arrival_rate - effective_capacity
    # Assume 40 working hours per week
    hours_per_week = 40.0
    return excess * hours_per_week


def littles_law(arrival_rate: float, avg_wait: float) -> float:
    """Apply Little's Law: L = λW.

    arrival_rate in clients per hour, avg_wait in hours.
    Returns average number of clients in the system.
    """
    return arrival_rate * avg_wait


def simulate_scenario(
    arrival_rate: float,
    service_rate: float,
    slot_duration: int,
    overbooking_rate: float,
    no_show_rate: float,
    weeks: int = 4,
    runs: int = 1000,
) -> dict:
    """Discrete-event simulation of appointment schedule.

    Returns averages over runs:
        - avg_revenue: fraction of slots filled (0-1)
        - avg_utilization: actual utilization of available time
        - avg_no_shows: fraction of booked that no-showed
        - avg_double_bookings: fraction of slots double-booked
    """
    if service_rate <= 0 or slot_duration <= 0:
        return {
            "avg_revenue": 0.0,
            "avg_utilization": 0.0,
            "avg_no_shows": 0.0,
            "avg_double_bookings": 0.0,
        }

    hours_per_week = 40.0
    total_hours = hours_per_week * weeks
    slots_per_hour = 60.0 / slot_duration
    total_slots = int(total_hours * slots_per_hour)

    total_revenue = 0.0
    total_utilization = 0.0
    total_no_shows = 0.0
    total_double_bookings = 0.0

    for _ in range(runs):
        # Base bookings (Poisson arrivals)
        expected_bookings = arrival_rate * total_hours
        bookings = max(0, int(random.gauss(expected_bookings, math.sqrt(expected_bookings))))

        # Apply overbooking
        overbooked = int(bookings * (1.0 + overbooking_rate))

        # Randomly assign bookings to slots (uniform)
        slot_bookings = [0] * total_slots
        for _b in range(overbooked):
            slot = random.randint(0, total_slots - 1)
            slot_bookings[slot] += 1

        no_shows = 0
        double_bookings = 0
        filled_slots = 0
        used_time = 0.0

        for count in slot_bookings:
            if count == 0:
                continue
            if count == 1:
                # Single booking: may no-show
                if random.random() < no_show_rate:
                    no_shows += 1
                else:
                    filled_slots += 1
                    used_time += slot_duration
            else:
                # Double-booked: assume first shows, rest may no-show
                # For simplicity, each has independent no-show chance
                showed = sum(1 for _ in range(count) if random.random() >= no_show_rate)
                if showed > 0:
                    filled_slots += 1
                    used_time += slot_duration
                no_shows += (count - showed)
                double_bookings += 1

        total_revenue += filled_slots / total_slots if total_slots > 0 else 0.0
        total_utilization += used_time / (total_hours * 60.0) if total_hours > 0 else 0.0
        total_no_shows += no_shows / max(overbooked, 1)
        total_double_bookings += double_bookings / total_slots if total_slots > 0 else 0.0

    return {
        "avg_revenue": total_revenue / runs,
        "avg_utilization": total_utilization / runs,
        "avg_no_shows": total_no_shows / runs,
        "avg_double_bookings": total_double_bookings / runs,
    }
