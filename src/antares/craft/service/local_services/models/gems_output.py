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

from pydantic import AliasPath, ConfigDict, Field

from antares.craft.model.output.gems.gems_output import (
    GemsAggregationPattern,
    GemsTimeGranularity,
)
from antares.craft.service.local_services.models.base_model import LocalBaseModel
from antares.craft.tools.alias_generators import to_kebab


class _GemsViewConfigAggregationPattern(LocalBaseModel, alias_generator=to_kebab):
    id: str
    scenario: bool
    time_granularity: GemsTimeGranularity


class GemsViewConfigLocal(LocalBaseModel, alias_generator=to_kebab):
    model_config = ConfigDict(extra="ignore")

    id: str
    taxonomy_category: str = Field(validation_alias=AliasPath("scope", "location", "taxonomy-category"))
    aggregations_patterns: list[GemsAggregationPattern]
