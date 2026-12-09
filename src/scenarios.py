"""Optimization scenarios for the terminal workflow.

Wraps MaximizeIncidentsCovered with the scenario logic originally built for the
web interface: single runs, iterative budget / response-time sweeps, coverage
percentage ranges, and two-scenario comparisons. Every run writes its maps to
output/ and its charts to output/figures/.
"""
from __future__ import annotations

from src.docks_and_incidents import clone_docks
from src.optimization_model import MaximizeIncidentsCovered
from visualizations.charts_optimization_results import (
    chart_compare_two_scenarios,
    chart_dock_efficiency_vs_docks,
    chart_incidents_covered_vs_k,
    chart_incidents_covered_vs_percentage,
)
from visualizations.map_incidents_and_docks import create_map

MAX_ITERATIONS = 20


def priority_docks_in(docks, priority_dock_names):
    if not priority_dock_names:
        return []
    return [dock for dock in docks if dock.name in priority_dock_names]


def _optimize(docks, incidents, budget, priority_docks, percentage_to_cover):
    return MaximizeIncidentsCovered(
        docks=docks,
        incidents=incidents,
        budget=budget,
        priority_docks=priority_docks,
        percentage_incidents_to_cover=percentage_to_cover,
    ).run()


def _save_map(results, incidents, map_name, priority_dock_names, area_bounds):
    create_map(
        priority_dock_names,
        results["selected_docks"],
        incidents,
        map_name,
        results["incidents_covered"],
        results["dock_assignments"],
        **(area_bounds or {}),
    )


def print_result(result, label=None):
    header = f"[{label}] " if label else ""
    response_minutes = (
        f"{result['response_time'] * 60:.1f} min" if result.get("response_time") else "n/a"
    )
    print(
        f"{header}budget={result['k']}  docks opened={result['amount_selected_docks']}  "
        f"incidents covered={result['amount_incidents_covered']} "
        f"({result['coverage_rate'] * 100:.2f}%)  response time={response_minutes}"
    )


def run_scenario(
    docks,
    incidents,
    *,
    priority_dock_names=None,
    area_bounds=None,
    drone_coverage_capacity=10,
    drone_speed_mph=35.8,
    response_time_minutes=2.0,
    budget=8,
    open_priority_docks_first=False,
    percentage_to_cover=100.0,
    increase_budget=False,
    budget_step=1,
    increase_response_time=False,
    response_time_step_minutes=1.0,
    make_outputs=True,
):
    """Run one optimization, optionally iterating budget and/or response time.

    Iterations continue until every incident is covered, MAX_ITERATIONS is
    reached, or (budget-only sweeps) coverage stops improving.
    Returns the list of results, one per step.
    """
    response_time_hours = response_time_minutes / 60
    working_docks = clone_docks(
        docks,
        response_time=response_time_hours,
        drone_speed=drone_speed_mph,
        drone_coverage_capacity=drone_coverage_capacity,
    )
    priority_docks = None
    if open_priority_docks_first:
        priority_docks = priority_docks_in(working_docks, priority_dock_names)
        if not priority_docks:
            raise ValueError("No priority docks found in the loaded docks dataset.")

    prefix = "priority_docks" if open_priority_docks_first else "optimized"
    current_budget = budget

    results = _optimize(working_docks, incidents, current_budget, priority_docks, percentage_to_cover)
    if results is None:
        raise RuntimeError("Optimization did not produce a feasible result.")
    print_result(results, "step 1")
    if make_outputs:
        _save_map(results, incidents, f"{prefix}_map_{current_budget}_docks", priority_dock_names, area_bounds)
    results_list = [results]

    if not (increase_budget or increase_response_time):
        return results_list

    covered = results["amount_incidents_covered"]
    for step in range(2, MAX_ITERATIONS + 2):
        if covered >= len(incidents):
            break
        if increase_response_time:
            response_time_hours += response_time_step_minutes / 60
            working_docks = clone_docks(
                docks,
                response_time=response_time_hours,
                drone_speed=drone_speed_mph,
                drone_coverage_capacity=drone_coverage_capacity,
            )
            if priority_docks is not None:
                priority_docks = priority_docks_in(working_docks, priority_dock_names)
        if increase_budget:
            current_budget += budget_step

        next_results = _optimize(
            working_docks, incidents, current_budget, priority_docks, percentage_to_cover
        )
        if next_results is None:
            break
        print_result(next_results, f"step {step}")

        if make_outputs:
            if increase_response_time:
                map_name = f"{prefix}_rt{round(response_time_hours * 60)}m_k{current_budget}"
            else:
                map_name = f"{prefix}_step_{current_budget}"
            _save_map(next_results, incidents, map_name, priority_dock_names, area_bounds)
        results_list.append(next_results)

        # Response-time sweeps keep going on a plateau; budget-only sweeps stop.
        if next_results["amount_incidents_covered"] == covered and not increase_response_time:
            break
        covered = next_results["amount_incidents_covered"]

    if make_outputs:
        chart = chart_incidents_covered_vs_k(results_list, scenario_name=f"{prefix}_iterative")
        print(f"Chart saved: {chart}")
    return results_list


