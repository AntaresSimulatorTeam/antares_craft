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
from typing import Optional

import pandas as pd
import polars as pl

from typing_extensions import override

from antares.craft import GemsTimeGranularity
from antares.craft.config.local_configuration import LocalConfiguration
from antares.craft.exceptions.exceptions import (
    GemsViewFilteringError,
    OutputDataRetrievalError,
    OutputRawFileContentRetrievalError,
    XpansionOutputParsingError,
)
from antares.craft.model.output.antares_output import AggregationEntry, Frequency
from antares.craft.model.output.gems_output import GemsTaxonomyViews
from antares.craft.model.output.output import XpansionResult, XpansionSensitivityResult
from antares.craft.service.base_services import BaseOutputService
from antares.craft.service.local_services.services.output.gems.common import (
    METRIC_ID_COL,
    METRIC_LOCATION_COL,
    SCENARIO_ID_COL,
    find_pattern,
    find_view,
    get_business_views_file,
    scan_view_rows,
)
from antares.craft.service.local_services.services.output.output_aggregation import AggregatorManager, export_df_chunks
from antares.craft.service.output_matrix_parsing import read_output_matrix
from antares.craft.service.utils import read_ts_numbers_file
from antares.craft.service.xpansion_output_parsing import parse_xpansion_out_json, parse_xpansion_sensitivity_out_json


def _predicate(
    metric_locations: Optional[list[str]] = None,
    mc_years: Optional[list[int]] = None,
    metric_ids: Optional[list[str]] = None,
) -> pl.Expr:
    predicate = pl.lit(True)
    if metric_locations:
        predicate &= pl.col(METRIC_LOCATION_COL).is_in(metric_locations)
    if mc_years:
        predicate &= pl.col(SCENARIO_ID_COL).is_in([mc_year - 1 for mc_year in mc_years])
    if metric_ids:
        predicate &= pl.col(METRIC_ID_COL).is_in(metric_ids)
    return predicate


