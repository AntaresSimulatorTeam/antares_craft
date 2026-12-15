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

import json

from pathlib import Path
from typing import Any, cast

import yaml

from typing_extensions import override

from antares.craft.tools.serde_local.ini_reader import IReader
from antares.craft.tools.serde_local.ini_writer import IniWriter


class YAMLReader(IReader):
    """
    YAML file reader.
    """

    @override
    def read(self, path: Any, **kwargs: Any) -> dict[str, Any]:
        content: str | bytes

        if isinstance(path, (Path, str)):
            try:
                with open(path, encoding="utf-8") as f:
                    content = f.read()
            except FileNotFoundError:
                # If the file is missing, an empty dictionary is returned,
                # to mimic the behavior of `configparser.ConfigParser`.
                return {}

        elif hasattr(path, "read"):
            with path:
                content = path.read()

        else:  # pragma: no cover
            raise TypeError(repr(type(path)))

        try:
            return cast(dict[str, Any], yaml.safe_load(content))
        except json.JSONDecodeError as exc:
            err_msg = f"Failed to parse YAML file '{path}'"
            raise ValueError(err_msg) from exc


class YAMLWriter(IniWriter):
    """
    YAML file writer.
    """

    @override
    def write(self, data: dict[str, Any], path: Path) -> None:
        with open(path, "w", encoding="utf-8") as fh:
            yaml.safe_dump(data, fh)
