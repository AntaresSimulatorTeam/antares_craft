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

import pytest

from pathlib import Path

from antares.craft import AntaresSimulationParametersAPI
from antares.craft.model.simulation import (
    AntaresSimulationParametersLocal,
    Solver,
    XpansionSimulationMode,
    XpansionSimulationParametersAPI,
)
from antares.craft.service.api_services.services.run import (
    convert_parameters_to_api_query,
    convert_xpansion_parameters_to_api_query,
)
from antares.craft.service.local_services.services.run import convert_parameters_to_command_line
from antares.study.version import SolverVersion


def test_convert_parameters_to_command_line_for_local() -> None:
    solver_path = Path("tmp")
    default_solver_version = SolverVersion.parse("9.3")
    # Default parameters
    params = AntaresSimulationParametersLocal(solver_path=solver_path)
    assert convert_parameters_to_command_line(params, default_solver_version) == ["tmp", "--solver=sirius"]

    # Use the other solvers
    for solver in [Solver.COIN, Solver.XPRESS]:
        params = AntaresSimulationParametersLocal(solver_path=solver_path, solver=solver)
        assert convert_parameters_to_command_line(params, default_solver_version) == ["tmp", f"--solver={solver.value}"]

    # Asks for a certain number of CPUs
    params = AntaresSimulationParametersLocal(solver_path=solver_path, nb_cpu=12)
    assert convert_parameters_to_command_line(params, default_solver_version) == [
        "tmp",
        "--force-parallel",
        "12",
        "--solver=sirius",
    ]

    # Asks for the output to be unzipped
    params = AntaresSimulationParametersLocal(solver_path=solver_path, unzip_output=False)
    assert convert_parameters_to_command_line(params, default_solver_version) == ["tmp", "-z", "--solver=sirius"]

    # Asks for a suffix for the output
    params = AntaresSimulationParametersLocal(solver_path=solver_path, output_suffix="my_suffix")
    assert convert_parameters_to_command_line(params, default_solver_version) == [
        "tmp",
        "-n",
        "my_suffix",
        "--solver=sirius",
    ]

    # Asks for solver for an older solver version
    old_solver_version = SolverVersion.parse("8.8")
    for solver in [Solver.COIN, Solver.XPRESS, Solver.SIRIUS]:
        params = AntaresSimulationParametersLocal(solver_path=solver_path, solver=solver)
        result = convert_parameters_to_command_line(params, old_solver_version)
        if solver == Solver.SIRIUS:
            assert result == ["tmp"]
        else:
            assert result == ["tmp", "--use-ortools", " --ortools-solver", solver.value]


def test_convert_parameters_to_api_query() -> None:
    url = ""

    # Default parameters
    parameters = AntaresSimulationParametersAPI()
    res = convert_parameters_to_api_query(parameters, url)
    assert res == ("", {"auto_unzip": True})

    # Use a specific launcher
    parameters = AntaresSimulationParametersAPI(launcher="calin2")
    result, _ = convert_parameters_to_api_query(parameters, url)
    assert result == "?launcher=calin2"

    # Use a specific preset
    parameters = AntaresSimulationParametersAPI(preset="uuid")
    result, _ = convert_parameters_to_api_query(parameters, url)
    assert result == "?solver_presets_id=uuid"

    # Ask for both
    parameters = AntaresSimulationParametersAPI(preset="uuid", launcher="calin2")
    result, _ = convert_parameters_to_api_query(parameters, url)
    assert result == "?launcher=calin2&solver_presets_id=uuid"

    # Use a specific solver version
    parameters = AntaresSimulationParametersAPI(solver_version="9.3")
    result, _ = convert_parameters_to_api_query(parameters, url)
    assert result == "?version=9.3"

    # Do not unzip the final output
    parameters = AntaresSimulationParametersAPI(unzip_output=False)
    res = convert_parameters_to_api_query(parameters, url)
    assert res == ("", {})

    # Add an output suffix
    parameters = AntaresSimulationParametersAPI(output_suffix="my_suffix")
    _, payload = convert_parameters_to_api_query(parameters, url)
    assert payload == {"auto_unzip": True, "output_suffix": "my_suffix"}

    # Asks for a certain amount of CPUs
    parameters = AntaresSimulationParametersAPI(nb_cpu=12)
    _, payload = convert_parameters_to_api_query(parameters, url)
    assert payload == {"auto_unzip": True, "nb_cpu": 12}

    # Use xpress
    parameters = AntaresSimulationParametersAPI(solver=Solver.XPRESS)
    _, payload = convert_parameters_to_api_query(parameters, url)
    assert payload == {"auto_unzip": True, "other_options": "xpress"}

    # Use presolve with Xpress
    parameters = AntaresSimulationParametersAPI(other_options="xpress presolve")
    _, payload = convert_parameters_to_api_query(parameters, url)
    assert payload == {"auto_unzip": True, "other_options": "xpress presolve"}


