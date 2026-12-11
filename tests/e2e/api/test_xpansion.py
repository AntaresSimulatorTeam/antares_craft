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

import shutil
import zipfile

from pathlib import Path

import numpy as np
import pandas as pd

from antares.craft import (
    APIconf,
    ConstraintSign,
    XpansionCandidate,
    XpansionCandidateUpdate,
    XpansionConstraint,
    XpansionConstraintUpdate,
    XpansionLinkProfile,
    XpansionSensitivity,
    XpansionSensitivityUpdate,
    XpansionSettings,
    XpansionSettingsUpdate,
    XpansionSolver,
    create_study_api,
    create_study_local,
    import_study_api,
    read_study_api,
)
from antares.craft.exceptions.exceptions import (
    XpansionConfigurationCreationError,
    XpansionFileDeletionError,
    XpansionMatrixReadingError,
)
from tests.conftest import (
    get_xpansion_expected_output,
    get_xpansion_input_path,
    get_xpansion_output_path,
    get_xpansion_sensitivity_expected_output,
)


def handle_xpansion_part(api_config: APIconf, tmp_path: Path) -> None:
    xp_input_path = get_xpansion_input_path()
    xp_output_path = get_xpansion_output_path()
    xp_expected_output = get_xpansion_expected_output()
    xp_sensitivity_expected_output = get_xpansion_sensitivity_expected_output()
    # Checks Xpansion configuration creation
    study = create_study_api("Xpansion test", "880", api_config)
    assert not study.has_an_xpansion_configuration
    study.create_xpansion_configuration()
    assert study.has_an_xpansion_configuration
    assert study.xpansion.settings == XpansionSettings(timelimit=172800)  # API default value

    # Ensures we cannot create a configuration when one already exists
    with pytest.raises(XpansionConfigurationCreationError):
        study.create_xpansion_configuration()

    # Imports a study with a real case Xpansion configuration and a real xpansion output
    study = create_study_local("Xpansion study", "8.8", tmp_path)
    # Create the links to avoid FK issues with xpansion candidates
    for area_name in ["area1", "semibase", "peak", "area2", "pv", "flex"]:
        study.create_area(area_name)
    study.create_link(area_from="area1", area_to="semibase")
    study.create_link(area_from="area1", area_to="peak")
    study.create_link(area_from="area2", area_to="pv")
    study.create_link(area_from="area2", area_to="flex")
    study.create_link(area_from="area1", area_to="area2")
    # Put the xpansion data inside the study manually
    study_path = Path(study.path)
    with zipfile.ZipFile(xp_input_path, "r") as zf:
        zf.extractall(study_path / "user" / "expansion")
    with zipfile.ZipFile(xp_output_path, "r") as zf:
        zf.extractall(study_path / "output" / "20250724-1040eco")
    zip_study = Path(shutil.make_archive(base_name=str(study_path), base_dir=study_path, format="zip"))

    # Ensures the reading succeeds.
    imported_study = import_study_api(api_config, zip_study)
    xpansion = imported_study.xpansion
    assert xpansion.settings == XpansionSettings(
        optimality_gap=10000, batch_size=0, additional_constraints="contraintes.txt"
    )
    assert xpansion.get_candidates() == {
        "battery": XpansionCandidate(
            name="battery", area_from="area2", area_to="flex", annual_cost_per_mw=60000, max_investment=1000
        ),
        "peak": XpansionCandidate(
            name="peak", area_from="area1", area_to="peak", annual_cost_per_mw=60000, unit_size=100, max_units=20
        ),
        "pv": XpansionCandidate(
            name="pv",
            area_from="area2",
            area_to="pv",
            annual_cost_per_mw=55400,
            max_investment=1000,
            direct_link_profile="direct_capa_pv.ini",
            indirect_link_profile="direct_capa_pv.ini",
        ),
        "semibase": XpansionCandidate(
            name="semibase",
            area_from="area1",
            area_to="semibase",
            annual_cost_per_mw=126000,
            unit_size=200,
            max_units=10,
        ),
        "transmission_line": XpansionCandidate(
            name="transmission_line",
            area_from="area1",
            area_to="area2",
            annual_cost_per_mw=10000,
            unit_size=400,
            max_units=8,
            direct_link_profile="direct_04_fr-05_fr.txt",
            indirect_link_profile="indirect_04_fr-05_fr.txt",
        ),
    }
    assert xpansion.get_constraints() == {
        "additional_c1": XpansionConstraint(
            name="additional_c1",
            sign=ConstraintSign.LESS_OR_EQUAL,
            right_hand_side=300,
            candidates_coefficients={"semibase": 1, "transmission_line": 1},
        )
    }
    assert xpansion.sensitivity == XpansionSensitivity(epsilon=10000, projection=["battery", "pv"], capex=True)

    ############# Weights ##############
    # Asserts we can get a content
    weight = xpansion.get_weight("weights.txt")
    assert weight.equals(pd.DataFrame([0.2, 0.4, 0.4]))

    # Asserts fetching a fake matrix raises an appropriate exception
    study_id = imported_study.service.study_id
    with pytest.raises(
        XpansionMatrixReadingError,
        match=f"Could not read the xpansion matrix fake_weight for study {study_id}",
    ):
        xpansion.get_weight("fake_weight")

    # Asserts we can modify and create a matrix
    new_weight_matrix = pd.DataFrame([0.1, 0.2, 0.7])
    for file_name in ["weights.txt", "other_weights.ini"]:
        xpansion.set_weight(file_name, new_weight_matrix)
        weight = xpansion.get_weight(file_name)
        assert weight.equals(new_weight_matrix)

    # Asserts there's no default matrix for weights
    empty_matrix = pd.DataFrame()
    xpansion.set_weight("weights.txt", empty_matrix)
    weight = xpansion.get_weight("weights.txt")
    assert weight.equals(empty_matrix)

    # Asserts we can delete a matrix
    xpansion.delete_weight("weights.txt")

    # Asserts deleting a fake matrix raises an appropriate exception
    with pytest.raises(
        XpansionFileDeletionError,
        match=f"Could not delete the xpansion file fake_weight for study {study_id}",
    ):
        xpansion.delete_weight("fake_weight")

    ############# Capacities ##############
    # Asserts we can get a content
    capacity = xpansion.get_capacity("direct_04_fr-05_fr.txt")
    expected_capacity = pd.DataFrame(np.full((8760, 1), 0.95))
    expected_capacity[2208:6576] = 1
    assert capacity.equals(expected_capacity)

    # Asserts fetching a fake matrix raises an appropriate exception
    with pytest.raises(
        XpansionMatrixReadingError,
        match=f"Could not read the xpansion matrix fake_capacity for study {study_id}",
    ):
        xpansion.get_capacity("fake_capacity")

    # Asserts we can modify and create a matrix
    new_capacity_matrix = pd.DataFrame(np.full((8760, 1), 0.87))
    for file_name in ["capa_pv.ini", "other_capa.txt"]:
        xpansion.set_capacity(file_name, new_capacity_matrix)
        capacity = xpansion.get_capacity(file_name)
        assert capacity.equals(new_capacity_matrix)

    # Asserts we can delete a matrix
    xpansion.delete_capacity("04_fr-05_fr.txt")

    # Asserts deleting a fake matrix raises an appropriate exception
    with pytest.raises(
        XpansionFileDeletionError,
        match=f"Could not delete the xpansion file fake_capacity for study {study_id}",
    ):
        xpansion.delete_capacity("fake_capacity")

    ############# Candidates ##############
    # Creates a candidate
    my_cdt = XpansionCandidate(
        name="my_cdt",
        area_from="area1",
        area_to="area2",
        annual_cost_per_mw=3.17,
        max_investment=2,
        direct_link_profile="capa_pv.ini",
    )
    cdt = xpansion.create_candidate(my_cdt)
    assert cdt == my_cdt

    # Update several properties
    new_properties = XpansionCandidateUpdate(area_from="pv", max_investment=3)
    cdt = xpansion.update_candidate("my_cdt", new_properties)
    assert cdt.name == "my_cdt"
    assert cdt.area_from == "area2"  # Areas were re-ordered by alphabetical name
    assert cdt.area_to == "pv"
    assert cdt.max_investment == 3
    assert cdt.direct_link_profile == "capa_pv.ini"

    # Rename it
    new_properties = XpansionCandidateUpdate(name="new_name")
    cdt = xpansion.update_candidate("my_cdt", new_properties)
    assert cdt.name == "new_name"
    assert cdt.max_investment == 3
    assert cdt.direct_link_profile == "capa_pv.ini"

    # Removes the direct link profile from the candidate
    xpansion.remove_links_profile_from_candidate("new_name", [XpansionLinkProfile.DIRECT_LINK])
    assert xpansion.get_candidates()["new_name"].direct_link_profile is None
    # Ensures that even when reading the candidate we still have `direct_link_profile` to None
    imported_study = read_study_api(api_config, study_id)
    study_id = imported_study.service.study_id
    assert imported_study.xpansion.get_candidates()["new_name"].direct_link_profile is None

    # Removes several candidates
    xpansion.delete_candidates(["peak", "transmission_line"])
    assert len(xpansion.get_candidates()) == 4
    xpansion = read_study_api(api_config, study_id).xpansion
    assert len(xpansion.get_candidates()) == 4

    ############# Constraints ##############
    file_name = "contraintes.txt"

    # Creates a constraint
    new_constraint = XpansionConstraint(
        name="new_constraint",
        sign=ConstraintSign.GREATER_OR_EQUAL,
        right_hand_side=100,
        candidates_coefficients={"semibase": 0.5},
    )
    constraint = xpansion.create_constraint(new_constraint, file_name)
    assert constraint == new_constraint

    # Edits it
    new_properties = XpansionConstraintUpdate(right_hand_side=1000, candidates_coefficients={"test": 0.3})
    modified_constraint = xpansion.update_constraint("new_constraint", new_properties, file_name)
    assert modified_constraint == XpansionConstraint(
        name="new_constraint",
        sign=ConstraintSign.GREATER_OR_EQUAL,
        right_hand_side=1000,
        candidates_coefficients={"semibase": 0.5, "test": 0.3},
    )

    # Ensures the edition for candidates coefficients is working correctly
    new_properties = XpansionConstraintUpdate(
        sign=ConstraintSign.EQUAL, candidates_coefficients={"test": 0.2, "test2": 0.8}
    )
    modified_constraint = xpansion.update_constraint("new_constraint", new_properties, file_name)
    assert modified_constraint == XpansionConstraint(
        name="new_constraint",
        sign=ConstraintSign.EQUAL,
        right_hand_side=1000,
        candidates_coefficients={"semibase": 0.5, "test": 0.2, "test2": 0.8},
    )

    # Rename it
    new_properties = XpansionConstraintUpdate(name="new_name")
    modified_constraint = xpansion.update_constraint("new_constraint", new_properties, file_name)
    assert modified_constraint.name == "new_name"

    # Ensures reading works correctly
    xpansion = read_study_api(api_config, study_id).xpansion
    assert xpansion.get_constraints() == {
        "additional_c1": XpansionConstraint(
            name="additional_c1",
            sign=ConstraintSign.LESS_OR_EQUAL,
            right_hand_side=300.0,
            candidates_coefficients={"semibase": 1, "transmission_line": 1},
        ),
        "new_name": XpansionConstraint(
            name="new_name",
            sign=ConstraintSign.EQUAL,
            right_hand_side=1000.0,
            candidates_coefficients={"semibase": 0.5, "test": 0.2, "test2": 0.8},
        ),
    }

    # Deletes all constraints
    xpansion.delete_constraints(["new_name", "additional_c1"], file_name)
    assert xpansion.get_constraints() == {}

    # Create a constraint in a non-existing file
    constraint = XpansionConstraint(
        name="my_constraint", sign=ConstraintSign.GREATER_OR_EQUAL, right_hand_side=0.1, candidates_coefficients={}
    )
    xpansion.create_constraint(constraint, "new_file.ini")

    ############# Sensitivity ##############
    assert xpansion.sensitivity == XpansionSensitivity(epsilon=10000, projection=["battery", "pv"], capex=True)
    # Updates the sensitivity
    sensitivity_update = XpansionSensitivityUpdate(epsilon=2, projection=["semibase", "pv"])
    new_sensitivity = xpansion.update_sensitivity(sensitivity_update)
    assert new_sensitivity == XpansionSensitivity(epsilon=2, projection=["pv", "semibase"], capex=True)

    # Checks we didn't alter the settings
    xpansion_read = read_study_api(api_config, study_id).xpansion
    assert xpansion_read.sensitivity == XpansionSensitivity(epsilon=2, projection=["pv", "semibase"], capex=True)
    assert xpansion_read.settings == XpansionSettings(
        optimality_gap=10000, batch_size=0, additional_constraints="contraintes.txt"
    )

    ############# Settings ##############
    # Updates the settings
    settings_update = XpansionSettingsUpdate(
        optimality_gap=40.5, solver=XpansionSolver.CBC, additional_constraints="new_file.ini"
    )
    new_settings = xpansion.update_settings(settings_update)
    assert new_settings == XpansionSettings(
        optimality_gap=40.5, solver=XpansionSolver.CBC, additional_constraints="new_file.ini", batch_size=0
    )
    # Removes the constraint from the settings to delete it afterwards.
    xpansion.remove_constraints_and_or_weights_from_settings(constraint=True, weight=False)
    assert xpansion.settings == XpansionSettings(optimality_gap=40.5, solver=XpansionSolver.CBC, batch_size=0)

    ############# Deletion ##############
    # Deletes a constraints file
    xpansion.delete_constraints_file("new_file.ini")

    # Deletes the configuration
    imported_study.delete_xpansion_configuration()
    assert not imported_study.has_an_xpansion_configuration
    study = read_study_api(api_config, study_id)
    assert not study.has_an_xpansion_configuration

    ############# Outputs reading ##############
    output = study.get_outputs().values().__iter__().__next__()

    assert output.name == "20250724-1040eco"
    assert not output.archived

    result = output.get_xpansion_result()
    assert result == xp_expected_output

    sensitivity_result = output.get_xpansion_sensitivity_result()
    assert sensitivity_result == xp_sensitivity_expected_output
