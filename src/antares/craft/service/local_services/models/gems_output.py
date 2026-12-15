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
from typing import Any

from pydantic import AliasPath, Field

from antares.craft.model.output.gems_output import (
    GemsAggregationPattern,
    GemsBreakdownProperties,
    GemsMetricLocation,
    GemsTaxonomyViews,
    GemsTimeGranularity,
    GemsViewLocations,
)
from antares.craft.service.api_services.models.base_model import APIBaseModel
from antares.craft.service.local_services.models.base_model import LocalBaseModel


class GemsBreakdownPropertiesAPI(APIBaseModel):
    key: str
    values: list[str]


class GemsMetricLocationAPI(APIBaseModel):
    id: str
    metric_ids: dict[str, list[GemsBreakdownPropertiesAPI]]


class GemsAggregationPatternAPI(APIBaseModel):
    id: str
    scenario: bool
    time_granularity: GemsTimeGranularity


class GemsViewLocationsAPI(APIBaseModel):
    metrics_location: list[GemsMetricLocationAPI]
    aggregation_patterns: list[GemsAggregationPatternAPI]


class GemsTaxonomyViewsAPI(APIBaseModel):
    taxonomy: str
    view_ids: dict[str, GemsViewLocationsAPI]


def parse_gems_taxonomy_views_api(data: list[dict[str, Any]]) -> list[GemsTaxonomyViews]:
    result = []
    for item in data:
        api_model = GemsTaxonomyViewsAPI.model_validate(item)
        view_ids = {}
        for view_id, view_locations in api_model.view_ids.items():
            # Metric locations
            user_metric_locations = []
            for metric_location in view_locations.metrics_location:
                metric_ids = {}
                for metric_id, breakdown_properties in metric_location.metric_ids.items():
                    metric_ids[metric_id] = [
                        GemsBreakdownProperties(key=bk_property.key, values=bk_property.values)
                        for bk_property in breakdown_properties
                    ]
                user_metric_locations.append(GemsMetricLocation(id=metric_location.id, metric_ids=metric_ids))

            # Full view location object
            view_ids[view_id] = GemsViewLocations(
                metrics_location=user_metric_locations,
                aggregation_patterns=[
                    GemsAggregationPattern(
                        id=pattern.id, scenario=pattern.scenario, time_granularity=pattern.time_granularity
                    )
                    for pattern in view_locations.aggregation_patterns
                ],
            )

        result.append(GemsTaxonomyViews(taxonomy=api_model.taxonomy, view_ids=view_ids))

    return result


class _GemsViewConfigAggregationPattern(LocalBaseModel):
    id: str
    scenario: bool
    time_granularity: GemsTimeGranularity


class GemsViewConfigLocal(LocalBaseModel):
    id: str
    taxonomy_category: str = Field(validation_alias=AliasPath("scope", "location", "taxonomy-category"))
    aggregations_patterns: list[GemsAggregationPattern]
