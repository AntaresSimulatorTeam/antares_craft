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
from unittest.mock import patch

import polars as pl

from polars import testing

from antares.craft import GemsTimeGranularity, Study
from antares.craft.exceptions.exceptions import GemsViewFilteringError
from antares.craft.service.local_services.factory import read_study_local
from tests.conftest import ASSETS_DIR, get_expected_gems_views, get_gems_output_path


class TestGemsOutput:
    def test_unarchived_output(self, local_study: Study) -> None:
        study_path = Path(local_study.path)
        output_path = study_path / "output" / "20250724-1040eco"
        with zipfile.ZipFile(get_gems_output_path()) as zf:
            zf.extractall(output_path)

        outputs = read_study_local(study_path).get_outputs()
        assert len(outputs) == 1
        output = next(iter(outputs.values())).as_gems_output()
        assert not output.archived
        views = output.get_views_manifest()
        assert len(views) == 2
        assert views == get_expected_gems_views()

    def test_archived_output(self, local_study: Study) -> None:
        study_path = Path(local_study.path)
        output_path = study_path / "output"
        shutil.copy(get_gems_output_path(), output_path / "gems_output.zip")

        outputs = read_study_local(study_path).get_outputs()
        assert len(outputs) == 1
        output = next(iter(outputs.values())).as_gems_output()
        assert output.archived
        assert output.get_views_manifest() == []  # as the output is archived

    def test_views_are_not_materialized_for_existing_output(self, local_study: Study) -> None:
        """
        For performance issue, we do not want to materialize views for outputs that already exist in memory.
        This case only occurs when the user launches a simulation on a study already containing outputs in memory.
        """
        study_path = Path(local_study.path)
        output_path = study_path / "output" / "20250724-1040eco"
        with zipfile.ZipFile(get_gems_output_path()) as zf:
            zf.extractall(output_path)

        study = read_study_local(study_path)
        current_outputs = dict(study.get_outputs())
        assert len(current_outputs) == 1

        mock_path = "antares.craft.service.local_services.services.study.extract_gems_views"
        study_service = study._study_service

        # The output already exists in memory: no materialization should occur
        with patch(mock_path) as mocked_extract:
            study_service.read_outputs(current_outputs)
            study._read_outputs()
            mocked_extract.assert_not_called()

        # Sanity check: a new output (not passed as argument) triggers the materialization
        with patch(mock_path, return_value=[]) as mocked_extract:
            study_service.read_outputs({})
            mocked_extract.assert_called_once()

    def test_get_filtered_views(self, local_study: Study) -> None:
        study_path = Path(local_study.path)
        output_path = study_path / "output" / "20250724-1040eco"
        with zipfile.ZipFile(get_gems_output_path()) as zf:
            zf.extractall(output_path)

        outputs = read_study_local(study_path).get_outputs()
        assert len(outputs) == 1
        output = next(iter(outputs.values())).as_gems_output()
        assert not output.archived

        # Asking without any filter
        lf = output.get_filtered_view("view_area", GemsTimeGranularity.YEAR, True)
        assert isinstance(lf, pl.LazyFrame)
        df = lf.collect(engine="streaming")
        assert df.shape == (468, 7)
        expected_file_path = ASSETS_DIR / "expected_view.parquet"
        testing.assert_frame_equal(df, pl.read_parquet(expected_file_path))

        # Asking with a metric location filter
        lf = output.get_filtered_view("view_area", GemsTimeGranularity.YEAR, True, metric_locations=["area1_node"])
        df = lf.collect(engine="streaming")
        assert df.shape == (152, 7)
        assert df["metric_location"].unique().to_list() == ["area1_node"]

        # Asking with a metric id filter
        lf = output.get_filtered_view("view_area", GemsTimeGranularity.YEAR, True, metric_ids=["LOLD"])
        df = lf.collect(engine="streaming")
        assert df.shape == (12, 7)
        assert df["metric_id"].unique().to_list() == ["LOLD"]

        # Asking with both metric location and metric id filters
        lf = output.get_filtered_view(
            "view_area", GemsTimeGranularity.YEAR, True, metric_locations=["area1_node"], metric_ids=["LOLD"]
        )
        df = lf.collect(engine="streaming")
        assert df.shape == (4, 7)
        assert df["metric_location"].unique().to_list() == ["area1_node"]
        assert df["metric_id"].unique().to_list() == ["LOLD"]

        # Asking for Monte Carlo years with scenario=False
        lf = output.get_filtered_view("view_area", GemsTimeGranularity.HOUR, False, mc_years=[1])
        df = lf.collect(engine="streaming")
        assert df.shape == (342, 7)
        assert df["scenario_id"].unique().to_list() == [0]  # 1-based

        ##########################
        # Error cases
        ##########################

        # Unknown view
        with pytest.raises(GemsViewFilteringError, match="View 'fake_view' not found in output '20250724-1040eco'"):
            output.get_filtered_view("fake_view", GemsTimeGranularity.HOUR, True)

        # Unknown aggregation on an existing view
        with pytest.raises(GemsViewFilteringError, match="not found in view 'view_area'"):
            output.get_filtered_view("view_area", GemsTimeGranularity.HOUR, True)

        # Unknown metric location
        with pytest.raises(GemsViewFilteringError, match="Location 'fake metric' not found in view 'view_area'"):
            output.get_filtered_view("view_area", GemsTimeGranularity.YEAR, True, metric_locations=["fake metric"])

        # Unknown metric id
        with pytest.raises(GemsViewFilteringError, match="Metric ID 'fake metric' not found in view 'view_area'"):
            output.get_filtered_view("view_area", GemsTimeGranularity.YEAR, True, metric_ids=["fake metric"])

        # Unknown pair (metric location, metric id)
        with pytest.raises(
            GemsViewFilteringError,
            match="Metric ID 'STS_INJECTION' not found in location 'area1_node' of view 'view_area'",
        ):
            output.get_filtered_view(
                "view_area",
                GemsTimeGranularity.YEAR,
                True,
                metric_locations=["area1_node"],
                metric_ids=["STS_INJECTION"],
            )

        # Asking for mc_years with scenario=True
        with pytest.raises(GemsViewFilteringError, match="Monte Carlo years cannot be selected with scenario=True"):
            output.get_filtered_view("view_area", GemsTimeGranularity.YEAR, True, mc_years=[1])

        # Asking for mc_years with mc_year = 0
        with pytest.raises(GemsViewFilteringError, match="Monte Carlo year '0' is invalid. Must be 1-based."):
            output.get_filtered_view("view_area", GemsTimeGranularity.HOUR, False, mc_years=[0, 1])
