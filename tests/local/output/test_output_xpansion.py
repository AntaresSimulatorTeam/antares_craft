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
import zipfile

from pathlib import Path

from antares.craft import Study
from antares.craft.model.output import (
    Output,
)
from antares.craft.service.local_services.factory import read_study_local
from tests.conftest import (
    get_xpansion_expected_output,
    get_xpansion_output_path,
    get_xpansion_sensitivity_expected_output,
)


class TestXpansionOutputReading:
    def _set_up(self, study: Study, resource: Path) -> Output:
        study_path = Path(study.path)
        # Put a real xpansion output inside the study and tests the reading method.
        with zipfile.ZipFile(resource, "r") as zf:
            zf.extractall(study_path / "output" / "xpansion_output")
        # Read the study
        study = read_study_local(study_path)
        return study.get_outputs().values().__iter__().__next__()

    def test_nominal_case(self, local_study: Study) -> None:
        output = self._set_up(local_study, get_xpansion_output_path())
        assert output.name == "xpansion_output"
        assert not output.archived

        result = output.get_xpansion_result()
        assert result == get_xpansion_expected_output()

        sensi_result = output.get_xpansion_sensitivity_result()
        assert sensi_result == get_xpansion_sensitivity_expected_output()
