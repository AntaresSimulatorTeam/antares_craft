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
import numpy as np
import pandas as pd

from antares.craft import (
    AdditionalConstraintOperator,
    AdditionalConstraintVariable,
    AntaresSimulationParametersAPI,
    APIconf,
    Frequency,
    GeneralParametersUpdate,
    HydroPropertiesUpdate,
    MCAllAreasDataType,
    Occurrence,
    SheddingPolicy,
    STStorageAdditionalConstraint,
    STStorageAdditionalConstraintUpdate,
    STStorageProperties,
    STStoragePropertiesUpdate,
    StudySettingsUpdate,
    ThematicTrimmingParameters,
    create_study_api,
    read_study_api,
)
from antares.craft.model.simulation import Job, JobStatus


def handle_version_9_2_part(api_config: APIconf) -> None:
    # Create a study with an area
    study = create_study_api("Study_92", "9.2", api_config)
    area_fr = study.create_area("FR")

    ########## Short-Term storage ##########

    sts_properties = STStorageProperties(efficiency=0.9, efficiency_withdrawal=0.9, group="free group")
    storage = area_fr.create_st_storage("sts_test", sts_properties)
    assert storage.properties.efficiency_withdrawal == 0.9
    assert storage.properties.efficiency == 0.9
    assert storage.properties.group == "free group"
    assert storage.properties.penalize_variation_injection is False

    new_properties = STStoragePropertiesUpdate(group="new group", penalize_variation_injection=True)
    storage.update_properties(new_properties)
    assert storage.properties.efficiency_withdrawal == 0.9
    assert storage.properties.group == "new group"
    assert storage.properties.penalize_variation_injection is True

    pd.testing.assert_frame_equal(
        storage.get_cost_variation_injection(), pd.DataFrame(np.zeros((8760, 1))), check_dtype=False
    )
    new_matrix = pd.DataFrame(np.full((8760, 4), 10))
    storage.set_cost_variation_withdrawal(new_matrix)
    pd.testing.assert_frame_equal(new_matrix, storage.get_cost_variation_withdrawal(), check_dtype=False)

    ########## STS constraints ##########
    second_storage = area_fr.create_st_storage("second_storage")
    area_be = study.create_area("be")
    storage_be = area_be.create_st_storage("storage_be")

    constraints_fr = [
        STStorageAdditionalConstraint(name="constraint_1", occurrences=[Occurrence([1, 3])]),
        STStorageAdditionalConstraint(
            name="Constraint2??", variable=AdditionalConstraintVariable.WITHDRAWAL, occurrences=[Occurrence([167])]
        ),
    ]
    second_storage.create_constraints(constraints_fr)

    constraints_be = STStorageAdditionalConstraint(
        name="constraint_be",
        enabled=False,
        operator=AdditionalConstraintOperator.GREATER,
        occurrences=[Occurrence([1, 2]), Occurrence([4, 5, 6])],
    )
    storage_be.create_constraints([constraints_be])

    # Asserts the reading method succeeds
    study = read_study_api(api_config, study.service.study_id)

    fr_storages = study.get_areas()["fr"].get_st_storages()
    assert len(fr_storages) == 2
    assert fr_storages["sts_test"].get_constraints() == {}
    second_storage = fr_storages["second_storage"]
    assert second_storage.get_constraints() == {
        "constraint_1": STStorageAdditionalConstraint(
            name="constraint_1",
            variable=AdditionalConstraintVariable.NETTING,
            operator=AdditionalConstraintOperator.LESS,
            occurrences=[Occurrence(hours=[1, 3])],
            enabled=True,
        ),
        "constraint2": STStorageAdditionalConstraint(
            name="Constraint2??",
            variable=AdditionalConstraintVariable.WITHDRAWAL,
            operator=AdditionalConstraintOperator.LESS,
            occurrences=[Occurrence(hours=[167])],
            enabled=True,
        ),
    }

    storage_be = study.get_areas()["be"].get_st_storages()["storage_be"]
    assert storage_be.get_constraints() == {
        "constraint_be": STStorageAdditionalConstraint(
            name="constraint_be",
            variable=AdditionalConstraintVariable.NETTING,
            operator=AdditionalConstraintOperator.GREATER,
            occurrences=[Occurrence(hours=[1, 2]), Occurrence(hours=[4, 5, 6])],
            enabled=False,
        )
    }

    # Updates a constraint properties
    new_properties = STStorageAdditionalConstraintUpdate(enabled=False, variable=AdditionalConstraintVariable.INJECTION)
    new_constraint = second_storage.update_constraint("constraint_1", new_properties)
    assert new_constraint == STStorageAdditionalConstraint(
        name="constraint_1",
        variable=AdditionalConstraintVariable.INJECTION,
        operator=AdditionalConstraintOperator.LESS,
        occurrences=[Occurrence(hours=[1, 3])],
        enabled=False,
    )

    # Updates several constraint properties
    new_constraints_properties = STStorageAdditionalConstraintUpdate(
        occurrences=[Occurrence(hours=[1, 4]), Occurrence(hours=[6, 8, 9])],
        operator=AdditionalConstraintOperator.EQUAL,
    )
    update_for_storages_constraints = {
        second_storage: {"constraint2": new_constraints_properties},
        storage_be: {"constraint_be": new_constraints_properties},
    }

    study.update_st_storages_constraints(update_for_storages_constraints)

    # Ensures the updates were successful
    study = read_study_api(api_config, study.service.study_id)
    assert study.get_areas()["fr"].get_st_storages()["second_storage"].get_constraints() == {
        "constraint_1": STStorageAdditionalConstraint(
            name="constraint_1",
            variable=AdditionalConstraintVariable.INJECTION,
            operator=AdditionalConstraintOperator.LESS,
            occurrences=[Occurrence(hours=[1, 3])],
            enabled=False,
        ),
        "constraint2": STStorageAdditionalConstraint(
            name="Constraint2??",
            variable=AdditionalConstraintVariable.WITHDRAWAL,
            operator=AdditionalConstraintOperator.EQUAL,
            occurrences=[Occurrence(hours=[1, 4]), Occurrence(hours=[6, 8, 9])],
            enabled=True,
        ),
    }

    assert study.get_areas()["be"].get_st_storages()["storage_be"].get_constraints() == {
        "constraint_be": STStorageAdditionalConstraint(
            name="constraint_be",
            variable=AdditionalConstraintVariable.NETTING,
            operator=AdditionalConstraintOperator.EQUAL,
            occurrences=[Occurrence(hours=[1, 4]), Occurrence(hours=[6, 8, 9])],
            enabled=False,
        )
    }

    # Removes a constraint
    second_storage.delete_constraints(["constraint_1"])
    constraints = second_storage.get_constraints()
    assert len(constraints) == 1
    assert "constraint1" not in constraints

    ########## Hydro ##########

    assert area_fr.hydro.properties.overflow_spilled_cost_difference == 1
    assert area_fr.hydro.properties.reservoir is False
    assert area_fr.hydro.properties.reservoir_capacity == 0

    new_hydro_properties = HydroPropertiesUpdate(overflow_spilled_cost_difference=0.3, reservoir_capacity=1)
    area_fr.hydro.update_properties(new_hydro_properties)
    assert area_fr.hydro.properties.overflow_spilled_cost_difference == 0.3
    assert area_fr.hydro.properties.reservoir is False
    assert area_fr.hydro.properties.reservoir_capacity == 1

    ########## Thematic trimming ##########

    thematic_trimming = study.get_settings().thematic_trimming_parameters
    assert thematic_trimming.sts_by_group is True
    assert thematic_trimming.oil is True
    assert thematic_trimming.nuclear is True
    assert thematic_trimming.psp_open_level is None

    new_trimming = ThematicTrimmingParameters(sts_by_group=False, oil=False)
    study.set_thematic_trimming(new_trimming)
    thematic_trimming = study.get_settings().thematic_trimming_parameters
    assert thematic_trimming.sts_by_group is False
    assert thematic_trimming.oil is False
    assert thematic_trimming.nuclear is True
    assert thematic_trimming.psp_open_level is None

    ########## Settings ##########
    settings = study.get_settings()
    assert settings.adequacy_patch_parameters.set_to_null_ntc_between_physical_out_for_first_step is None
    assert settings.advanced_parameters.shedding_policy == SheddingPolicy.ACCURATE_SHAVE_PEAKS
    new_settings = StudySettingsUpdate(general_parameters=GeneralParametersUpdate(nb_years=4))
    study.update_settings(new_settings)
    assert study.get_settings().general_parameters.nb_years == 4

    ########## Scenario Builder ##########
    sc_builder = study.get_scenario_builder()
    assert sc_builder.load.get_area("fr").get_scenario() == [None, None, None, None]
    assert sc_builder.hydro_final_level is not None
    assert sc_builder.hydro_final_level.get_area("fr").get_scenario() == [None, None, None, None]
    assert sc_builder.hydro_initial_level.get_area("fr").get_scenario() == [None, None, None, None]

    sc_builder.load.get_area("fr").set_new_scenario([None, None, 2, 4])
    sc_builder.hydro_final_level.get_area("fr").set_new_scenario([1, 4, 2, 3])
    study.set_scenario_builder(sc_builder)

    sc_builder = study.get_scenario_builder()
    assert sc_builder.load.get_area("fr").get_scenario() == [None, None, 2, 4]
    assert sc_builder.hydro_final_level.get_area("fr").get_scenario() == [1, 4, 2, 3]
    assert sc_builder.hydro_initial_level.get_area("fr").get_scenario() == [None, None, None, None]

    ########## Simulation ##########

    parameters = AntaresSimulationParametersAPI(nb_cpu=4, output_suffix="test_integration")
    job = study.run_antares_simulation(parameters)
    assert isinstance(job, Job)
    assert job.status == JobStatus.PENDING

    study.wait_job_completion(job, time_out=60)
    assert job.status == JobStatus.SUCCESS

    ########## Outputs ##########

    output = list(study.get_outputs().values())[0]
    assert output.name.endswith("test_integration")
    aggregated_df = output.aggregate_mc_all_areas(
        MCAllAreasDataType.VALUES, Frequency.ANNUAL, columns_names=["NODU EXP", "LOLD MAX"]
    )
    cols = ["area", "timeId", "LOLD MAX", "NODU EXP"]
    data = [["be", 1, 0.0, 0.0], ["fr", 1, 0.0, 0.0]]
    expected_df = pd.DataFrame(data=data, columns=cols)
    pd.testing.assert_frame_equal(expected_df, aggregated_df, check_dtype=False)
