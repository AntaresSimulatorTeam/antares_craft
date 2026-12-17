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
from dataclasses import dataclass
from enum import Enum
from typing import TYPE_CHECKING

from typing_extensions import override

from antares.craft.exceptions.exceptions import OutputDowncastingError
from antares.craft.model.output.output import Output
from antares.craft.service.base_services import BaseOutputService

if TYPE_CHECKING:
    from antares.craft.model.output.antares_output import AntaresOutput


class GemsTimeGranularity(Enum):
    HOUR = "hour"
    DAY = "day"
    WEEK = "week"
    MONTH = "month"
    YEAR = "year"


@dataclass(frozen=True)
class GemsBreakdownProperties:
    key: str
    values: list[str]


@dataclass(frozen=True)
class GemsMetricLocation:
    id: str
    metric_ids: dict[str, list[GemsBreakdownProperties]]


@dataclass(frozen=True)
class GemsAggregationPattern:
    id: str
    scenario: bool
    time_granularity: GemsTimeGranularity


@dataclass(frozen=True)
class GemsViewLocations:
    metrics_location: list[GemsMetricLocation]
    aggregation_patterns: list[GemsAggregationPattern]


@dataclass(frozen=True)
class GemsTaxonomyViews:
    taxonomy: str
    view_ids: dict[str, GemsViewLocations]


class GemsOutput(Output):
    """
    Output in the GEMS format, with view config and business views
    """

    def __init__(self, name: str, archived: bool, output_service: BaseOutputService, views: list[GemsTaxonomyViews]):
        super().__init__(name, archived, output_service)
        self._views = views

    @override
    def as_gems_output(self) -> "GemsOutput":
        return self

    @override
    def as_antares_output(self) -> "AntaresOutput":
        raise OutputDowncastingError(self.name, self.__class__.__name__)

    def get_views_manifest(self) -> list[GemsTaxonomyViews]:
        return self._views
