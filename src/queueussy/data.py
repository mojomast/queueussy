"""Data models for queueussy appointment scheduling."""

from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Optional


@dataclass
class Appointment:
    """A single appointment record."""

    date: datetime
    duration: float  # minutes
    showed_up: bool
    late_minutes: float = 0.0


@dataclass
class ScheduleConfig:
    """Configuration for schedule analysis."""

    hours_per_day: float = 8.0
    slot_preferences: List[int] = field(default_factory=lambda: [30, 45, 60])
    buffer_time: float = 5.0
    cancellation_policy: str = "24h"
    overbooking_tolerance: float = 0.2


@dataclass
class AnalysisResult:
    """Result of schedule analysis."""

    slot_duration: int
    overbooking_rate: float
    waitlist_trigger: float
    utilization: float
    balking_estimate: float
    throughput: float
