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

from antares.craft import APIconf, create_study_local, import_study_api
from antares.craft.model.output.gems_output import GemsOutput
from tests.conftest import get_gems_output_path


def _import_study_with_output(api_config: APIconf, tmp_path: Path, archived_output: bool) -> GemsOutput:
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
    return output.as_gems_output()


def handle_gems_outputs_part(api_config: APIconf, tmp_path: Path) -> None:
    # Unarchived output
    gems_output = _import_study_with_output(api_config, tmp_path / "unarchived", archived_output=False)
    assert isinstance(gems_output, GemsOutput)

    # Archived output
    gems_output = _import_study_with_output(api_config, tmp_path / "archived", archived_output=True)
    assert isinstance(gems_output, GemsOutput)
