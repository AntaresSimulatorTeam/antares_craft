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
import io

from io import StringIO
from pathlib import Path
from typing import Optional

import pandas as pd
import polars as pl

from typing_extensions import override

from antares.craft import GemsTimeGranularity
from antares.craft.api_conf.api_conf import APIconf
from antares.craft.api_conf.request_wrapper import RequestWrapper
from antares.craft.exceptions.exceptions import (
    AggregateCreationError,
    APIError,
    GemsViewFilteringError,
    OutputRawFileContentRetrievalError,
    TsNumbersOutputParsingError,
    XpansionOutputParsingError,
)
from antares.craft.model.output.antares_output import AggregationEntry, Frequency
from antares.craft.model.output.gems_output import GemsTaxonomyViews
from antares.craft.model.output.output import XpansionResult, XpansionSensitivityResult
from antares.craft.service.base_services import BaseOutputService
from antares.craft.service.output_matrix_parsing import read_output_matrix
from antares.craft.service.utils import read_ts_numbers_file
from antares.craft.service.xpansion_output_parsing import parse_xpansion_out_json, parse_xpansion_sensitivity_out_json


def _convert_aggregation_entry_to_api_query(aggregation_entry: AggregationEntry, object_type: str) -> str:
    mc_years = ""
    if aggregation_entry.mc_years:
        mc_years = f"&mc_years={','.join(str(year) for year in aggregation_entry.mc_years)}"

    type_ids = ""
    if aggregation_entry.type_ids:
        type_ids = f"&{object_type}_ids={','.join(aggregation_entry.type_ids)}"

    columns_names = ""
    if aggregation_entry.columns_names:
        columns_names = f"&columns_names={','.join(aggregation_entry.columns_names)}"

    return f"query_file={aggregation_entry.data_type.value}&frequency={aggregation_entry.frequency.value}{mc_years}{type_ids}{columns_names}&format=parquet"


