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
from antares.craft.model.output.gems_output import GemsTimeGranularity
from antares.craft.service.api_services.models.base_model import APIBaseModel


class GemsBreakdownProperties(APIBaseModel):
    key: str
    values: list[str]


class GemsMetricLocation(APIBaseModel):
    id: str
    metric_ids: dict[str, list[GemsBreakdownProperties]]


class GemsAggregationPattern(APIBaseModel):
    id: str
    scenario: bool
    time_granularity: GemsTimeGranularity


class GemsViewLocations(APIBaseModel):
    metrics_location: list[GemsMetricLocation]
    aggregation_patterns: list[GemsAggregationPattern]


class GemsTaxonomyViews(APIBaseModel):
    taxonomy: str
    view_ids: dict[str, GemsViewLocations]
