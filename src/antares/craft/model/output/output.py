# Copyright (c) 2024-2026, RTE (https://www.rte-france.com)
#
# See AUTHORS.txt
#
# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at http://mozilla.org/MPL/2.0/.
#
# SPDX-License-Identifier: MPL-2.0
#
# This file is part of the Antares project.
from abc import abstractmethod
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING

from antares.craft.service.base_services import BaseOutputService

if TYPE_CHECKING:
    from antares.craft.model.output.antares_output import AntaresOutput
    from antares.craft.model.output.gems.gems_output import GemsOutput


@dataclass(frozen=True)
class XpansionOutputAntares:
    """Output of Xpansion investment module.

    Attributes:
        version: The version of the module used in the simulation.
    """

    version: str


@dataclass(frozen=True)
class XpansionOutputOptions:
    """Options of Xpansion output.

    Attributes:
        log_level: Solver's log severity in {0, 1, 2}.
        master_name: Name of the master problem file (automatically generated).
        problem_format:
            - MPS: Problems in MPS text format.
            - OPTIMIZED: Problems in binary SVF format.
        solver_name: Solver used for the resolution of the optimization problem.
    """

    log_level: int
    master_name: str
    problem_format: str
    solver_name: str


@dataclass(frozen=True)
class XpansionOutputIteration:
    r"""Xpansion output for a given iteration.

    Attributes:
        best_ub: Best upper bound on the optimal cost.
        cumulative_number_of_subproblem_resolutions: Cumulative number of subproblems solved from the beginning of the Benders algorithm.
        investment_cost: Investment cost of the solution at the current iteration.
        lb: Lower bound on the optimal cost: this is the solution of the master problem as it is a relaxation of the investment problem.
        master_duration: Duration of the master problem resolution.
        operational_cost: Expectation of the yearly operational cost over all MC years of the linear relaxation of an Antares simulation for the system with the current iteration investment level.
        optimality_gap: Absolute gap between the lb and the best_ub (`(best_ub - lb)`).
        overall_cost: Sum of `investment cost` and `operational_cost`.
        relative_gap: At each iteration, the algorithm computes upper and lower bounds on the optimal cost.
            The algorithm stops as soon as the quantity `(best_ub - lb) / max(|best_ub|, |lb|)`
            falls below relative_gap. For a relative gap $\alpha$, the cost of the solution returned by the algorithm satisfies:
            $$\frac{{\scriptstyle\texttt{xpansion solution cost}} - {\scriptstyle\texttt{optimal cost}}}{{\scriptstyle\texttt{optimal cost}}} < \alpha$$.
        subproblem_duration: Wall time for the resolution of all weekly Antares subproblems at the current iteration.
        ub: Overall cost of the solution of the current iteration. This may be greater than `best_ub` if a previous iteration led to a better solution.
    """

    best_ub: float
    cumulative_number_of_subproblem_resolutions: int
    investment_cost: float
    lb: float
    master_duration: float
    operational_cost: float
    optimality_gap: float
    overall_cost: float
    relative_gap: float
    subproblem_duration: float
    ub: float


@dataclass(frozen=True)
class XpansionOutputSolution:
    r"""Xpansion output solution.

    Attributes:
        investment_cost: Optimal investment cost found by the algorithm.
        iteration: Corresponding iteration for the best solution.
        operational_cost: Expectation of the yearly operational cost over all MC years of the linear relaxation of an Antares simulation for the system with the best investment.
        optimality_gap: Absolute gap between the lb and the best_ub (`(best_ub - lb)`).
        overall_cost: Sum of investment cost and `operational_cost`.
        problem_status: Problem status.
        relative_gap: At each iteration, the algorithm computes upper and lower bounds on the optimal cost.
            The algorithm stops as soon as the quantity `(best_ub - lb) / max(|best_ub|, |lb|)`
            falls below relative_gap. For a relative gap $\alpha$, the cost of the solution returned by the algorithm satisfies:
            $$\frac{{\scriptstyle\texttt{xpansion solution cost}} - {\scriptstyle\texttt{optimal cost}}}{{\scriptstyle\texttt{optimal cost}}} < \alpha$$.
        stopping_criterion: Stopping criterion for the optimization problem.
    """

    investment_cost: float
    iteration: int
    operational_cost: float
    optimality_gap: float
    overall_cost: float
    problem_status: str
    relative_gap: float
    stopping_criterion: str


@dataclass(frozen=True)
class XpansionOutputCandidateInvest:
    """Xpansion output candidate investment.

    Attributes:
        invest: Amount of investment for a given candidate.
    """

    invest: float


