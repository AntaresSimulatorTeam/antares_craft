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
from antares.craft.model.output.gems.utils import (
    BREAKDOWN_PROPERTIES_COL,
    METRIC_ID_COL,
    METRIC_LOCATION_COL,
    METRIC_VALUE_COL,
    SCENARIO_ID_COL,
    SCENARIO_STAT_COL,
    VIEW_DATE_COL,
    parse_breakdown_properties,
    validate_get_single_column_arguments,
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


@dataclass(frozen=True)
class GemsFilteredView:
    data: pl.LazyFrame
    _metric_locations: list[GemsMetricLocation]
    _scenario: bool

    def collect_as_dataframe(self) -> pl.DataFrame:
        return self.data.collect(engine="streaming")

    def get_single_column(
        self,
        metric_location: str,
        metric_id: str,
        breakdown_properties: Optional[dict[str, str]] = None,
        statistic: Optional[GemsViewStatistic] = None,
        mc_year: Optional[int] = None,
    ) -> pl.Series:
        """
        Returns a polars Series representing one single column from the filtered GEMS view data.

        Args:
            metric_location: The ID of the metric location to retrieve.
            metric_id: The ID of the metric to retrieve.
            breakdown_properties: Optional dictionary of breakdown properties to filter by. Mandatory if the `metric_id` has some.
            statistic: Optional statistic to retrieve (e.g., EXP, STD, MIN, MAX). Mandatory if scenario is True.
            mc_year: Optional Monte Carlo year to filter by. Mandatory if scenario is False.

        Returns:
            A `pl.Series` containing the requested column data.
        """
        validate_get_single_column_arguments(
            existing_metric_locations=self._metric_locations,
            metric_location=metric_location,
            metric_id=metric_id,
            scenario=self._scenario,
            breakdown_properties=breakdown_properties,
            statistic=statistic,
            mc_year=mc_year,
        )

        predicate = (pl.col(METRIC_LOCATION_COL) == metric_location) & (pl.col(METRIC_ID_COL) == metric_id)
        if mc_year:
            predicate &= pl.col(SCENARIO_ID_COL) == mc_year - 1
        if statistic:
            predicate &= pl.col(SCENARIO_STAT_COL) == statistic.value

        df = self.data.filter(predicate).collect(engine="streaming")

        if breakdown_properties:
            df = df.filter(
                pl.col(BREAKDOWN_PROPERTIES_COL).map_elements(
                    lambda raw_props: parse_breakdown_properties(raw_props) == breakdown_properties,
                    return_dtype=pl.Boolean,
                )
            )

        column_keys = [METRIC_ID_COL, BREAKDOWN_PROPERTIES_COL, SCENARIO_STAT_COL]
        columns = df.select(column_keys).unique().sort(BREAKDOWN_PROPERTIES_COL, METRIC_ID_COL)
        matrix = (
            df.join(columns.with_row_index("position"), on=column_keys, nulls_equal=True)
            .pivot(on="position", index=VIEW_DATE_COL, values=METRIC_VALUE_COL)
            .sort(VIEW_DATE_COL)
            .select(str(i) for i in range(columns.height))
        )

        nb_cols = matrix.shape[1]
        if nb_cols != 1:
            raise InvalidGemsFilteredViewRequest(f"Expected a single column in the filtered view, but got {nb_cols}.")
        return matrix[:, 0]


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
