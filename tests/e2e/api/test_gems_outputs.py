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
import shutil
import zipfile

from pathlib import Path

from antares.craft import APIconf, create_study_local, import_study_api, read_outputs_api, read_study_api
from antares.craft.model.output.gems_output import (
    GemsAggregationPattern,
    GemsBreakdownProperties,
    GemsMetricLocation,
    GemsOutput,
    GemsTaxonomyViews,
    GemsTimeGranularity,
    GemsViewLocations,
)
from tests.conftest import get_gems_output_path


def _import_study_with_output(api_config: APIconf, tmp_path: Path, archived_output: bool) -> tuple[GemsOutput, str]:
    """
    Returns the GEMS output and the imported study id.
    """
    study = create_study_local("TestStudy", "10.2", tmp_path)
    output_dir = Path(study.path) / "output" / "20250724-1040eco"
    if archived_output:
        output_dir.parent.mkdir()
        shutil.copy(get_gems_output_path(), output_dir.parent / "20250724-1040eco.zip")
    else:
        output_dir.mkdir(parents=True)
        with zipfile.ZipFile(get_gems_output_path()) as zf:
            zf.extractall(output_dir)
    zip_study = Path(shutil.make_archive(base_name=str(Path(study.path)), base_dir=study.path, format="zip"))

    imported_study = import_study_api(api_config, zip_study)
    outputs = imported_study.get_outputs()
    assert len(outputs) == 1
    output = next(iter(outputs.values()))
    assert output.archived is archived_output
    return output.as_gems_output(), imported_study.service.study_id


