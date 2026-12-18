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

import polars as pl

from polars import testing

from antares.craft import GemsOutput, GemsTimeGranularity, GemsViewStatistic
from tests.conftest import ASSETS_DIR


def check_get_filtered_view_method(output: GemsOutput) -> None:
    # Asking without any filter
    filtered_view = output.get_filtered_view("view_area", GemsTimeGranularity.YEAR, True)
    assert isinstance(filtered_view.data, pl.LazyFrame)
    df = filtered_view.collect_as_dataframe()
    assert df.shape == (468, 7)
    expected_file_path = ASSETS_DIR / "expected_view.parquet"
    testing.assert_frame_equal(df, pl.read_parquet(expected_file_path))

    # Asking with a metric location filter
    filtered_view = output.get_filtered_view(
        "view_area", GemsTimeGranularity.YEAR, True, metric_locations=["area1_node"]
    )
    df = filtered_view.collect_as_dataframe()
    assert df.shape == (152, 7)
    assert df["metric_location"].unique().to_list() == ["area1_node"]

    # Asking with a metric id filter
    filtered_view = output.get_filtered_view("view_area", GemsTimeGranularity.YEAR, True, metric_ids=["LOLD"])
    df = filtered_view.collect_as_dataframe()
    assert df.shape == (12, 7)
    assert df["metric_id"].unique().to_list() == ["LOLD"]

    # Asking with both metric location and metric id filters
    filtered_view = output.get_filtered_view(
        "view_area", GemsTimeGranularity.YEAR, True, metric_locations=["area1_node"], metric_ids=["LOLD"]
    )
    df = filtered_view.collect_as_dataframe()
    assert df.shape == (4, 7)
    assert df["metric_location"].unique().to_list() == ["area1_node"]
    assert df["metric_id"].unique().to_list() == ["LOLD"]

    # Asking for Monte Carlo years with scenario=False
    filtered_view = output.get_filtered_view("view_area", GemsTimeGranularity.HOUR, False, mc_years=[1])
    df = filtered_view.collect_as_dataframe()
    assert df.shape == (342, 7)
    assert df["scenario_id"].unique().to_list() == [0]  # 1-based

    ##########################
    # Tests concerning the `get_single_column` method
    ##########################

    filtered_view = output.get_filtered_view("view_area", GemsTimeGranularity.YEAR, True)
    column = filtered_view.get_single_column("area1_node", "LOLD", statistic=GemsViewStatistic.EXP)
    assert isinstance(column, pl.Series)
    assert column.to_list() == [671.5]

    # With breakdown properties
    column = filtered_view.get_single_column(
        "area1_node", "DTG_BY_TECHNOLOGY", breakdown_properties={"technology": "gas"}, statistic=GemsViewStatistic.STD
    )
    assert column.to_list() == [9476.5]

    # On a view that has more than one row
    filtered_view = output.get_filtered_view("view_area", GemsTimeGranularity.HOUR, False)
    column = filtered_view.get_single_column("area3_node", "NODU", mc_year=1)
    assert column.to_list() == [3.0, 1.0, 1.0]
