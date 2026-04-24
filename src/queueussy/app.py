"""Textual TUI for Queue appointment scheduling optimizer."""

from datetime import datetime, timezone
from typing import Optional

from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.screen import Screen
from textual.widgets import (
    Button,
    DataTable,
    Footer,
    Header,
    Input,
    Label,
    ProgressBar,
    Static,
    TabbedContent,
    TabPane,
)

from queueussy.data import AnalysisResult, Appointment, ScheduleConfig
from queueussy.engine import (
    arrival_rate,
    balking_estimate,
    littles_law,
    optimal_slot_duration,
    recommended_overbooking,
    service_rate,
    simulate_scenario,
    utilization,
    waitlist_trigger,
)


class InputScreen(Screen):
    """Screen for entering historical data and constraints."""

    BINDINGS = [Binding("ctrl+d", "switch_tab('dashboard')", "Dashboard")]

    def compose(self) -> ComposeResult:
        yield Header()
        with Vertical(id="input-container"):
            yield Static("Historical Data Input", classes="title")
            yield Static("Enter durations (comma-separated minutes):", classes="label")
            yield Input(
                placeholder="e.g. 30,45,60,30,60",
                id="durations-input",
            )
            yield Static("Enter no-show rate (0.0-1.0):", classes="label")
            yield Input(placeholder="e.g. 0.15", id="no-show-input")
            yield Static("Cost of empty slot:", classes="label")
            yield Input(placeholder="e.g. 1.0", id="cost-empty-input")
            yield Static("Cost of double-booking:", classes="label")
            yield Input(placeholder="e.g. 2.0", id="cost-double-input")
            yield Static("Hours per day:", classes="label")
            yield Input(placeholder="e.g. 8", id="hours-input")
            yield Static("Servers (staff):", classes="label")
            yield Input(placeholder="e.g. 1", id="servers-input")
            yield Static("Capacity (appointments per day):", classes="label")
            yield Input(placeholder="e.g. 10", id="capacity-input")
            yield Button("Analyze", id="analyze-btn", variant="primary")
            yield Static(id="input-status")
        yield Footer()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "analyze-btn":
            self._run_analysis()

    def _run_analysis(self) -> None:
        try:
            durations_str = self.query_one("#durations-input", Input).value
            durations = [float(x.strip()) for x in durations_str.split(",") if x.strip()]
            no_show = float(self.query_one("#no-show-input", Input).value or "0.15")
            cost_empty = float(self.query_one("#cost-empty-input", Input).value or "1.0")
            cost_double = float(self.query_one("#cost-double-input", Input).value or "2.0")
            hours = float(self.query_one("#hours-input", Input).value or "8")
            servers = int(self.query_one("#servers-input", Input).value or "1")
            capacity = float(self.query_one("#capacity-input", Input).value or "10")

            # Build fake appointments for arrival rate (one per duration)
            now = datetime.now(timezone.utc)
            appointments = [
                Appointment(
                    date=now.replace(hour=i % 24),
                    duration=d,
                    showed_up=True,
                    late_minutes=0.0,
                )
                for i, d in enumerate(durations)
            ]

            arr = arrival_rate(appointments)
            svc = service_rate(durations)
            util = utilization(arr, svc)
            slot = optimal_slot_duration(durations, no_show, cost_empty, cost_double)
            overbook = recommended_overbooking(no_show, 0.3)
            waitlist = waitlist_trigger(arr, svc, servers)
            balk = balking_estimate(arr, svc, capacity)
            throughput = svc * hours * servers

            result = AnalysisResult(
                slot_duration=slot,
                overbooking_rate=overbook,
                waitlist_trigger=waitlist,
                utilization=util,
                balking_estimate=balk,
                throughput=throughput,
            )

            # Store in app state
            self.app.analysis_result = result
            self.app.analysis_inputs = {
                "arrival_rate": arr,
                "service_rate": svc,
                "servers": servers,
                "durations": durations,
                "no_show": no_show,
                "cost_empty": cost_empty,
                "cost_double": cost_double,
                "slot": slot,
            }

            status = self.query_one("#input-status", Static)
            status.update("Analysis complete! Switch to Dashboard or Simulator.")
        except Exception as exc:
            self.query_one("#input-status", Static).update(f"Error: {exc}")


class DashboardScreen(Screen):
    """Screen showing utilization gauge and key metrics."""

    BINDINGS = [Binding("ctrl+s", "switch_tab('simulator')", "Simulator")]

    def compose(self) -> ComposeResult:
        yield Header()
        with Vertical(id="dashboard-container"):
            yield Static("Dashboard", classes="title")
            with Horizontal(id="metrics-row"):
                with Vertical(classes="metric-card"):
                    yield Static("Utilization", classes="metric-title")
                    yield ProgressBar(total=100, id="utilization-bar")
                    yield Static(id="utilization-text")
                with Vertical(classes="metric-card"):
                    yield Static("Slot Duration", classes="metric-title")
                    yield Static(id="slot-duration-text")
                with Vertical(classes="metric-card"):
                    yield Static("Overbooking Rate", classes="metric-title")
                    yield Static(id="overbooking-text")
                with Vertical(classes="metric-card"):
                    yield Static("Waitlist Trigger", classes="metric-title")
                    yield Static(id="waitlist-text")
            with Horizontal(id="secondary-row"):
                with Vertical(classes="metric-card"):
                    yield Static("Balking Estimate", classes="metric-title")
                    yield Static(id="balking-text")
                with Vertical(classes="metric-card"):
                    yield Static("Throughput", classes="metric-title")
                    yield Static(id="throughput-text")
            yield Static(id="dashboard-status")
        yield Footer()

    def on_mount(self) -> None:
        self._refresh_dashboard()

    def _refresh_dashboard(self) -> None:
        result: Optional[AnalysisResult] = getattr(self.app, "analysis_result", None)
        if result is None:
            self.query_one("#dashboard-status", Static).update(
                "No analysis yet. Go to Input screen first."
            )
            return

        bar = self.query_one("#utilization-bar", ProgressBar)
        bar.progress = int(result.utilization * 100)

        util_text = self.query_one("#utilization-text", Static)
        util_text.update(f"{result.utilization:.1%}")
        if result.utilization > 0.8:
            util_text.add_class("danger")
        elif result.utilization > 0.6:
            util_text.add_class("warning")
        else:
            util_text.add_class("good")

        self.query_one("#slot-duration-text", Static).update(
            f"{result.slot_duration} min"
        )
        self.query_one("#overbooking-text", Static).update(
            f"{result.overbooking_rate:.1%}"
        )
        self.query_one("#waitlist-text", Static).update(
            f"{result.waitlist_trigger:.1%}"
        )
        self.query_one("#balking-text", Static).update(
            f"{result.balking_estimate:.1f} clients/week"
        )
        self.query_one("#throughput-text", Static).update(
            f"{result.throughput:.1f} appts/day"
        )
        self.query_one("#dashboard-status", Static).update("")