def run_percentage_range(
    docks,
    incidents,
    *,
    start,
    end,
    step,
    priority_dock_names=None,
    area_bounds=None,
    drone_coverage_capacity=10,
    drone_speed_mph=35.8,
    response_time_minutes=2.0,
    budget=8,
    open_priority_docks_first=False,
):
    """Solve once per target coverage percentage in [start, end]."""
    if step <= 0:
        raise ValueError("Step must be greater than 0.")
    working_docks = clone_docks(
        docks,
        response_time=response_time_minutes / 60,
        drone_speed=drone_speed_mph,
        drone_coverage_capacity=drone_coverage_capacity,
    )
    priority_docks = None
    if open_priority_docks_first:
        priority_docks = priority_docks_in(working_docks, priority_dock_names)
        if not priority_docks:
            raise ValueError("No priority docks found in the loaded docks dataset.")
    prefix = "priority_docks" if open_priority_docks_first else "optimized"

    percentages = []
    current = start
    while current <= end + 1e-9:
        percentages.append(round(current, 6))
        current += step

    results_list = []
    for target in percentages:
        result = _optimize(working_docks, incidents, budget, priority_docks, target)
        if result is None:
            raise RuntimeError(f"Optimization did not produce a feasible result for {target:g}%.")
        result = {**result, "target_percentage": target}
        print_result(result, f"target {target:g}%")
        label = str(int(target)) if float(target).is_integer() else str(target)
        _save_map(result, incidents, f"{prefix}_pct{label}", priority_dock_names, area_bounds)
        results_list.append(result)

    scenario = f"{prefix}_range"
    print(f"Chart saved: {chart_incidents_covered_vs_percentage(results_list, scenario_name=scenario)}")
    print(
        "Chart saved: "
        f"{chart_dock_efficiency_vs_docks(results_list, total_incidents=len(incidents), scenario_name=scenario)}"
    )
    return results_list


def compare_free_vs_priority(docks, incidents, *, chart_mode, **scenario_kwargs):
    """Run the same sweep opening docks freely and opening priority docks first."""
    print("\n--- Scenario 1: open docks freely ---")
    free = run_scenario(docks, incidents, open_priority_docks_first=False, make_outputs=False, **scenario_kwargs)
    print("\n--- Scenario 2: open priority docks first ---")
    priority = run_scenario(docks, incidents, open_priority_docks_first=True, make_outputs=False, **scenario_kwargs)

    steps_a = [_chart_step(r) for r in free]
    steps_b = [_chart_step(r) for r in priority]
    chart = chart_compare_two_scenarios(
        steps_a,
        steps_b,
        label_a="Open docks freely",
        label_b="Open priority docks first",
        scenario_a="maximize_coverage",
        scenario_b="priority_docks",
        chart_mode=chart_mode,
    )
    print(f"Chart saved: {chart}")
    return free, priority


def _chart_step(result):
    """Shape a result the way chart_compare_two_scenarios expects (as the web API did)."""
    step = {
        "k": result["k"],
        "amount_incidents_covered": result["amount_incidents_covered"],
        "coverage_rate": round(result["coverage_rate"] * 100, 2),
        "amount_selected_docks": result["amount_selected_docks"],
        "selected_docks": [d.name for d in result["selected_docks"]],
    }
    if result.get("response_time") is not None:
        step["response_time_minutes"] = round(result["response_time"] * 60, 2)
    return step