class OutputLocalService(BaseOutputService):
    def __init__(self, config: LocalConfiguration, study_name: str) -> None:
        self.config = config
        self.study_name = study_name

    @override
    def get_matrix(self, output_id: str, file_path: str, frequency: Frequency) -> pd.DataFrame:
        full_path = self.config.study_path / "output" / output_id / "economy" / f"{file_path}.txt"
        return read_output_matrix(full_path, frequency)

    @override
    def aggregate_values(
        self, output_id: str, aggregation_entry: AggregationEntry, object_type: str, mc_type: str
    ) -> pd.DataFrame:
        type_ids = aggregation_entry.type_ids or []
        columns_names = aggregation_entry.columns_names or []
        mc_years = [int(mc_year) for mc_year in aggregation_entry.mc_years] if aggregation_entry.mc_years else []

        aggregator_manager = AggregatorManager(
            self.config.study_path / "output" / output_id,
            aggregation_entry.data_type,
            aggregation_entry.frequency,
            type_ids,
            columns_names,
            mc_years,
        )

        dfs = aggregator_manager.aggregate_output_data()
        return export_df_chunks(self.config.study_path.parent, dfs)

    @override
    def get_xpansion_result(self, output_id: str) -> XpansionResult:
        file_path = self.config.study_path / "output" / output_id / "expansion" / "out.json"
        try:
            return parse_xpansion_out_json(file_path.read_text())
        except Exception as e:
            raise XpansionOutputParsingError(self.study_name, output_id, "out.json", e.args[0])

    @override
    def get_xpansion_sensitivity_result(self, output_id: str) -> XpansionSensitivityResult:
        file_path = self.config.study_path / "output" / output_id / "sensitivity" / "sensitivity_out.json"
        try:
            return parse_xpansion_sensitivity_out_json(file_path.read_text())
        except Exception as e:
            raise XpansionOutputParsingError(self.study_name, output_id, "sensitivity_out.json", e.args[0])

    def _get_ts_numbers_path(self, output_id: str) -> Path:
        ts_numbers_path = self.config.study_path / "output" / output_id / "ts-numbers"
        if not ts_numbers_path.exists():
            raise OutputDataRetrievalError(output_id, "The `ts-numbers` folder does not exist")
        return ts_numbers_path

    @staticmethod
    def _read_ts_numbers_file(file_path: Path, output_id: str) -> dict[int, int]:
        if not file_path.exists():
            raise OutputDataRetrievalError(output_id, f"The file {file_path} does not exist")
        return read_ts_numbers_file(file_path)

    @override
    def get_solar_ts_numbers(self, area_id: str, output_id: str) -> dict[int, int]:
        file_path = self._get_ts_numbers_path(output_id) / "solar" / f"{area_id}.txt"
        return self._read_ts_numbers_file(file_path, output_id)

    @override
    def get_wind_ts_numbers(self, area_id: str, output_id: str) -> dict[int, int]:
        file_path = self._get_ts_numbers_path(output_id) / "wind" / f"{area_id}.txt"
        return self._read_ts_numbers_file(file_path, output_id)

    @override
    def get_load_ts_numbers(self, area_id: str, output_id: str) -> dict[int, int]:
        file_path = self._get_ts_numbers_path(output_id) / "load" / f"{area_id}.txt"
        return self._read_ts_numbers_file(file_path, output_id)

    @override
    def get_hydro_ts_numbers(self, area_id: str, output_id: str) -> dict[int, int]:
        file_path = self._get_ts_numbers_path(output_id) / "hydro" / f"{area_id}.txt"
        return self._read_ts_numbers_file(file_path, output_id)

    @override
    def get_link_ts_numbers(self, area_from: str, area_to: str, output_id: str) -> dict[int, int]:
        file_path = self._get_ts_numbers_path(output_id) / "ntc" / area_from / f"{area_to}.txt"
        return self._read_ts_numbers_file(file_path, output_id)

    @override
    def get_binding_constraint_ts_numbers(self, group_id: str, output_id: str) -> dict[int, int]:
        file_path = self._get_ts_numbers_path(output_id) / "bindingconstraints" / f"{group_id}.txt"
        return self._read_ts_numbers_file(file_path, output_id)

    @override
    def get_thermal_ts_numbers(self, area_id: str, thermal_id: str, output_id: str) -> dict[int, int]:
        file_path = self._get_ts_numbers_path(output_id) / "thermal" / area_id / f"{thermal_id}.txt"
        return self._read_ts_numbers_file(file_path, output_id)

    @override
    def get_st_storage_inflows_numbers(self, area_id: str, st_storage_id: str, output_id: str) -> dict[int, int]:
        file_path = self._get_ts_numbers_path(output_id) / "st-storage" / area_id / st_storage_id / "inflows.txt"
        return self._read_ts_numbers_file(file_path, output_id)

    @override
    def get_st_storage_additional_constraints_numbers(
        self, area_id: str, st_storage_id: str, constraint_id: str, output_id: str
    ) -> dict[int, int]:
        file_path = (
            self._get_ts_numbers_path(output_id) / "st-storage" / area_id / st_storage_id / f"{constraint_id}.txt"
        )
        return self._read_ts_numbers_file(file_path, output_id)

    @override
    def get_raw_file_content(self, output_id: str, relative_path: Path) -> bytes:
        output_path = self.config.study_path / "output" / output_id
        file_path = (output_path / relative_path).resolve()

        # Ensures the path isn't transversal
        study_name = self.config.study_path.name
        path_as_string = relative_path.as_posix()
        if not file_path.is_relative_to(output_path):
            raise OutputRawFileContentRetrievalError(
                study_name, output_id, f"Path '{path_as_string}' is not located in the output directory"
            )
        # Ensures the path exists
        if not file_path.exists():
            raise OutputRawFileContentRetrievalError(study_name, output_id, f"Path '{path_as_string}' does not exist")

        # Ensures the path is a file
        if not file_path.is_file():
            raise OutputRawFileContentRetrievalError(study_name, output_id, f"Path '{path_as_string}' is not a file")

        return file_path.read_bytes()

    @override
    def get_filtered_view(
        self,
        output_id: str,
        views_manifest: list[GemsTaxonomyViews],
        view_id: str,
        time_granularity: GemsTimeGranularity,
        scenario: bool,
        metric_locations: Optional[list[str]] = None,
        metric_ids: Optional[list[str]] = None,
        mc_years: Optional[list[int]] = None,
    ) -> pl.LazyFrame:
        view = find_view(views_manifest, output_id, view_id)
        pattern = find_pattern(view, view_id, time_granularity, scenario)

        if metric_ids and not metric_locations:
            # Ensures the asked metric IDs exist within the view for at least one metric location
            known_metrics = {metric_id for location in view.metrics_location for metric_id in location.metric_ids}
            for metric_id in metric_ids:
                if metric_id not in known_metrics:
                    raise GemsViewFilteringError(f"Metric ID '{metric_id}' not found in view '{view_id}'")

        if metric_locations:
            # Ensures the asked metric locations exist within the view
            existing_metric_locations = {metric.id: metric for metric in view.metrics_location}
            for metric_location in metric_locations:
                if metric_location not in existing_metric_locations:
                    raise GemsViewFilteringError(f"Location '{metric_location}' not found in view '{view_id}'")

                # Ensures that the asked metric IDs exist for each specified metric location
                existing_metric_ids = set(existing_metric_locations[metric_location].metric_ids)
                for metric_id in metric_ids or []:
                    if metric_id not in existing_metric_ids:
                        raise GemsViewFilteringError(
                            f"Metric ID '{metric_id}' not found in location '{metric_location}' of view '{view_id}'"
                        )

        output_path = self.config.study_path / "output" / output_id
        file = get_business_views_file(output_path, view_id, pattern.id)
        predicate = _predicate(metric_locations=metric_locations, mc_years=mc_years, metric_ids=metric_ids)
        return scan_view_rows(file).filter(predicate)
