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
from enum import StrEnum
from typing import TYPE_CHECKING

from typing_extensions import override

from antares.craft.exceptions.exceptions import OutputDowncastingError
from antares.craft.model.output.output import Output
from antares.craft.service.base_services import BaseOutputService

if TYPE_CHECKING:
    from antares.craft.model.output.antares_output import AntaresOutput


class GemsTimeGranularity(StrEnum):
    HOUR = "hour"
    DAY = "day"
    WEEK = "week"
    MONTH = "month"
    YEAR = "year"


class GemsOutput(Output):
    """
    Output in the GEMS format, with view config and business views
    """

    def __init__(self, name: str, archived: bool, output_service: BaseOutputService):
        super().__init__(name, archived, output_service)
        # todo: add the materialization class here.

    @override
    def as_gems_output(self) -> "GemsOutput":
        return self

    @override
    def as_antares_output(self) -> "AntaresOutput":
        raise OutputDowncastingError(self.name, self.__class__.__name__)