class SimulatorScreen(Screen):
    """Screen for running scenario simulations."""

    BINDINGS = [Binding("ctrl+i", "switch_tab('input')", "Input")]

    def compose(self) -> ComposeResult:
        yield Header()
        with Vertical(id="simulator-container"):
            yield Static("Scenario Simulator", classes="title")
            with Horizontal(id="sim-controls"):
                yield Button("Run Baseline", id="run-baseline", variant="primary")
                yield Button("Run 45-min Slots", id="run-45")
                yield Button("Run 60-min Slots", id="run-60")
            yield Static("Results:", classes="label")
            yield DataTable(id="sim-results")
            yield Static(id="sim-status")
        yield Footer()

    def on_mount(self) -> None:
        table = self.query_one("#sim-results", DataTable)
        table.add_columns(
            "Scenario",
            "Revenue",
            "Utilization",
            "No-Shows",
            "Double-Bookings",
        )

    def on_button_pressed(self, event: Button.Pressed) -> None:
        inputs = getattr(self.app, "analysis_inputs", None)
        if inputs is None:
            self.query_one("#sim-status", Static).update(
                "No inputs. Run analysis on Input screen first."
            )
            return

        slot = inputs.get("slot", 60)
        if event.button.id == "run-45":
            slot = 45
        elif event.button.id == "run-60":
            slot = 60

        arr = inputs.get("arrival_rate", 0.0)
        svc = inputs.get("service_rate", 0.0)
        no_show = inputs.get("no_show", 0.15)
        overbook = inputs.get("overbooking_rate", 0.0)

        result = simulate_scenario(
            arrival_rate=arr,
            service_rate=svc,
            slot_duration=slot,
            overbooking_rate=overbook,
            no_show_rate=no_show,
            weeks=4,
            runs=200,
        )

        table = self.query_one("#sim-results", DataTable)
        label = {
            "run-baseline": "Baseline",
            "run-45": "45-min slots",
            "run-60": "60-min slots",
        }.get(event.button.id, "Custom")
        table.add_row(
            label,
            f"{result['avg_revenue']:.1%}",
            f"{result['avg_utilization']:.1%}",
            f"{result['avg_no_shows']:.1%}",
            f"{result['avg_double_bookings']:.1%}",
        )
        self.query_one("#sim-status", Static).update(f"Ran {label} scenario.")


class QueueApp(App):
    """Main TUI application for Queue."""

    CSS = """
    Screen { align: center middle; }
    #input-container, #dashboard-container, #simulator-container {
        width: 100%;
        height: 100%;
        padding: 1 2;
    }
    .title {
        text-style: bold;
        color: $accent;
        height: auto;
    }
    .label {
        height: auto;
        margin-top: 1;
    }
    Input {
        width: 60;
    }
    #metrics-row, #secondary-row {
        height: auto;
        margin-top: 1;
    }
    .metric-card {
        width: 1fr;
        height: auto;
        border: solid $primary;
        padding: 1;
        margin: 0 1;
    }
    .metric-title {
        text-style: bold;
        height: auto;
    }
    .danger { color: $error; }
    .warning { color: $warning; }
    .good { color: $success; }
    """

    BINDINGS = [
        Binding("ctrl+q", "quit", "Quit"),
        Binding("1", "switch_tab('input')", "Input"),
        Binding("2", "switch_tab('dashboard')", "Dashboard"),
        Binding("3", "switch_tab('simulator')", "Simulator"),
    ]

    def __init__(self) -> None:
        super().__init__()
        self.analysis_result: Optional[AnalysisResult] = None
        self.analysis_inputs: Optional[dict] = None

    def compose(self) -> ComposeResult:
        yield Header()
        with TabbedContent(initial="input"):
            with TabPane("Input", id="input"):
                yield InputScreen()
            with TabPane("Dashboard", id="dashboard"):
                yield DashboardScreen()
            with TabPane("Simulator", id="simulator"):
                yield SimulatorScreen()
        yield Footer()

    def action_switch_tab(self, tab: str) -> None:
        try:
            self.query_one(TabbedContent).active = tab
        except Exception:
            pass

    def on_tabbed_content_tab_activated(self, event) -> None:
        if event.tab.id == "dashboard":
            screen = self.query_one(DashboardScreen)
            screen._refresh_dashboard()


def main():
    app = QueueApp()
    app.run()


if __name__ == "__main__":
    main()
