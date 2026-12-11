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
from antares.craft import (
    APIconf,
    DistrictProperties,
    DistrictPropertiesUpdate,
    FilterOption,
    OptimizationParametersUpdate,
    StudySettingsUpdate,
    create_study_api,
    read_study_api,
)
from antares.craft.model.simulation import JobStatus


def handle_version_10_2_part(api_config: APIconf) -> None:
    # Create a study with 2 areas and a link
    study = create_study_api("Study_10.2", "10.2", api_config)
    study.create_area("FR")
    study.create_area("be")
    study.create_link(area_from="be", area_to="fr")

    # Checks the `include-reserves` attribute and modify it
    assert study.get_settings().optimization_parameters.include_reserves is False

    new_settings = StudySettingsUpdate(
        optimization_parameters=OptimizationParametersUpdate(include_reserves=True),
    )
    study.update_settings(new_settings)
    assert study.get_settings().optimization_parameters.include_reserves is True

    # Test district filters without areas: AntaresWeb 2.36 cannot reload 10.2 hydro data.
    filter_study = create_study_api("District_filters_10.2", "10.2", api_config)
    district = DistrictProperties(
        comments="Test district",
        filter_synthesis={FilterOption.DAILY},
        filter_year_by_year={FilterOption.MONTHLY},
    )
    assert filter_study.create_districts({"Europe": district})[0].properties == district
    assert filter_study.get_districts()["europe"].properties == district
    # Reload the study to check the filters persisted on the server.
    assert read_study_api(api_config, filter_study.service.study_id).get_districts()["europe"].properties == district

    # Test updating and clearing filters
    filter_district = filter_study.get_districts()["europe"]
    assert filter_district.update_properties(DistrictPropertiesUpdate(filter_synthesis=set())) == DistrictProperties(
        comments="Test district", filter_synthesis=set(), filter_year_by_year={FilterOption.MONTHLY}
    )

    # Run the Simulation to ensure it works
    job = study.run_antares_simulation()
    study.wait_job_completion(job)
    assert job.status == JobStatus.SUCCESS
