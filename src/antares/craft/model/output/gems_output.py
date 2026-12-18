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
from typing import TYPE_CHECKING, Optional

import polars as pl

from typing_extensions import override

from antares.craft.exceptions.exceptions import (
    GemsViewFilteringError,
    InvalidGemsFilteredViewRequest,
    OutputDowncastingError,
)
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


class GemsViewStatistic(Enum):
    EXP = "exp"
    STD = "std"
    MIN = "min"
    MAX = "max"


def _check_breakdown_properties_and_metric_id_coherence(
    metric_id: str,
    existing_properties: list[GemsBreakdownProperties],
    breakdown_properties: dict[str, str] | None = None,
) -> None:
    if breakdown_properties and not existing_properties:
        message = f"breakdown properties were given for metric '{metric_id}' but it does not have any"
        raise InvalidGemsFilteredViewRequest(message)

    if not breakdown_properties and existing_properties:
        message = f"No breakdown properties were given for metric '{metric_id}' even if they are mandatory for it"
        raise InvalidGemsFilteredViewRequest(message)

    if breakdown_properties:
        for key, value in breakdown_properties.items():
            existing_prop = next((prop for prop in existing_properties if prop.key == key), None)
            if not existing_prop:
                raise InvalidGemsFilteredViewRequest(
                    f"breakdown property '{key}' is not defined in the metric '{metric_id}'"
                )
            if value not in existing_prop.values:
                message = f"breakdown property value '{value}' does not exist for key '{key}' and metric '{metric_id}'"
                raise InvalidGemsFilteredViewRequest(message)


@dataclass(frozen=True)
class GemsFilteredView:
    data: pl.LazyFrame
    _metric_locations: list[GemsMetricLocation]
    _scenario: bool

    def get_one_column(
        self,
        metric_location: str,
        metric_id: str,
        breakdown_properties: Optional[dict[str, str]] = None,
        statistic: Optional[GemsViewStatistic] = None,
        mc_year: Optional[int] = None,
    ) -> pl.Series:
        """
        TODO: Add docstring
        Args:
            metric_location: The ID of the metric location to retrieve.
            metric_id: The ID of the metric to retrieve.
            breakdown_properties: Optional dictionary of breakdown properties to filter by. Mandatory if the `metric_id` has some.
            statistic: Optional statistic to retrieve (e.g., EXP, STD, MIN, MAX). Mandatory if scenario is True.
            mc_year: Optional Monte Carlo year to filter by. Mandatory if scenario is False.

        Returns:
            A `pl.Series` containing the requested column data.
        """
        if self._scenario and statistic is None:
            raise InvalidGemsFilteredViewRequest("Statistic must be provided when scenario is True.")
        if not self._scenario and mc_year is None:
            raise InvalidGemsFilteredViewRequest("Monte Carlo year must be provided when scenario is False.")
        if mc_year is not None:
            if mc_year < 1:
                raise InvalidGemsFilteredViewRequest(f"Monte Carlo year '{mc_year}' is invalid. Must be 1-based.")
            if statistic is not None:
                raise InvalidGemsFilteredViewRequest("Cannot provide both mc_year and statistic")

        metric_loc = next((ml for ml in self._metric_locations if ml.id == metric_location), None)
        if metric_loc is None:
            raise InvalidGemsFilteredViewRequest(f"Metric location '{metric_location}' not found.")
        if metric_id not in metric_loc.metric_ids:
            raise InvalidGemsFilteredViewRequest(
                f"Metric ID '{metric_id}' not found in metric location '{metric_location}'."
            )
        existing_bk_props = metric_loc.metric_ids[metric_id]
        _check_breakdown_properties_and_metric_id_coherence(metric_id, existing_bk_props, breakdown_properties)

        # todo: now we know everything is fine so we can collect the data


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
        """
        Get the manifest of all views available in this GEMS output.
        Allows users to inspect what are the available views in this GEMS output and what are their content.

        Returns:
            A list of `GemsTaxonomyViews` representing the available views.
        """
        return self._views

    def get_filtered_view(
        self,
        view_id: str,
        time_granularity: GemsTimeGranularity,
        scenario: bool,
        metric_locations: Optional[list[str]] = None,
        metric_ids: Optional[list[str]] = None,
        mc_years: Optional[list[int]] = None,
    ) -> GemsFilteredView:
        """
        Filter the asked view data based on the provided criteria.
        Args:
            view_id: ID of the view to get.
            time_granularity: Time granularity of the aggregation pattern.
            scenario: If true, the statistics across Monte Carlo years (pattern with `scenario: true`).
            metric_locations: Exact `metric_location` values to keep, all if empty.
            metric_ids: Exact `metric_id` values to keep, all if empty.
            mc_years: 1-based Monte Carlo years to keep, all if empty. Cannot be given with `scenario=True`.

        Returns:
            A dataclass containing a LazyFrame with methods to manipulate and collect the filtered view data.
            To access its actual data as a DataFrame, you need to call `.collect()` on the LazyFrame.
            You can also continue filtering or transforming the LazyFrame before collecting it.

        """
        if scenario and mc_years:
            raise GemsViewFilteringError(message="Monte Carlo years cannot be selected with scenario=True")

        for mc_year in mc_years or []:
            if mc_year < 1:
                raise GemsViewFilteringError(message=f"Monte Carlo year '{mc_year}' is invalid. Must be 1-based.")

        view = next((taxonomy.view_ids[view_id] for taxonomy in self._views if view_id in taxonomy.view_ids), None)
        if view is None:
            raise GemsViewFilteringError(f"View '{view_id}' not found in output '{self.name}'")

        lf = self._output_service.get_filtered_view(
            output_id=self.name,
            view=view,
            view_id=view_id,
            time_granularity=time_granularity,
            scenario=scenario,
            metric_locations=metric_locations,
            metric_ids=metric_ids,
            mc_years=mc_years,
        )
        return GemsFilteredView(data=lf, _metric_locations=view.metrics_location, _scenario=scenario)
