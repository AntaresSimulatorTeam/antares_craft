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
from unittest.mock import patch

from antares.craft import Study
from antares.craft.service.local_services.factory import read_study_local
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
