# Queue — Queueing Theory for Appointment Scheduling

A Textual TUI that applies queueing theory to optimize appointment schedules for solo service providers and small teams.

## Features

- **Optimal slot duration** recommendation based on historical data
- **Overbooking rate** derived from no-show statistics
- **Utilization dashboard** with color-coded danger zones
- **Balking estimate** showing hidden revenue loss
- **Scenario simulator** to test schedule changes risk-free

## Install

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

## Usage

Launch the TUI:

```bash
python -m queueussy
# or
queue
```

Navigate between tabs:
- **Input** — enter historical durations, no-show rate, and constraints
- **Dashboard** — view utilization, recommended slot duration, overbooking rate, and more
- **Simulator** — run discrete-event simulations to compare schedule scenarios

## Tests

```bash
pytest tests/ -q
```

## Project Structure

- `src/queueussy/engine.py` — queueing theory calculations
- `src/queueussy/data.py` — data models
- `src/queueussy/app.py` — Textual TUI
- `tests/` — pytest suite
