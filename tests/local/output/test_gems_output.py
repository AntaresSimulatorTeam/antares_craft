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
        views = output.get_views()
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
        assert output.get_views() == []  # as the output is archived