def handle_gems_outputs_part(api_config: APIconf, tmp_path: Path) -> None:
    # Unarchived output
    gems_output, study_id = _import_study_with_output(api_config, tmp_path / "unarchived", archived_output=False)
    assert isinstance(gems_output, GemsOutput)
    views = gems_output.get_views()
    assert len(views) == 2  # as the output is not archived we materialized it
    assert views == [
        GemsTaxonomyViews(
            taxonomy="balance",
            view_ids={
                "view_area": GemsViewLocations(
                    metrics_location=[
                        GemsMetricLocation(
                            id="area1_node",
                            metric_ids={
                                "AVL_DTG": [],
                                "BALANCE": [],
                                "CO2_EMIS": [],
                                "DTG_BY_TECHNOLOGY": [
                                    GemsBreakdownProperties(key="technology", values=["gas", "nuclear"])
                                ],
                                "DTG_MRG": [],
                                "H_INFL": [],
                                "H_LEV": [],
                                "H_OVFL": [],
                                "H_PUMP": [],
                                "H_STOR": [],
                                "LOAD": [],
                                "LOLD": [],
                                "LOLP": [],
                                "MISC_NDG": [],
                                "MRG_PRICE": [],
                                "NH3_EMIS": [],
                                "NMVOC_EMIS": [],
                                "NODU": [],
                                "NOX_EMIS": [],
                                "NPCAP_HOURS": [],
                                "NP_COST": [],
                                "OP1_EMIS": [],
                                "OP2_EMIS": [],
                                "OP3_EMIS": [],
                                "OP4_EMIS": [],
                                "OP5_EMIS": [],
                                "OP_COST": [],
                                "OV_COST": [],
                                "PM10_EMIS": [],
                                "PM2_5_EMIS": [],
                                "PM5_EMIS": [],
                                "PSP": [],
                                "RES_LOAD": [],
                                "ROW_BAL": [],
                                "SO2_EMIS": [],
                                "SPIL_ENRG": [],
                                "UNSP_ENRG": [],
                            },
                        ),
                        GemsMetricLocation(
                            id="area2_node",
                            metric_ids={
                                "AVL_DTG": [],
                                "BALANCE": [],
                                "CO2_EMIS": [],
                                "DTG_BY_TECHNOLOGY": [
                                    GemsBreakdownProperties(key="technology", values=["coal", "gas", "lignite", "oil"])
                                ],
                                "DTG_MRG": [],
                                "H_INFL": [],
                                "H_LEV": [],
                                "H_OVFL": [],
                                "H_PUMP": [],
                                "H_STOR": [],
                                "LOAD": [],
                                "LOLD": [],
                                "LOLP": [],
                                "MRG_PRICE": [],
                                "NH3_EMIS": [],
                                "NMVOC_EMIS": [],
                                "NODU": [],
                                "NOX_EMIS": [],
                                "NPCAP_HOURS": [],
                                "NP_COST": [],
                                "OP1_EMIS": [],
                                "OP2_EMIS": [],
                                "OP3_EMIS": [],
                                "OP4_EMIS": [],
                                "OP5_EMIS": [],
                                "OP_COST": [],
                                "OV_COST": [],
                                "PM10_EMIS": [],
                                "PM2_5_EMIS": [],
                                "PM5_EMIS": [],
                                "RES_GENERATION": [
                                    GemsBreakdownProperties(key="technology", values=["run_of_river", "solar", "wind"])
                                ],
                                "RES_LOAD": [],
                                "SO2_EMIS": [],
                                "SPIL_ENRG": [],
                                "UNSP_ENRG": [],
                            },
                        ),
                        GemsMetricLocation(
                            id="area3_node",
                            metric_ids={
                                "AVL_DTG": [],
                                "BALANCE": [],
                                "CO2_EMIS": [],
                                "DTG_BY_TECHNOLOGY": [
                                    GemsBreakdownProperties(key="technology", values=["gas", "nuclear", "oil"])
                                ],
                                "DTG_MRG": [],
                                "H_INFL": [],
                                "H_LEV": [],
                                "H_OVFL": [],
                                "H_PUMP": [],
                                "H_STOR": [],
                                "LOAD": [],
                                "LOLD": [],
                                "LOLP": [],
                                "MRG_PRICE": [],
                                "NH3_EMIS": [],
                                "NMVOC_EMIS": [],
                                "NODU": [],
                                "NOX_EMIS": [],
                                "NPCAP_HOURS": [],
                                "NP_COST": [],
                                "OP1_EMIS": [],
                                "OP2_EMIS": [],
                                "OP3_EMIS": [],
                                "OP4_EMIS": [],
                                "OP5_EMIS": [],
                                "OP_COST": [],
                                "OV_COST": [],
                                "PM10_EMIS": [],
                                "PM2_5_EMIS": [],
                                "PM5_EMIS": [],
                                "RES_LOAD": [],
                                "SO2_EMIS": [],
                                "SPIL_ENRG": [],
                                "STS_INJECTION": [GemsBreakdownProperties(key="technology", values=["other1"])],
                                "STS_LEVEL": [GemsBreakdownProperties(key="technology", values=["other1"])],
                                "STS_WITHDRAWAL": [GemsBreakdownProperties(key="technology", values=["other1"])],
                                "UNSP_ENRG": [],
                            },
                        ),
                    ],
                    aggregation_patterns=[
                        GemsAggregationPattern(
                            id="annual_all_scenario", scenario=True, time_granularity=GemsTimeGranularity.YEAR
                        ),
                        GemsAggregationPattern(
                            id="hourly_per_scenario", scenario=False, time_granularity=GemsTimeGranularity.HOUR
                        ),
                    ],
                ),
                "view_storage": GemsViewLocations(
                    metrics_location=[
                        GemsMetricLocation(
                            id="area3_node",
                            metric_ids={
                                "CASHFLOW": [
                                    GemsBreakdownProperties(key="name", values=["area3_short_term_storage_st"])
                                ],
                                "LEVELS": [GemsBreakdownProperties(key="name", values=["area3_short_term_storage_st"])],
                                "P_INJECTION": [
                                    GemsBreakdownProperties(key="name", values=["area3_short_term_storage_st"])
                                ],
                                "P_WITHDRAWAL": [
                                    GemsBreakdownProperties(key="name", values=["area3_short_term_storage_st"])
                                ],
                            },
                        )
                    ],
                    aggregation_patterns=[
                        GemsAggregationPattern(
                            id="annual_all_scenario", scenario=True, time_granularity=GemsTimeGranularity.YEAR
                        ),
                        GemsAggregationPattern(
                            id="hourly_per_scenario", scenario=False, time_granularity=GemsTimeGranularity.HOUR
                        ),
                    ],
                ),
                "view_thermal": GemsViewLocations(
                    metrics_location=[
                        GemsMetricLocation(
                            id="area1_node",
                            metric_ids={
                                "GENERATION": [
                                    GemsBreakdownProperties(
                                        key="name", values=["area1_thermal_gas", "area1_thermal_nuclear"]
                                    )
                                ],
                                "MIN_GEN": [
                                    GemsBreakdownProperties(
                                        key="name", values=["area1_thermal_gas", "area1_thermal_nuclear"]
                                    )
                                ],
                                "NODU": [
                                    GemsBreakdownProperties(
                                        key="name", values=["area1_thermal_gas", "area1_thermal_nuclear"]
                                    )
                                ],
                                "NP_COST": [
                                    GemsBreakdownProperties(
                                        key="name", values=["area1_thermal_gas", "area1_thermal_nuclear"]
                                    )
                                ],
                                "PROFIT": [
                                    GemsBreakdownProperties(
                                        key="name", values=["area1_thermal_gas", "area1_thermal_nuclear"]
                                    )
                                ],
                            },
                        ),
                        GemsMetricLocation(
                            id="area2_node",
                            metric_ids={
                                "GENERATION": [
                                    GemsBreakdownProperties(
                                        key="name",
                                        values=[
                                            "area2_thermal_coal",
                                            "area2_thermal_gas",
                                            "area2_thermal_lignite",
                                            "area2_thermal_oil",
                                        ],
                                    )
                                ],
                                "MIN_GEN": [
                                    GemsBreakdownProperties(
                                        key="name",
                                        values=[
                                            "area2_thermal_coal",
                                            "area2_thermal_gas",
                                            "area2_thermal_lignite",
                                            "area2_thermal_oil",
                                        ],
                                    )
                                ],
                                "NODU": [
                                    GemsBreakdownProperties(
                                        key="name",
                                        values=[
                                            "area2_thermal_coal",
                                            "area2_thermal_gas",
                                            "area2_thermal_lignite",
                                            "area2_thermal_oil",
                                        ],
                                    )
                                ],
                                "NP_COST": [
                                    GemsBreakdownProperties(
                                        key="name",
                                        values=[
                                            "area2_thermal_coal",
                                            "area2_thermal_gas",
                                            "area2_thermal_lignite",
                                            "area2_thermal_oil",
                                        ],
                                    )
                                ],
                                "PROFIT": [
                                    GemsBreakdownProperties(
                                        key="name",
                                        values=[
                                            "area2_thermal_coal",
                                            "area2_thermal_gas",
                                            "area2_thermal_lignite",
                                            "area2_thermal_oil",
                                        ],
                                    )
                                ],
                            },
                        ),
                        GemsMetricLocation(
                            id="area3_node",
                            metric_ids={
                                "GENERATION": [
                                    GemsBreakdownProperties(
                                        key="name",
                                        values=["area3_thermal_gas", "area3_thermal_nuclear", "area3_thermal_oil"],
                                    )
                                ],
                                "MIN_GEN": [
                                    GemsBreakdownProperties(
                                        key="name",
                                        values=["area3_thermal_gas", "area3_thermal_nuclear", "area3_thermal_oil"],
                                    )
                                ],
                                "NODU": [
                                    GemsBreakdownProperties(
                                        key="name",
                                        values=["area3_thermal_gas", "area3_thermal_nuclear", "area3_thermal_oil"],
                                    )
                                ],
                                "NP_COST": [
                                    GemsBreakdownProperties(
                                        key="name",
                                        values=["area3_thermal_gas", "area3_thermal_nuclear", "area3_thermal_oil"],
                                    )
                                ],
                                "PROFIT": [
                                    GemsBreakdownProperties(
                                        key="name",
                                        values=["area3_thermal_gas", "area3_thermal_nuclear", "area3_thermal_oil"],
                                    )
                                ],
                            },
                        ),
                    ],
                    aggregation_patterns=[
                        GemsAggregationPattern(
                            id="annual_all_scenario", scenario=True, time_granularity=GemsTimeGranularity.YEAR
                        ),
                        GemsAggregationPattern(
                            id="hourly_per_scenario", scenario=False, time_granularity=GemsTimeGranularity.HOUR
                        ),
                    ],
                ),
            },
        ),
        GemsTaxonomyViews(
            taxonomy="link",
            view_ids={
                "view_link": GemsViewLocations(
                    metrics_location=[
                        GemsMetricLocation(
                            id="area1_area2_link",
                            metric_ids={
                                "CONG_FEE_ABS": [],
                                "CONG_FEE_ALG": [],
                                "CONG_PROB_DIR": [],
                                "CONG_PROB_INDIR": [],
                                "FLOW_LIN": [],
                                "HURDLE_COST": [],
                                "LOOP_FLOW": [],
                                "MARG_COST": [],
                                "UCAP_LIN": [],
                            },
                        ),
                        GemsMetricLocation(
                            id="area1_area3_link",
                            metric_ids={
                                "CONG_FEE_ABS": [],
                                "CONG_FEE_ALG": [],
                                "CONG_PROB_DIR": [],
                                "CONG_PROB_INDIR": [],
                                "FLOW_LIN": [],
                                "HURDLE_COST": [],
                                "LOOP_FLOW": [],
                                "MARG_COST": [],
                                "UCAP_LIN": [],
                            },
                        ),
                        GemsMetricLocation(
                            id="area2_area3_link",
                            metric_ids={
                                "CONG_FEE_ABS": [],
                                "CONG_FEE_ALG": [],
                                "CONG_PROB_DIR": [],
                                "CONG_PROB_INDIR": [],
                                "FLOW_LIN": [],
                                "HURDLE_COST": [],
                                "LOOP_FLOW": [],
                                "MARG_COST": [],
                                "UCAP_LIN": [],
                            },
                        ),
                    ],
                    aggregation_patterns=[
                        GemsAggregationPattern(
                            id="annual_all_scenario", scenario=True, time_granularity=GemsTimeGranularity.YEAR
                        ),
                        GemsAggregationPattern(
                            id="hourly_per_scenario", scenario=False, time_granularity=GemsTimeGranularity.HOUR
                        ),
                    ],
                )
            },
        ),
    ]

    # Ensures reading the same study once again does not raise during materialization but still collect them.
    study = read_study_api(api_config, study_id)
    output = next(iter(study.get_outputs().values()))
    views = output.as_gems_output().get_views()
    assert len(views) == 2

    # Same test for the `read_outputs_api` method
    outputs = read_outputs_api(api_config, study_id)
    output = next(iter(outputs.values()))
    views = output.as_gems_output().get_views()
    assert len(views) == 2

    # Archived output
    gems_output, _ = _import_study_with_output(api_config, tmp_path / "archived", archived_output=True)
    assert isinstance(gems_output, GemsOutput)
    assert gems_output.get_views() == []  # as the output is archived we cannot materialize any views
