"""Terminal menu for the drone dock location optimization (PuLP + HiGHS).

Run from the project root:  python main.py
Maps are written to output/ and charts to output/figures/.
"""
from pathlib import Path

from src.docks_and_incidents import (
    create_docks_and_incidents,
    filter_priority_area,
    peak_day_incidents,
)
from src.scenarios import compare_free_vs_priority, run_percentage_range, run_scenario
from visualizations.map_incidents_and_docks import create_map

PROJECT_ROOT = Path(__file__).resolve().parent
DOCKS_FILE = PROJECT_ROOT / "output" / "docks_JCPS_MetroSafe.xlsx"
INCIDENTS_FILE = PROJECT_ROOT / "output" / "clean_and_geocoded_LMPD_data_2025.xlsx"
PRIORITY_DOCKS_FILE = PROJECT_ROOT / "data" / "priority_docks.xlsx"


class State:
    docks = None
    all_incidents = None
    peak_incidents = None
    priority_dock_names = None


state = State()


# ---------- input helpers ----------

def ask(prompt, cast=str, default=None):
    suffix = f" [{default}]" if default is not None else ""
    while True:
        raw = input(f"{prompt}{suffix}: ").strip()
        if not raw and default is not None:
            return default
        try:
            return cast(raw)
        except ValueError:
            print("  Invalid value, try again.")


def ask_yes_no(prompt, default=False):
    default_label = "y" if default else "n"
    while True:
        raw = input(f"{prompt} (y/n) [{default_label}]: ").strip().lower()
        if not raw:
            return default
        if raw in ("y", "yes", "s", "si"):
            return True
        if raw in ("n", "no"):
            return False
        print("  Answer y or n.")


def ask_path(prompt, default):
    path = Path(ask(prompt, str, str(default.relative_to(PROJECT_ROOT))))
    return path if path.is_absolute() else PROJECT_ROOT / path


# ---------- menu actions ----------

def load_data():
    docks_file = ask_path("Docks file", DOCKS_FILE)
    incidents_file = ask_path("Incidents file", INCIDENTS_FILE)
    priority_file = ask_path("Priority docks file (optional, blank = default)", PRIORITY_DOCKS_FILE)
    for required in (docks_file, incidents_file):
        if not required.exists():
            print(f"File not found: {required}")
            return
    if not priority_file.exists():
        print(f"Priority docks file not found ({priority_file}); continuing without priority docks.")
        priority_file = None

    docks, all_incidents, peak_incidents, priority_names = create_docks_and_incidents(
        str(docks_file), str(incidents_file), str(priority_file) if priority_file else None
    )
    state.docks = docks
    state.all_incidents = all_incidents
    state.peak_incidents = peak_incidents
    state.priority_dock_names = priority_names


def require_data():
    if state.docks is None:
        print("Load the docks and incidents first (option 1).")
        return False
    return True


def choose_area():
    """Return (docks, incidents, area_bounds) for the area and day filter the user picks."""
    use_priority_area = False
    if state.priority_dock_names:
        use_priority_area = ask_yes_no("Restrict to the area around the priority docks?")
    peak_only = ask_yes_no("Use only the busiest day (peak day) incidents?", default=True)

    if use_priority_area:
        docks, area_incidents, bounds = filter_priority_area(
            state.docks, state.all_incidents, state.priority_dock_names
        )
        incidents = peak_day_incidents(area_incidents) if peak_only else area_incidents
    else:
        docks, bounds = state.docks, None
        incidents = state.peak_incidents if peak_only else state.all_incidents

    print(f"Area: {len(docks)} docks, {len(incidents)} incidents")
    if not incidents:
        raise ValueError("No incidents available for the selected area and day filter.")
    return docks, incidents, bounds


def ask_drone_params():
    return {
        "drone_coverage_capacity": ask("Incidents a drone can cover per day", int, 10),
        "drone_speed_mph": ask("Drone speed (mph)", float, 35.8),
        "response_time_minutes": ask("Target response time (minutes)", float, 2.0),
        "budget": ask("Budget (number of docks to open)", int, 8),
    }


def ask_priority_first():
    if not state.priority_dock_names:
        return False
    return ask_yes_no("Open priority docks first?")


def map_area():
    docks, incidents, bounds = choose_area()
    covered = [incident for incident in incidents if incident.covered_by(docks)]
    print(f"Incidents within reach of at least one dock: {len(covered)}")
    create_map(
        state.priority_dock_names,
        docks,
        incidents,
        "docks_and_incidents_map",
        covered,
        **(bounds or {}),
    )


def optimize():
    docks, incidents, bounds = choose_area()
    params = ask_drone_params()
    params["percentage_to_cover"] = ask("Max % of incidents to cover", float, 100.0)
    params["open_priority_docks_first"] = ask_priority_first()

    if ask_yes_no("Iterate until all incidents are covered?"):
        params["increase_budget"] = ask_yes_no("  Increase budget each step?", default=True)
        if params["increase_budget"]:
            params["budget_step"] = ask("  Budget step", int, 1)
        params["increase_response_time"] = ask_yes_no("  Increase response time each step?")
        if params["increase_response_time"]:
            params["response_time_step_minutes"] = ask("  Response time step (minutes)", float, 1.0)

    run_scenario(
        docks,
        incidents,
        priority_dock_names=state.priority_dock_names,
        area_bounds=bounds,
        **params,
    )


def percentage_range():
    docks, incidents, bounds = choose_area()
    params = ask_drone_params()
    params["open_priority_docks_first"] = ask_priority_first()
    run_percentage_range(
        docks,
        incidents,
        start=ask("Start %", float, 50.0),
        end=ask("End %", float, 100.0),
        step=ask("Step %", float, 10.0),
        priority_dock_names=state.priority_dock_names,
        area_bounds=bounds,
        **params,
    )


def compare_scenarios():
    if not state.priority_dock_names:
        print("A priority docks file is required to compare scenarios.")
        return
    docks, incidents, bounds = choose_area()
    params = ask_drone_params()
    by_response_time = ask_yes_no("Sweep response time instead of budget?")
    if by_response_time:
        params["increase_response_time"] = True
        params["response_time_step_minutes"] = ask("Response time step (minutes)", float, 1.0)
    else:
        params["increase_budget"] = True
        params["budget_step"] = ask("Budget step", int, 1)

    compare_free_vs_priority(
        docks,
        incidents,
        chart_mode="response_time" if by_response_time else "budget",
        priority_dock_names=state.priority_dock_names,
        area_bounds=bounds,
        **params,
    )


ACTIONS = {
    "2": map_area,
    "3": optimize,
    "4": percentage_range,
    "5": compare_scenarios,
}


def menu():
    while True:
        print("\n                    Menu")
        print("---------------------------------------------------")
        print("1. Load docks and incidents")
        print("2. Map docks and incidents")
        print("******** Optimization (maximize incidents covered) ********")
        print("3. Run optimization (single run or iterative)")
        print("4. Sweep coverage percentage range")
        print("5. Compare: open docks freely vs priority docks first")
        print("6. Exit")
        print("---------------------------------------------------")
        choice = input("\nEnter your choice: ").strip()

        try:
            if choice == "1":
                load_data()
            elif choice in ACTIONS:
                if require_data():
                    ACTIONS[choice]()
            elif choice == "6":
                break
            else:
                print("Invalid choice")
        except (ValueError, RuntimeError, FileNotFoundError) as error:
            print(f"Error: {error}")


if __name__ == "__main__":
    menu()