def test_convert_xaparameters_to_api_query() -> None:
    url = ""

    # Default parameters
    parameters = XpansionSimulationParametersAPI()
    res = convert_xpansion_parameters_to_api_query(parameters, url)
    assert res == ("", {"auto_unzip": True, "xpansion": {"enabled": True}})

    # Use a specific launcher
    parameters = XpansionSimulationParametersAPI(launcher="calin2")
    result, _ = convert_xpansion_parameters_to_api_query(parameters, url)
    assert result == "?launcher=calin2"

    # Do not unzip the final output
    parameters = XpansionSimulationParametersAPI(unzip_output=False)
    res = convert_xpansion_parameters_to_api_query(parameters, url)
    assert res == ("", {"xpansion": {"enabled": True}})

    # Add an output suffix
    parameters = XpansionSimulationParametersAPI(output_suffix="my_suffix")
    _, payload = convert_xpansion_parameters_to_api_query(parameters, url)
    assert payload == {"auto_unzip": True, "output_suffix": "my_suffix", "xpansion": {"enabled": True}}

    # Asks for a certain amount of CPUs
    parameters = XpansionSimulationParametersAPI(nb_cpu=12)
    _, payload = convert_xpansion_parameters_to_api_query(parameters, url)
    assert payload == {"auto_unzip": True, "nb_cpu": 12, "xpansion": {"enabled": True}}

    # Ask for sensitivity analysis
    parameters = XpansionSimulationParametersAPI(
        simulation_mode=XpansionSimulationMode.SENSITIVITY_ANALYSIS, sensitivity_output_id="existing_output"
    )
    _, payload = convert_xpansion_parameters_to_api_query(parameters, url)
    assert payload == {
        "auto_unzip": True,
        "xpansion": {"enabled": True, "output_id": "existing_output", "sensitivity_mode": True},
    }

    # Ask for adequacy criterion run
    parameters = XpansionSimulationParametersAPI(simulation_mode=XpansionSimulationMode.ADEQUACY_CRITERION)
    _, payload = convert_xpansion_parameters_to_api_query(parameters, url)
    assert payload == {"auto_unzip": True, "xpansion": {"enabled": True, "adequacy_criterion": True}}

    # Ask for classic Xpansion simu but with other options -> Used by the R&D team
    parameters = XpansionSimulationParametersAPI(other_options="balancing")
    _, payload = convert_xpansion_parameters_to_api_query(parameters, url)
    assert payload == {"auto_unzip": True, "xpansion": {"enabled": True}, "other_options": "balancing"}

    #############
    # Error cases
    #############

    with pytest.raises(
        ValueError, match="User must give an 'sensitivity_output_id' when running a sensitivity analysis"
    ):
        XpansionSimulationParametersAPI(simulation_mode=XpansionSimulationMode.SENSITIVITY_ANALYSIS)

    with pytest.raises(ValueError, match="Cannot give an 'sensitivity_output_id' without a sensitivity analysis"):
        XpansionSimulationParametersAPI(sensitivity_output_id="an output id")
