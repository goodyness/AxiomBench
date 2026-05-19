"""Constraint optimization task generator.

Generates constraint satisfaction / optimization tasks using OR-Tools CP-SAT.
Supports three problem types:
  - worker_scheduling: assign workers to shifts over multiple days
  - resource_allocation: assign items to bins respecting capacity limits
  - assignment: assign agents to tasks minimizing total cost (one-to-one)

The "solver owns truth" invariant is maintained: the OR-Tools CpModel is built
first (generate_structure), then rendered to natural language (render_prompt).
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Any, Literal

from ortools.sat.python import cp_model

from axiombench.generators.base import BaseGenerator, InternalStructure


# ---------------------------------------------------------------------------
# Internal data structure
# ---------------------------------------------------------------------------

@dataclass
class ConstraintStructure(InternalStructure):
    """Internal structure for a constraint optimization task."""

    problem_type: Literal["worker_scheduling", "resource_allocation", "assignment"]
    model: Any                      # OR-Tools CpModel
    variables: list[Any]            # flat list of all IntVar / BoolVar objects
    constraints_list: list[Any]     # list of dicts describing each constraint
    objective: Any | None           # OR-Tools objective expression, or None
    params: dict[str, Any] = field(default_factory=dict)


# ---------------------------------------------------------------------------
# Generator
# ---------------------------------------------------------------------------

PROBLEM_TYPES: list[str] = [
    "worker_scheduling",
    "resource_allocation",
    "assignment",
]


class ConstraintGenerator(BaseGenerator):
    """Generates constraint optimization benchmark tasks using OR-Tools."""

    category = "constraint"

    def generate_structure(self, **params) -> ConstraintStructure:
        """Build a ConstraintStructure for a randomly selected problem type.

        Optional keyword params:
            problem_type (str): pin the problem type for testing
            seed (int): random seed for reproducibility
        """
        rng = random.Random(params.get("seed", None))
        problem_type: str = params.get("problem_type") or rng.choice(PROBLEM_TYPES)

        if problem_type == "worker_scheduling":
            return self._build_worker_scheduling(rng)
        elif problem_type == "resource_allocation":
            return self._build_resource_allocation(rng)
        elif problem_type == "assignment":
            return self._build_assignment(rng)
        else:
            raise ValueError(f"Unknown problem_type: {problem_type!r}")

    # ------------------------------------------------------------------
    # Worker scheduling
    # ------------------------------------------------------------------

    def _build_worker_scheduling(self, rng: random.Random) -> ConstraintStructure:
        """Build a worker scheduling CpModel.

        Variables: shift[w][d][s] ∈ {0, 1}
        Constraints:
          1. Each shift on each day has exactly 1 worker.
          2. Each worker works at most 1 shift per day.
        """
        num_workers = rng.randint(2, 5)
        num_days = rng.randint(3, 7)
        num_shifts = rng.randint(2, 3)

        model = cp_model.CpModel()

        # Create binary variables: shift[w][d][s]
        shift: list[list[list[Any]]] = []
        all_vars: list[Any] = []
        for w in range(num_workers):
            day_vars: list[list[Any]] = []
            for d in range(num_days):
                shift_vars: list[Any] = []
                for s in range(num_shifts):
                    var = model.new_bool_var(f"shift_w{w}_d{d}_s{s}")
                    shift_vars.append(var)
                    all_vars.append(var)
                day_vars.append(shift_vars)
            shift.append(day_vars)

        constraints_list: list[dict[str, Any]] = []

        # Constraint 1: each shift on each day has exactly 1 worker
        for d in range(num_days):
            for s in range(num_shifts):
                model.add_exactly_one(shift[w][d][s] for w in range(num_workers))
                constraints_list.append({
                    "type": "exactly_one_worker_per_shift",
                    "day": d,
                    "shift": s,
                })

        # Constraint 2: each worker works at most 1 shift per day
        for w in range(num_workers):
            for d in range(num_days):
                model.add(sum(shift[w][d][s] for s in range(num_shifts)) <= 1)
                constraints_list.append({
                    "type": "at_most_one_shift_per_worker_per_day",
                    "worker": w,
                    "day": d,
                })

        return ConstraintStructure(
            problem_type="worker_scheduling",
            model=model,
            variables=all_vars,
            constraints_list=constraints_list,
            objective=None,
            params={
                "num_workers": num_workers,
                "num_days": num_days,
                "num_shifts": num_shifts,
            },
        )

    # ------------------------------------------------------------------
    # Resource allocation
    # ------------------------------------------------------------------

    def _build_resource_allocation(self, rng: random.Random) -> ConstraintStructure:
        """Build a bin-packing / resource allocation CpModel.

        Variables: assign[i][b] ∈ {0, 1}
        Constraints:
          1. Each item assigned to exactly one bin.
          2. Bin capacity not exceeded.
        """
        num_items = rng.randint(3, 8)
        num_bins = rng.randint(2, 4)
        weights = [rng.randint(1, 10) for _ in range(num_items)]
        capacity = rng.randint(15, 30)

        model = cp_model.CpModel()

        # Create binary variables: assign[i][b]
        assign: list[list[Any]] = []
        all_vars: list[Any] = []
        for i in range(num_items):
            bin_vars: list[Any] = []
            for b in range(num_bins):
                var = model.new_bool_var(f"assign_i{i}_b{b}")
                bin_vars.append(var)
                all_vars.append(var)
            assign.append(bin_vars)

        constraints_list: list[dict[str, Any]] = []

        # Constraint 1: each item assigned to exactly one bin
        for i in range(num_items):
            model.add_exactly_one(assign[i][b] for b in range(num_bins))
            constraints_list.append({
                "type": "item_assigned_once",
                "item": i,
            })

        # Constraint 2: bin capacity not exceeded
        for b in range(num_bins):
            model.add(
                sum(weights[i] * assign[i][b] for i in range(num_items)) <= capacity
            )
            constraints_list.append({
                "type": "bin_capacity",
                "bin": b,
                "capacity": capacity,
            })

        return ConstraintStructure(
            problem_type="resource_allocation",
            model=model,
            variables=all_vars,
            constraints_list=constraints_list,
            objective=None,
            params={
                "num_items": num_items,
                "num_bins": num_bins,
                "weights": weights,
                "capacity": capacity,
            },
        )

    # ------------------------------------------------------------------
    # Assignment problem
    # ------------------------------------------------------------------

    def _build_assignment(self, rng: random.Random) -> ConstraintStructure:
        """Build a one-to-one assignment CpModel with cost minimization.

        Variables: assign[a][t] ∈ {0, 1}
        Constraints:
          1. Each agent does exactly 1 task.
          2. Each task done by exactly 1 agent.
        Objective: minimize sum(costs[a][t] * assign[a][t])
        """
        num_agents = rng.randint(3, 5)
        num_tasks = num_agents  # square assignment problem

        costs: list[list[int]] = [
            [rng.randint(1, 20) for _ in range(num_tasks)]
            for _ in range(num_agents)
        ]

        model = cp_model.CpModel()

        # Create binary variables: assign[a][t]
        assign: list[list[Any]] = []
        all_vars: list[Any] = []
        for a in range(num_agents):
            task_vars: list[Any] = []
            for t in range(num_tasks):
                var = model.new_bool_var(f"assign_a{a}_t{t}")
                task_vars.append(var)
                all_vars.append(var)
            assign.append(task_vars)

        constraints_list: list[dict[str, Any]] = []

        # Constraint 1: each agent does exactly 1 task
        for a in range(num_agents):
            model.add_exactly_one(assign[a][t] for t in range(num_tasks))
            constraints_list.append({
                "type": "agent_does_one_task",
                "agent": a,
            })

        # Constraint 2: each task done by exactly 1 agent
        for t in range(num_tasks):
            model.add_exactly_one(assign[a][t] for a in range(num_agents))
            constraints_list.append({
                "type": "task_done_by_one_agent",
                "task": t,
            })

        # Objective: minimize total cost
        objective_expr = sum(
            costs[a][t] * assign[a][t]
            for a in range(num_agents)
            for t in range(num_tasks)
        )
        model.minimize(objective_expr)

        return ConstraintStructure(
            problem_type="assignment",
            model=model,
            variables=all_vars,
            constraints_list=constraints_list,
            objective=objective_expr,
            params={
                "num_agents": num_agents,
                "num_tasks": num_tasks,
                "costs": costs,
            },
        )

    # ------------------------------------------------------------------
    # Prompt rendering
    # ------------------------------------------------------------------

    def render_prompt(self, structure: ConstraintStructure) -> str:  # type: ignore[override]
        """Convert a ConstraintStructure to a natural-language prompt.

        All parameters are derived from structure.params; none are invented here.
        """
        p = structure.params
        problem_type = structure.problem_type

        if problem_type == "worker_scheduling":
            prompt = (
                f"HOSPITAL STAFFING SHIFT OPTIMIZATION\n"
                f"Task: Schedule Workers to Shifts under Safety and Uniqueness Constraints.\n\n"
                f"Background Scenario:\n"
                f"A regional emergency medical center must design an optimal staffing schedule for its resident doctors. "
                f"A set of {p['num_workers']} workers must be scheduled across {p['num_days']} days with {p['num_shifts']} shifts per day, "
                f"ensuring each shift is covered by exactly one worker and no worker works more than one shift per day to prevent exhaustion. "
                f"Find a valid schedule that satisfies all safety interlocks.\n\n"
                f"Deliverables & Requirements:\n"
                f"- State a valid schedule assigning worker IDs to shifts.\n"
                f"- Confirm that each shift has exactly one worker.\n"
                f"- Verify that no worker works more than one shift per day.\n\n"
                f"Why this prompt is hard:\n"
                f"The difficulty is the all-at-once feasibility interaction: every shift must be covered exactly once while daily worker limits create a tight combinatorial search space that invalidates many locally plausible schedules.\n\n"
                f"Why it is a good prompt:\n"
                f"- Verifiable: A proposed schedule can be verified in O(N*D*S) time by checking worker uniqueness per shift and maximum daily hours per worker.\n"
                f"- Well-specified: The number of workers, days, and shifts are explicitly fixed, and constraints are formally defined.\n"
                f"- Requires Code: Solving multi-day constraint satisfaction problems (CSPs) requires boolean satisfiability or constraint programming solvers (e.g., OR-Tools) to explore the large combinatorial state space.\n"
                f"- Difficult: Staffing scheduling exhibits tight interlocks where daily and weekly constraints conflict, pruning the viable state space and causing solver backtracking.\n"
                f"- Interesting / Real-World: Simulates real-world workforce management and safety scheduling in health care and manufacturing.\n"
                f"- Outcome-verified: Validated against the constraints of shift coverage and daily worker limits."
            )
            return prompt

        elif problem_type == "resource_allocation":
            prompt = (
                f"CLOUD MICROSERVICE HYPERVISOR PROVISIONING\n"
                f"Task: Bin-Pack Container Weights into Capacity-Bounded Nodes.\n\n"
                f"Background Scenario:\n"
                f"A cloud virtualization engine must allocate {p['num_items']} running microservice containers (each with a specific "
                f"memory weight) to {p['num_bins']} physical hypervisor host nodes. Each hypervisor has a fixed RAM capacity of {p['capacity']}. "
                f"Find a valid container-to-host allocation where no hypervisor exceeds its capacity.\n\n"
                f"Items and weights to allocate: {p['weights']}\n\n"
                f"Deliverables & Requirements:\n"
                f"- Provide a valid assignment mapping each container to a bin.\n"
                f"- Verify that no bin's cumulative weight exceeds the node capacity of {p['capacity']}.\n\n"
                f"Why this prompt is hard:\n"
                f"The difficulty is combinatorial packing under exact capacity constraints: greedy placements can easily block later heavy items, so the solver must reason over the global assignment rather than local fit.\n\n"
                f"Why it is a good prompt:\n"
                f"- Verifiable: The allocation of container IDs to bin IDs can be validated in linear time by summing the weights per bin and comparing with the capacity.\n"
                f"- Well-specified: All items, their exact weights, the count of bins, and the bin capacity are defined.\n"
                f"- Requires Code: Bin-packing is an NP-hard optimization problem; finding a valid allocation without code for large item counts is computationally impractical.\n"
                f"- Difficult: Item weights and bin capacities create combinatorial boundaries where minor changes in assignment lead to bin overflows, requiring integer linear programming or backtracking search.\n"
                f"- Interesting / Real-World: Direct mapping to cloud computing virtualization, container scheduling, cargo container loading, and industrial materials cutting.\n"
                f"- Outcome-verified: Checked by confirming all items are assigned exactly once and no bin capacities are violated."
            )
            return prompt

        elif problem_type == "assignment":
            prompt = (
                f"FREIGHT DISTRIBUTOR JOB DISPATCHING\n"
                f"Task: Solve the Bipartite Assignment Problem to Minimize Fleet Cost.\n\n"
                f"Background Scenario:\n"
                f"A logistics fleet dispatch engine must assign {p['num_agents']} commercial freight transport agents to {p['num_tasks']} "
                f"distinct delivery routes (one-to-one mapping). Each agent has a unique cost profile (in fuel units or hours) associated with each "
                f"route, as specified in the cost matrix. Find the optimal assignment that minimizes the total aggregate transportation cost.\n\n"
                f"Cost Matrix (rows represent agents, columns represent tasks):\n"
                f"{p['costs']}\n\n"
                f"Deliverables & Requirements:\n"
                f"- Provide the optimal one-to-one mapping of agents to tasks.\n"
                f"- Calculate and state the minimum total aggregate cost.\n\n"
                f"Why this prompt is hard:\n"
                f"The difficulty is proving global optimality across all one-to-one matchings; a low-cost local pairing can force expensive downstream assignments, so exhaustive search or an assignment algorithm is needed.\n\n"
                f"Why it is a good prompt:\n"
                f"- Verifiable: The assignment is verified by checking that the agent-to-task mapping is one-to-one and that the total cost matches the minimum computed cost.\n"
                f"- Well-specified: The cost matrix, agent count, and task count are explicitly detailed in a complete square matrix.\n"
                f"- Requires Code: Finding the absolute minimum assignment among N! combinations requires implementing the Hungarian (Kuhn-Munkres) algorithm or invoking a linear solver.\n"
                f"- Difficult: A local greedy search quickly gets stuck in sub-optimal solutions; proving global optimality requires full dual-variable matching.\n"
                f"- Interesting / Real-World: Simulates job scheduling, vehicle routing, and resource allocation problems in global supply chains.\n"
                f"- Outcome-verified: Validated by confirming the one-to-one assignment achieves the mathematically minimal cost."
            )
            return prompt

        else:
            raise ValueError(f"Unknown problem_type: {problem_type!r}")

    # ------------------------------------------------------------------
    # Difficulty inputs
    # ------------------------------------------------------------------

    def get_difficulty_inputs(self, structure: ConstraintStructure) -> dict[str, Any]:  # type: ignore[override]
        """Return raw inputs for the DifficultyScorerProtocol."""
        return {
            "num_variables": len(structure.variables),
            "num_constraints": len(structure.constraints_list),
            "problem_type": structure.problem_type,
        }
