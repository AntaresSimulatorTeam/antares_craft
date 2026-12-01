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

from typing_extensions import override

from antares.craft.config.local_configuration import LocalConfiguration
from antares.craft.exceptions.exceptions import UserResourcesCreationError, UserResourcesRetrievalError
from antares.craft.service.base_services import BaseUserResourcesService


class UserResourcesLocalService(BaseUserResourcesService):
    def __init__(self, config: LocalConfiguration, study_name: str):
        self.config = config
        self._study_name = study_name
        self._user_path = self.config.study_path / "user"

    @property
    @override
    def study_id(self) -> str:
        return self._study_name

    def _check_user_resource_path(self, relative_path: Path) -> Path:
        resource_path = (self._user_path / relative_path).resolve()
        # Ensures the path isn't transversal
        if not resource_path.is_relative_to(self._user_path):
            raise UserResourcesCreationError(f"Path {relative_path} is not located in the user directory")
        # Ensures the path isn't in the `expansion` folder
        if resource_path.is_relative_to(self._user_path / "expansion"):
            raise UserResourcesCreationError(f"Path {relative_path} is located inside the expansion directory")
        return resource_path

    @override
    def add_resource(self, relative_path: Path, content: bytes) -> None:
        resource_path = self._check_user_resource_path(relative_path)
        # Write the resource content
        resource_path.parent.mkdir(parents=True, exist_ok=True)
        resource_path.write_bytes(content)

    @override
    def get_resource(self, relative_path: Path) -> bytes:
        resource_path = self._check_user_resource_path(relative_path)
        if not resource_path.exists():
            raise UserResourcesRetrievalError(f"Path '{relative_path}' does not exist")
        if resource_path.is_dir():
            raise UserResourcesRetrievalError(f"Path '{relative_path}' is a directory")
        return resource_path.read_bytes()
