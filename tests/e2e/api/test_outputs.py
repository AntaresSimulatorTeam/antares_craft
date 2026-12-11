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
from pathlib import Path

import pandas as pd

from antares.craft import (
    AntaresSimulationParametersAPI,
    APIconf,
    Frequency,
    MCAllAreasDataType,
    MCAllLinksDataType,
    MCIndAreasDataType,
    MCIndLinksDataType,
    Study,
    read_outputs_api,
    read_study_api,
)
from antares.craft.model.simulation import Job, JobStatus

ASSETS_DIR = Path(__file__).parent / "assets"


def handle_outputs_part(study: Study, api_config: APIconf) -> None:
    # ===== Test outputs (Part 1 - before simulation) =====

    assert study.get_outputs() == {}
    assert read_outputs_api(api_config, study.service.study_id) == {}

    # ===== Test run study simulation and wait job completion ======

    parameters = AntaresSimulationParametersAPI(nb_cpu=4)
    job = study.run_antares_simulation(parameters)
    assert isinstance(job, Job)
    assert job.status == JobStatus.PENDING

    study.wait_job_completion(job, time_out=60)
    assert job.status == JobStatus.SUCCESS  # type: ignore

    assert job.output_id is not None
    assert job.parameters == parameters
    assert job.parameters.unzip_output is True

    # ===== Test outputs (Part 2 - after simulation) =====

    outputs = study.get_outputs()
    assert len(outputs) == 1
    output = list(outputs.values())[0]
    assert not output.archived
    output_name = output.name
    # Ensures we have the same information when reading the study
    study_with_outputs = read_study_api(api_config, study._study_service.study_id)
    outputs_from_api = study_with_outputs.get_outputs()
    assert len(outputs_from_api) == 1
    new_output = list(outputs.values())[0]
    assert not new_output.archived
    assert new_output.name == output_name
    # Ensures we have the same information when using the `read_outputs_api` method
    read_outputs = read_outputs_api(api_config, study.service.study_id)
    assert len(read_outputs) == 1
    read_output = list(read_outputs.values())[0]
    assert not read_output.archived
    assert read_output.name == output_name

    frequency = Frequency.DAILY

    def _read_matrix(matrix_path: Path, mc_ind: bool = False) -> pd.DataFrame:
        if not mc_ind:
            return pd.read_csv(matrix_path, sep="\t", header=[0, 1, 2], index_col=0, na_values="N/A")

        df = pd.read_csv(matrix_path, sep="\t", header=[0, 1], index_col=0, na_values="N/A")
        new_cols = []
        for k in range(len(df.columns)):
            new_col = list(df.columns[k])
            new_col.append("")
            new_cols.append(tuple(new_col))
        df.columns = pd.MultiIndex.from_tuples(new_cols)
        return df

    # ===== Output get_mc_all_areas =====

    matrix_all_area = output.get_mc_all_area(frequency, MCAllAreasDataType.VALUES, "be")
    expected_all_area = _read_matrix(ASSETS_DIR / "all_area.tsv")
    pd.testing.assert_frame_equal(matrix_all_area, expected_all_area, check_dtype=False)

    # ===== Output get_mc_all_links =====

    matrix_all_links = output.get_mc_all_link(frequency, MCAllLinksDataType.VALUES, "be", "fr")
    expected_all_links = _read_matrix(ASSETS_DIR / "all_links.tsv")
    pd.testing.assert_frame_equal(matrix_all_links, expected_all_links, check_dtype=False)

    # ===== Output get_mc_ind_areas =====

    matrix_ind_area = output.get_mc_ind_area(1, frequency, MCIndAreasDataType.VALUES, "be")
    expected_ind_area = _read_matrix(ASSETS_DIR / "ind_area.tsv", mc_ind=True)
    pd.testing.assert_frame_equal(matrix_ind_area, expected_ind_area, check_dtype=False)

    # ===== Output get_mc_ind_links =====

    matrix_ind_links = output.get_mc_ind_link(1, frequency, MCIndLinksDataType.VALUES, "be", "fr")
    expected_ind_links = _read_matrix(ASSETS_DIR / "ind_links.tsv", mc_ind=True)
    pd.testing.assert_frame_equal(matrix_ind_links, expected_ind_links, check_dtype=False)

    # ===== Output aggregate_values =====

    aggregated_matrix = output.aggregate_mc_all_links(MCAllLinksDataType.VALUES, frequency)
    assert isinstance(aggregated_matrix, pd.DataFrame)
    assert not aggregated_matrix.empty
    assert aggregated_matrix.shape == (364, 30)
    assert aggregated_matrix["link"].apply(lambda x: x == "be - fr").all()
    expected_values = list(range(1, 101))
    matrix_values = aggregated_matrix.loc[0:99, "timeId"].tolist()
    assert expected_values == matrix_values

    # ===== Output get_raw_file_content =====

    raw_content = output.get_raw_file_content("annualSystemCost.txt")
    assert raw_content == b"EXP : 0\nSTD : 0\nMIN : 0\nMAX : 0\n"

    raw_content = output.get_raw_file_content("economy/mc-all/grid/areas.txt")
    assert raw_content == b"id\tname\nbe\tBE?\nfr\tFR\n"

    # ===== Output deletion =====

    # run two new simulations for creating more outputs
    study.wait_job_completion(
        study.run_antares_simulation(AntaresSimulationParametersAPI(output_suffix="2")), time_out=60
    )
    study.wait_job_completion(
        study.run_antares_simulation(AntaresSimulationParametersAPI(output_suffix="3")), time_out=60
    )
    assert len(study.get_outputs()) == 3

    # delete_output
    study.delete_output(output.name)
    assert output.name not in study.get_outputs()
    study._read_outputs()
    outputs = study.get_outputs()
    assert output.name not in outputs
    assert len(outputs) == 2

    # delete_outputs
    study.delete_outputs()
    assert study.get_outputs() == {}
    study._read_outputs()
    assert study.get_outputs() == {}