class OutputApiService(BaseOutputService):
    def __init__(self, config: APIconf, study_id: str):
        super().__init__()
        self.config = config
        self.study_id = study_id
        self._base_url = f"{self.config.get_host()}/api/v1"
        self._wrapper = RequestWrapper(self.config.set_up_api_conf())

    @override
    def get_matrix(self, output_id: str, file_path: str, frequency: Frequency) -> pd.DataFrame:
        api_path = self._convert_path_for_web(file_path)
        full_path = f"output/{output_id}/economy/{api_path}"

        raw_url = f"{self._base_url}/studies/{self.study_id}/raw/original-file?path={full_path}"
        response = self._wrapper.get(raw_url)
        data = StringIO(response.text)

        return read_output_matrix(data, frequency)

    @staticmethod
    def _convert_path_for_web(file_path: str) -> str:
        # Note: AntaresWeb being completely stupid, it changed the path for links so we have to handle this case here ...
        parts = Path(file_path).parts
        if parts[0] == "mc-all" and parts[1] == "links":
            index = 2
        elif parts[0] == "mc-ind" and parts[2] == "links":
            index = 3
        else:
            return file_path

        local_formatting = parts[index].split(" - ")
        api_formatting = f"{local_formatting[0]}/{local_formatting[1]}"
        api_parts = list(parts)
        api_parts[index] = api_formatting
        return "/".join(api_parts)

    @override
    def aggregate_values(
        self, output_id: str, aggregation_entry: AggregationEntry, object_type: str, mc_type: str
    ) -> pd.DataFrame:
        url = f"{self._base_url}/studies/{self.study_id}/outputs/{output_id}/aggregate/{object_type}/mc-{mc_type}"
        url += f"?{_convert_aggregation_entry_to_api_query(aggregation_entry, object_type)}"
        try:
            download_id = self._wrapper.get(url).json()
            metadata_url = f"{self._base_url}/downloads/{download_id}/metadata?wait_for_availability=True"
            # Wait for the aggregation to end
            self._wrapper.get(metadata_url)

            # Returns the aggregation
            download_url = f"{self._base_url}/downloads/{download_id}"
            aggregate = self._wrapper.get(download_url)
            content = io.BytesIO(aggregate.content)
            return pd.read_parquet(content)

        except APIError as e:
            raise AggregateCreationError(self.study_id, output_id, mc_type, object_type, e.message)

    @override
    def get_xpansion_result(self, output_id: str) -> XpansionResult:
        full_path = f"output/{output_id}/expansion/out"
        raw_url = f"{self._base_url}/studies/{self.study_id}/raw/original-file?path={full_path}"
        try:
            response = self._wrapper.get(raw_url)
            return parse_xpansion_out_json(response.text)
        except APIError as e:
            raise XpansionOutputParsingError(self.study_id, output_id, "out.json", e.message)

    @override
    def get_xpansion_sensitivity_result(self, output_id: str) -> XpansionSensitivityResult:
        full_path = f"output/{output_id}/sensitivity/out"
        raw_url = f"{self._base_url}/studies/{self.study_id}/raw/original-file?path={full_path}"
        try:
            response = self._wrapper.get(raw_url)
            return parse_xpansion_sensitivity_out_json(response.text)
        except APIError as e:
            raise XpansionOutputParsingError(self.study_id, output_id, "sensitivity_out.json", e.message)

    @staticmethod
    def _get_ts_numbers_path(output_id: str) -> str:
        return f"output/{output_id}/ts-numbers"

    def _get_ts_numbers(self, output_id: str, path: str, file_type: str) -> dict[int, int]:
        raw_url = f"{self._base_url}/studies/{self.study_id}/raw/original-file?path={path}"
        try:
            response = self._wrapper.get(raw_url)
            return read_ts_numbers_file(response.text)
        except APIError as e:
            raise TsNumbersOutputParsingError(self.study_id, output_id, file_type, e.message)

    @override
    def get_solar_ts_numbers(self, area_id: str, output_id: str) -> dict[int, int]:
        full_path = f"{self._get_ts_numbers_path(output_id)}/solar/{area_id}"
        return self._get_ts_numbers(output_id, full_path, "solar")

    @override
    def get_wind_ts_numbers(self, area_id: str, output_id: str) -> dict[int, int]:
        full_path = f"{self._get_ts_numbers_path(output_id)}/wind/{area_id}"
        return self._get_ts_numbers(output_id, full_path, "wind")

    @override
    def get_load_ts_numbers(self, area_id: str, output_id: str) -> dict[int, int]:
        full_path = f"{self._get_ts_numbers_path(output_id)}/load/{area_id}"
        return self._get_ts_numbers(output_id, full_path, "load")

    @override
    def get_hydro_ts_numbers(self, area_id: str, output_id: str) -> dict[int, int]:
        full_path = f"{self._get_ts_numbers_path(output_id)}/hydro/{area_id}"
        return self._get_ts_numbers(output_id, full_path, "hydro")

    @override
    def get_link_ts_numbers(self, area_from: str, area_to: str, output_id: str) -> dict[int, int]:
        full_path = f"{self._get_ts_numbers_path(output_id)}/ntc/{area_from}/{area_to}"
        return self._get_ts_numbers(output_id, full_path, "link")

    @override
    def get_binding_constraint_ts_numbers(self, group_id: str, output_id: str) -> dict[int, int]:
        full_path = f"{self._get_ts_numbers_path(output_id)}/bindingconstraints/{group_id}"
        return self._get_ts_numbers(output_id, full_path, "binding constraint")

    @override
    def get_thermal_ts_numbers(self, area_id: str, thermal_id: str, output_id: str) -> dict[int, int]:
        full_path = f"{self._get_ts_numbers_path(output_id)}/thermal/{area_id}/{thermal_id}"
        return self._get_ts_numbers(output_id, full_path, "thermals")

    @override
    def get_st_storage_inflows_numbers(self, area_id: str, st_storage_id: str, output_id: str) -> dict[int, int]:
        full_path = f"{self._get_ts_numbers_path(output_id)}/st-storage/{area_id}/{st_storage_id}/inflows"
        return self._get_ts_numbers(output_id, full_path, "st-storages")

    @override
    def get_st_storage_additional_constraints_numbers(
        self, area_id: str, st_storage_id: str, constraint_id: str, output_id: str
    ) -> dict[int, int]:
        full_path = f"{self._get_ts_numbers_path(output_id)}/st-storage/{area_id}/{st_storage_id}/{constraint_id}"
        return self._get_ts_numbers(output_id, full_path, "st-storages constraints")

    @override
    def get_raw_file_content(self, output_id: str, relative_path: Path) -> bytes:
        raw_url = f"{self._base_url}/studies/{self.study_id}/outputs/{output_id}/raw-files/content?path={relative_path.as_posix()}"
        try:
            response = self._wrapper.get(raw_url)
            return response.content
        except APIError as e:
            raise OutputRawFileContentRetrievalError(self.study_id, output_id, e.message)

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
        url = f"{self._base_url}/studies/{self.study_id}/outputs/{output_id}/gems-views/{view_id}/export?time_granularity={time_granularity.value}&scenario={scenario}"
        if metric_locations:
            metric_locations_param = ",".join(metric_locations)
            url += f"&metric_locations={metric_locations_param}"
        if metric_ids:
            metric_ids_param = ",".join(metric_ids)
            url += f"&metric_ids={metric_ids_param}"
        if mc_years:
            mc_years_param = ",".join(map(str, mc_years))
            url += f"&mc_years={mc_years_param}"

        try:
            download_id = self._wrapper.get(url).json()
            metadata_url = f"{self._base_url}/downloads/{download_id}/metadata?wait_for_availability=True"
            # Wait for the task to end
            self._wrapper.get(metadata_url)

            # Returns the file once the download is over.
            download_url = f"{self._base_url}/downloads/{download_id}"
            response = self._wrapper.get(download_url)
            return pl.scan_parquet(response.content)
        except APIError as e:
            raise GemsViewFilteringError(
                f"Failed to get filtered view '{view_id}' for output '{output_id}': {e.message}"
            )
