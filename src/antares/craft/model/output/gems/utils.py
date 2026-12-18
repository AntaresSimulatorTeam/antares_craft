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
import re

from typing import TYPE_CHECKING, Optional

from antares.craft.exceptions.exceptions import InvalidGemsFilteredViewRequest

if TYPE_CHECKING:
    from antares.craft.model.output.gems.gems_output import (
        GemsBreakdownProperties,
        GemsMetricLocation,
        GemsViewStatistic,
    )

METRIC_ID_COL = "metric_id"
METRIC_LOCATION_COL = "metric_location"
BREAKDOWN_PROPERTIES_COL = "breakdown_properties"
VIEW_DATE_COL = "view_date"
SCENARIO_ID_COL = "scenario_id"
METRIC_VALUE_COL = "metric_value"
SCENARIO_STAT_COL = "scenario_stat"


def _check_breakdown_properties_and_metric_id_coherence(
    metric_id: str,
    existing_properties: list["GemsBreakdownProperties"],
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

        if len(breakdown_properties) != len(existing_properties):
            message = (
                f"Number of breakdown properties provided does not match the number required for metric '{metric_id}'"
            )
            raise InvalidGemsFilteredViewRequest(message)


def validate_get_single_column_arguments(
    existing_metric_locations: list["GemsMetricLocation"],
    metric_location: str,
    metric_id: str,
    scenario: bool,
    breakdown_properties: Optional[dict[str, str]] = None,
    statistic: Optional["GemsViewStatistic"] = None,
    mc_year: Optional[int] = None,
) -> None:
    if scenario and statistic is None:
        raise InvalidGemsFilteredViewRequest("Statistic must be provided when scenario is True.")
    if not scenario and mc_year is None:
        raise InvalidGemsFilteredViewRequest("Monte Carlo year must be provided when scenario is False.")
    if mc_year is not None:
        if mc_year < 1:
            raise InvalidGemsFilteredViewRequest(f"Monte Carlo year '{mc_year}' is invalid. Must be 1-based.")
        if statistic is not None:
            raise InvalidGemsFilteredViewRequest("Cannot provide both mc_year and statistic")

    metric_loc = next((ml for ml in existing_metric_locations if ml.id == metric_location), None)
    if metric_loc is None:
        raise InvalidGemsFilteredViewRequest(f"Metric location '{metric_location}' not found.")
    if metric_id not in metric_loc.metric_ids:
        raise InvalidGemsFilteredViewRequest(
            f"Metric ID '{metric_id}' not found in metric location '{metric_location}'."
        )
    existing_bk_props = metric_loc.metric_ids[metric_id]
    _check_breakdown_properties_and_metric_id_coherence(metric_id, existing_bk_props, breakdown_properties)


_PROPERTIES_REGEX = re.compile(r"\{\s*\((.*)\)\s*\}", re.DOTALL)  # '{(' ... ')}'
_PAIR_SEPARATOR_REGEX = re.compile(r"\)\s*,\s*\(")  # '), ('
_KEY_VALUE_REGEX = re.compile(r"([^,]+),(.*)", re.DOTALL)  # 'key, value' (value may contain commas/parentheses)


def parse_breakdown_properties(content: str) -> dict[str, str]:
    """
    Assumes the content is a string representing breakdown properties enclosed in curly braces.
    Such as `{(key1,value1),(key2,value2)}` or '{}'.
    Returns a dictionary where each key-value pair is extracted from the content.
    Such as {"key1": "value1", "key2": "value2"} or {}.

    Raises:
        ValueError: if the content does not follow the expected pattern.
    """
    content = content.strip()
    if content in ("", "{}"):
        return {}

    match = _PROPERTIES_REGEX.fullmatch(content)
    if not match:
        raise ValueError(f"Invalid breakdown properties, expected '{{(key, value), ...}}': {content}")

    result: dict[str, str] = {}
    for pair in _PAIR_SEPARATOR_REGEX.split(match.group(1)):
        key_value = _KEY_VALUE_REGEX.fullmatch(pair)
        if not key_value:
            raise ValueError(f"Invalid breakdown property, expected '(key, value)': ({pair})")
        result[key_value.group(1).strip()] = key_value.group(2).strip()
    return result