@dataclass(frozen=True)
class XpansionOutputCandidate:
    """Xpansion output candidate.

    Attributes:
        solution: Invested capacity at the end of the algorithm.
        max: Maximum possible investment (in MW).
        min: Minimum possible investment (in MW).
        iterations: List of the output candidate investment for each iteration.
    """

    solution: float
    max: float
    min: float
    iterations: list[XpansionOutputCandidateInvest]


@dataclass(frozen=True)
class XpansionResult:
    """Xpansion results.

    Attributes:
        antares: Antares version information.
        antares_xpansion: Antares-Xpansion version information.
        begin: Timestamp of the start of the problem resolution.
        end: Timestamp of the end of the problem resolution.
        iterations: Dictionary of all Benders iteration outputs.
        nb_weeks: Number of subproblems (= number of MC years × number of weeks solved per year).
        options: Options for Xpansion module.
        run_duration: Duration of the problem resolution.
        solution: Final optimal solution.
        candidates: Dictionary of all candidates.
    """

    antares: XpansionOutputAntares
    antares_xpansion: XpansionOutputAntares
    begin: datetime
    end: datetime
    iterations: dict[int, XpansionOutputIteration]
    nb_weeks: int
    options: XpansionOutputOptions
    run_duration: float
    solution: XpansionOutputSolution
    candidates: dict[str, XpansionOutputCandidate]


@dataclass(frozen=True)
class XpansionOutputCandidateSensitivity:
    """Xpansion output candidate sensitivity study.

    Attributes:
        lb: Minimum possible invested capacity.
        ub: Maximum possible invested capacity.
        solution_max: Maximum invested capacity in a near-optimal solution.
        solution_min: Minimum invested capacity in a near-optimal solution.
    """

    lb: float
    ub: float
    solution_max: XpansionOutputCandidateInvest
    solution_min: XpansionOutputCandidateInvest


@dataclass(frozen=True)
class XpansionOutputSensitivitySolution:
    """Xpansion output sensitivity solution.

    Attributes:
        objective: Objective value of the solution of the sensitivity analysis.
        problem_type:
            - "capex": Find a near-optimal solution with min or max capex.
            - "investment <asset name>": Find a near-optimal solution that minimizes or maximizes the investment for a given asset.
        status: Problem status.
        system_cost: System cost with the solution of the sensitivity analysis.
    """

    objective: float
    problem_type: str
    status: int
    system_cost: float


@dataclass(frozen=True)
class XpansionSensitivityResult:
    """Xpansion sensitivity results.

    Attributes:
        antares: Antares version information.
        antares_xpansion: Antares-Xpansion version information.
        best_benders_cost: Optimal objective value of the investment problem before the sensitivity analysis.
        epsilon: Allowed gap with `best_benders_cost` to consider that a solution is near-optimal (i.e. will be considered in the sensitivity analysis).
        candidates: Dictionary of candidate solutions for the sensitivity analysis.
        solution_max: Solution of the sensitivity analysis that maximises the objective.
        solution_min: Solution of the sensitivity analysis that minimises the objective.
    """

    antares: XpansionOutputAntares
    antares_xpansion: XpansionOutputAntares
    best_benders_cost: float
    epsilon: float
    candidates: dict[str, XpansionOutputCandidateSensitivity]
    solution_max: XpansionOutputSensitivitySolution
    solution_min: XpansionOutputSensitivitySolution


class Output:
    """Output of an Antares Simulator simulation with or without Antares Xpansion.

    See also the user documentation for more insights and explanations on
    [outputs](https://antares-doc.readthedocs.io/en/latest/reference/outputs/).
    """

    def __init__(self, name: str, archived: bool, output_service: BaseOutputService):
        self._name = name
        self._archived = archived
        self._output_service: BaseOutputService = output_service

    @property
    def name(self) -> str:
        """Name of the output."""
        return self._name

    @property
    def archived(self) -> bool:
        """Whether the output is archived."""
        return self._archived

    def get_xpansion_result(self) -> XpansionResult:
        """Get xpansion result.

        Returns:
            Xpansion results.
        """
        return self._output_service.get_xpansion_result(self.name)

    def get_xpansion_sensitivity_result(self) -> XpansionSensitivityResult:
        """Get xpansion sensitivity results.

        Returns:
            Xpansion sensitivity results.
        """
        return self._output_service.get_xpansion_sensitivity_result(self.name)

    def get_raw_file_content(self, relative_path: str | Path) -> bytes:
        """Get the raw content of a file at the given path relative to the output directory.

        Returns:
            The raw content of the file as bytes.
        """
        if isinstance(relative_path, str):
            relative_path = Path(relative_path)
        return self._output_service.get_raw_file_content(self._name, relative_path)

    @abstractmethod
    def as_gems_output(self) -> "GemsOutput":
        raise NotImplementedError()

    @abstractmethod
    def as_antares_output(self) -> "AntaresOutput":
        raise NotImplementedError()
