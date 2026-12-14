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
from unittest.mock import ANY

import numpy as np
import pandas as pd

from antares.craft import (
    AdequacyPatchParametersUpdate,
    AdvancedParametersUpdate,
    AntaresSimulationParametersAPI,
    APIconf,
    BindingConstraintProperties,
    BuildingMode,
    ConstraintTerm,
    Frequency,
    GeneralParametersUpdate,
    LinkData,
    Occurrence,
    RenewableClusterProperties,
    STStorageAdditionalConstraint,
    STStorageProperties,
    STStoragePropertiesUpdate,
    StudySettingsUpdate,
    ThematicTrimmingParameters,
    ThermalClusterProperties,
    create_study_api,
)
from antares.craft.model.simulation import Job, JobStatus


def handle_version_9_3_part(api_config: APIconf) -> None:
    # Create a study with 2 areas and a link
    study = create_study_api("Study_9.3", "9.3", api_config)
    area_fr = study.create_area("FR")
    study.create_area("be")
    link = study.create_link(area_from="be", area_to="fr")

    # Set load and link matrices with 4 columns for the Scenario Builder
    area_fr.set_load(pd.DataFrame(np.ones((8760, 4))))
    link.set_capacity_direct(pd.DataFrame(np.ones((8760, 4))))
    link.set_capacity_indirect(pd.DataFrame(np.ones((8760, 4))))

    # Create a binding constraint with a group for ts-numbers tests
    # Also adds a term with a matrix to generate output files
    study.create_binding_constraint(
        name="c1",
        properties=BindingConstraintProperties(group="my_group"),
        terms=[ConstraintTerm(data=LinkData("be", area_fr.id))],
        less_term_matrix=pd.DataFrame(data=8784 * [[1]]),
    )

    ####### Clusters #######

    thermal_properties = ThermalClusterProperties(group="free group")
    thermal = area_fr.create_thermal_cluster("thermal", thermal_properties)
    assert thermal.properties.group == "free group"

    # Add a thermal series matrix for ts-numbers tests
    thermal.set_series(pd.DataFrame(np.zeros((8760, 4))))

    renewable_properties = RenewableClusterProperties(group="free group")
    renewable = area_fr.create_renewable_cluster("renewable", renewable_properties)
    assert renewable.properties.group == "free group"

    ####### Short-term storages #######

    sts_properties = STStorageProperties(allow_overflow=True)
    storage = area_fr.create_st_storage("sts", sts_properties)
    assert storage.properties.allow_overflow is True

    sts_properties_upd = STStoragePropertiesUpdate(allow_overflow=False)
    new_sts_properties = storage.update_properties(sts_properties_upd)
    assert new_sts_properties.allow_overflow is False

    # Add an inflows matrix for ts-numbers tests
    storage.set_storage_inflows(pd.DataFrame(np.zeros((8760, 4))))

    ####### Thematic trimming #######

    current_trimming = study.get_settings().thematic_trimming_parameters
    assert current_trimming.renewable_gen is True
    assert current_trimming.dispatch_gen is True
    assert current_trimming.ov_cost is True

    study.set_thematic_trimming(ThematicTrimmingParameters(renewable_gen=False, ov_cost=False))
    new_trimming = study.get_settings().thematic_trimming_parameters
    assert new_trimming.renewable_gen is False
    assert new_trimming.dispatch_gen is True
    assert new_trimming.ov_cost is False

    ####### Other settings #######

    assert study.get_settings().advanced_parameters.accurate_shave_peaks_include_short_term_storage is False
    updated_settings = AdvancedParametersUpdate(accurate_shave_peaks_include_short_term_storage=True)
    study.update_settings(StudySettingsUpdate(advanced_parameters=updated_settings))
    assert study.get_settings().advanced_parameters.accurate_shave_peaks_include_short_term_storage is True

    assert study.get_settings().adequacy_patch_parameters.redispatch is False
    updated_adequacy_settings = AdequacyPatchParametersUpdate(redispatch=True)
    study.update_settings(StudySettingsUpdate(adequacy_patch_parameters=updated_adequacy_settings))
    assert study.get_settings().adequacy_patch_parameters.redispatch is True

    ####### Scenario Builder #######

    # Set the nb_years to 4
    study.update_settings(
        StudySettingsUpdate(general_parameters=GeneralParametersUpdate(nb_years=4, year_by_year=True))
    )

    # Creates a short-term storage constraint
    sts_constraint = [STStorageAdditionalConstraint(name="c1", occurrences=[Occurrence([1, 3])])]
    sts = study.get_areas()["fr"].get_st_storages()["sts"]
    sts.create_constraints(sts_constraint)

    # Add columns to the matrix for ts-numbers tests
    sts.set_constraint_term("c1", pd.DataFrame(np.zeros((8760, 4))))

    # Reads the scenario builder
    sc_builder = study.get_scenario_builder()
    assert sc_builder.storage_constraints is not None
    assert sc_builder.storage_inflows is not None
    assert sc_builder.storage_inflows.get_storage("fr", "sts").get_scenario() == [None, None, None, None]

    # Sets a new scenario builder
    sc_builder.storage_inflows.get_storage("fr", "sts").set_new_scenario([1, None, 3, None])
    sc_builder.storage_constraints.get_constraint("fr", "sts", "c1").set_new_scenario([4, 3, 2, 1])
    sc_builder.load.get_area("fr").set_new_scenario([2, 1, None])
    sc_builder.thermal.get_cluster("fr", "thermal").set_new_scenario([3, 1, 2])
    sc_builder.link.get_link("be / fr").set_new_scenario([3])

    study.set_scenario_builder(sc_builder)

    # Reads the new scenario builder
    new_sc_builder = study.get_scenario_builder()
    assert new_sc_builder.storage_constraints is not None
    assert new_sc_builder.storage_inflows is not None

    assert new_sc_builder.storage_inflows.get_storage("fr", "sts").get_scenario() == [1, None, 3, None]
    assert new_sc_builder.storage_constraints.get_constraint("fr", "sts", "c1").get_scenario() == [4, 3, 2, 1]

    # Set `store_new_set` to True, in order to generate `ts-numbers` files
    new_params = GeneralParametersUpdate(store_new_set=True, building_mode=BuildingMode.CUSTOM)
    study.update_settings(StudySettingsUpdate(general_parameters=new_params))

    # Run the simulation
    parameters = AntaresSimulationParametersAPI(nb_cpu=4)
    job = study.run_antares_simulation(parameters)
    assert isinstance(job, Job)
    study.wait_job_completion(job, time_out=60)
    assert job.status == JobStatus.SUCCESS

    # Check the `ts-numbers` files
    output = next(iter(study.get_outputs().values()))
    output = output.as_antares_output()

    # Modified ts-numbers
    assert output.get_link_ts_numbers("be", "fr")[1] == 3  # Only year we've set
    assert output.get_thermal_ts_numbers("fr", "thermal") == {1: 3, 2: 1, 3: 2, 4: ANY}
    assert output.get_load_ts_numbers("fr") == {1: 2, 2: 1, 3: ANY, 4: ANY}
    assert output.get_st_storage_inflows_numbers("fr", "sts") == {1: 1, 2: ANY, 3: 3, 4: ANY}
    assert output.get_st_storage_additional_constraints_numbers("fr", "sts", "c1") == {1: 4, 2: 3, 3: 2, 4: 1}

    # Default ts-numbers
    default_ts_values = {1: 1, 2: 1, 3: 1, 4: 1}
    assert output.get_solar_ts_numbers("fr") == default_ts_values
    assert output.get_wind_ts_numbers("fr") == default_ts_values
    assert output.get_hydro_ts_numbers("fr") == default_ts_values
    assert output.get_binding_constraint_ts_numbers("my_group") == default_ts_values

    # Check the binding constraints results
    mc_all_results = output.get_mc_all_binding_constraints(Frequency.MONTHLY)
    assert mc_all_results.columns.to_list() == [  # type: ignore
        ("c1 (<)", "Euro", "EXP"),
        ("c1 (<)", "Euro", "std"),
        ("c1 (<)", "Euro", "min"),
        ("c1 (<)", "Euro", "max"),
    ]
    assert mc_all_results.to_numpy().tolist() == 12 * [4 * [0.0]]

    mc_ind_results = output.get_mc_ind_binding_constraints(1, Frequency.ANNUAL)
    assert mc_ind_results.columns.to_list() == [("c1 (<)", "Euro", "")]  # type: ignore
    assert mc_ind_results.to_numpy().tolist() == [[0.0]]
