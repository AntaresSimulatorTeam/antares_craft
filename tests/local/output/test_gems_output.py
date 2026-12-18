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

from antares.craft import GemsTimeGranularity, GemsViewStatistic, Study
from antares.craft.exceptions.exceptions import GemsViewFilteringError, InvalidGemsFilteredViewRequest
from antares.craft.service.local_services.factory import read_study_local
from tests.common import check_get_filtered_view_method
from tests.conftest import get_expected_gems_views, get_gems_output_path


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

        check_get_filtered_view_method(output)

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

        ##########################
        # Error cases for the `get_single_column` method
        ##########################
        filtered_view = output.get_filtered_view("view_area", GemsTimeGranularity.HOUR, False)

        # Unknown metric location
        with pytest.raises(InvalidGemsFilteredViewRequest, match="Metric location 'fake_metric_location' not found."):
            filtered_view.get_single_column("fake_metric_location", "LOLD", mc_year=1)

        # Unknown metric id
        with pytest.raises(
            InvalidGemsFilteredViewRequest, match="Metric ID 'fake metric' not found in metric location 'area1_node'."
        ):
            filtered_view.get_single_column("area1_node", "fake metric", mc_year=1)

        # Wrong MC year
        with pytest.raises(InvalidGemsFilteredViewRequest, match="Monte Carlo year '0' is invalid. Must be 1-based."):
            filtered_view.get_single_column("area1_node", "LOLD", mc_year=0)

        # Forgetting MC year while scenario = False
        with pytest.raises(
            InvalidGemsFilteredViewRequest, match="Monte Carlo year must be provided when scenario is False."
        ):
            filtered_view.get_single_column("area1_node", "LOLD")

        # Asking for statistic and MC year at the same time
        with pytest.raises(InvalidGemsFilteredViewRequest, match="Cannot provide both mc_year and statistic"):
            filtered_view.get_single_column("area1_node", "LOLD", mc_year=1, statistic=GemsViewStatistic.EXP)

        # Metric id existing but not for the given location
        with pytest.raises(
            InvalidGemsFilteredViewRequest, match="Metric ID 'STS_INJECTION' not found in metric location 'area1_node'."
        ):
            filtered_view.get_single_column("area1_node", "STS_INJECTION", mc_year=1)

        # Giving breakdown_properties when the metric_id does not have any
        with pytest.raises(
            InvalidGemsFilteredViewRequest,
            match="breakdown properties were given for metric 'LOLD' but it does not have any",
        ):
            filtered_view.get_single_column("area1_node", "LOLD", mc_year=1, breakdown_properties={"key": "value"})

        # Forgetting breakdown_properties when the metric_id requires them
        with pytest.raises(
            InvalidGemsFilteredViewRequest,
            match="No breakdown properties were given for metric 'DTG_BY_TECHNOLOGY' even if they are mandatory for it",
        ):
            filtered_view.get_single_column("area1_node", "DTG_BY_TECHNOLOGY", mc_year=1)

        # Wrong breakdown_properties key
        with pytest.raises(
            InvalidGemsFilteredViewRequest,
            match="breakdown property 'wrong_key' is not defined in the metric 'DTG_BY_TECHNOLOGY'",
        ):
            filtered_view.get_single_column(
                "area1_node", "DTG_BY_TECHNOLOGY", mc_year=1, breakdown_properties={"wrong_key": "value"}
            )

        # Wrong breakdown_properties value
        with pytest.raises(
            InvalidGemsFilteredViewRequest,
            match="breakdown property value 'wrong_value' does not exist for key 'technology' and metric 'DTG_BY_TECHNOLOGY'",
        ):
            filtered_view.get_single_column(
                "area1_node", "DTG_BY_TECHNOLOGY", mc_year=1, breakdown_properties={"technology": "wrong_value"}
            )

        # Forgetting statistic while scenario = True
        filtered_view = output.get_filtered_view("view_area", GemsTimeGranularity.YEAR, True)
        with pytest.raises(InvalidGemsFilteredViewRequest, match="Statistic must be provided when scenario is True."):
            filtered_view.get_single_column("area1_node", "LOLD")

        # Asking for MC year while scenario = True
        with pytest.raises(InvalidGemsFilteredViewRequest, match="Cannot provide both mc_year and statistic"):
            filtered_view.get_single_column("area1_node", "LOLD", mc_year=1, statistic=GemsViewStatistic.EXP)
