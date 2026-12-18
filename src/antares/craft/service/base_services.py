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

from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path, PurePath
from typing import TYPE_CHECKING, Dict, Optional

import pandas as pd

from antares.craft.model.settings.study_settings import StudySettings, StudySettingsUpdate
from antares.craft.model.simulation import AntaresSimulationParameters, Job, XpansionSimulationParameters
from antares.craft.model.xpansion.candidate import XpansionLinkProfile
from antares.craft.tools.utils import ConstraintMatrixName, STStorageMatrixName, ThermalClusterMatrixName
from antares.study.version import StudyVersion

if TYPE_CHECKING:
    from antares.craft import (
        PlaylistParameters,
        ScenarioBuilder,
        ThematicTrimmingParameters,
        XpansionCandidate,
        XpansionCandidateUpdate,
        XpansionConstraint,
        XpansionConstraintUpdate,
        XpansionSensitivity,
        XpansionSensitivityUpdate,
        XpansionSettings,
        XpansionSettingsUpdate,
    )
    from antares.craft.model.area import Area, AreaProperties, AreaPropertiesUpdate, AreaUi, AreaUiUpdate
    from antares.craft.model.binding_constraint import (
        BindingConstraint,
        BindingConstraintProperties,
        BindingConstraintPropertiesUpdate,
        ConstraintTerm,
    )
    from antares.craft.model.district import District, DistrictProperties, DistrictPropertiesUpdate
    from antares.craft.model.hydro import HydroAllocation, HydroPropertiesUpdate, InflowStructure, InflowStructureUpdate
    from antares.craft.model.link import Link, LinkProperties, LinkPropertiesUpdate, LinkUi, LinkUiUpdate
    from antares.craft.model.output.antares_output import AggregationEntry, Frequency
    from antares.craft.model.output.gems_output import GemsTaxonomyViews, GemsTimeGranularity
    from antares.craft.model.output.output import Output, XpansionResult, XpansionSensitivityResult
    from antares.craft.model.renewable import (
        RenewableCluster,
        RenewableClusterProperties,
        RenewableClusterPropertiesUpdate,
    )
    from antares.craft.model.st_storage import (
        STStorage,
        STStorageAdditionalConstraint,
        STStorageAdditionalConstraintUpdate,
        STStorageProperties,
        STStoragePropertiesUpdate,
    )
    from antares.craft.model.study import Study
    from antares.craft.model.thermal import (
        ThermalCluster,
        ThermalClusterProperties,
        ThermalClusterPropertiesUpdate,
    )
    from antares.craft.model.xpansion.xpansion_configuration import XpansionConfiguration, XpansionMatrix
import polars as pl


class BaseAreaService(ABC):
    @property
    @abstractmethod
    def thermal_service(self) -> "BaseThermalService":
        pass

    @property
    @abstractmethod
    def renewable_service(self) -> "BaseRenewableService":
        pass

    @property
    @abstractmethod
    def storage_service(self) -> "BaseShortTermStorageService":
        pass

    @property
    @abstractmethod
    def hydro_service(self) -> "BaseHydroService":
        pass

    @abstractmethod
    def create_area(
        self, area_name: str, properties: Optional["AreaProperties"] = None, ui: Optional["AreaUi"] = None
    ) -> "Area":
        pass

    @abstractmethod
    def create_thermal_cluster(
        self, area_id: str, cluster_name: str, properties: Optional["ThermalClusterProperties"] = None
    ) -> "ThermalCluster":
        """
        Args:

            area_id: area id in which to create the thermal cluster
            cluster_name: thermal cluster nam
            properties: properties of the thermal cluster.

        Returns:
           Thermal cluster created
        """
        pass

    @abstractmethod
    def create_renewable_cluster(
        self, area_id: str, renewable_name: str, properties: Optional["RenewableClusterProperties"] = None
    ) -> "RenewableCluster":
        """
        Args:
            area_id: the area id in which to create the renewable cluster
            renewable_name: the name of the renewable cluster
            properties: the properties of the renewable cluster. If not provided, AntaresWeb will use its own default values.

        Returns:
            The created renewable cluster
        """
        pass

    @abstractmethod
    def set_load(self, area_id: str, series: pd.DataFrame) -> None:
        """
        Args:
            area_id: area to create load series matrices
            series: load/series/load_{area_id}.txt

        """
        pass

    @abstractmethod
    def create_st_storage(
        self, area_id: str, st_storage_name: str, properties: Optional["STStorageProperties"] = None
    ) -> "STStorage":
        """
        Args:
            area_id: area in which st_storage will be created
            st_storage_name: name of new st_storage
            properties: if 'None', default values will be used,
                        otherwise custom parameters to be validated with the study version

        Returns:
            New st_storage
        """
        pass

    @abstractmethod
    def set_wind(self, area_id: str, series: pd.DataFrame) -> None:
        """
        Args:
            area_id: area to create wind series matrices
            series: wind/series/wind_{area_id}.txt

        """
        pass

    @abstractmethod
    def set_reserves(self, area_id: str, series: pd.DataFrame) -> None:
        """
        Args:
            area_id: str to create reserves series matrices
            series: Pandas dataframe stored in reserves/{area_id}.txt

        Returns:
            Reserves object with the provided Pandas dataframe
        """
        pass

    @abstractmethod
    def set_solar(self, area_id: str, series: pd.DataFrame) -> None:
        """
        Args:
            area_id: area to create reserves series matrices
            series: solar/series/solar_{area_id}.txt

        """
        pass

    @abstractmethod
    def set_misc_gen(self, area_id: str, series: pd.DataFrame) -> None:
        """
        Args:
            area_id: area to create reserves series matrices
            series: misc-gen/miscgen-{area_id}.txt

        """
        pass

    @abstractmethod
    def update_area_ui(self, area: "Area", ui: "AreaUiUpdate") -> "AreaUi":
        """
        Args:
            area: concerned area object
            ui: new ui. Only registered fields will be updated.
        """
        pass

    @abstractmethod
    def delete_area(self, area_id: str, links: list["Link"]) -> None:
        """
        Args:
            area_id: area's id to be deleted
            links: Implementation detail for the local service
        """
        pass

    @abstractmethod
    def delete_thermal_clusters(self, area_id: str, thermal_clusters: list["ThermalCluster"]) -> None:
        """
        Args:
            area_id: area containing the cluster
            thermal_clusters: list of thermal clusters object to be deleted
        """
        pass

    @abstractmethod
    def delete_renewable_clusters(self, area_id: str, renewable_clusters: list["RenewableCluster"]) -> None:
        """
        Args:
            area_id: area containing the cluster
            renewable_clusters: list of renewable clusters object to be deleted
        """
        pass

    @abstractmethod
    def delete_st_storages(self, area_id: str, storages: list["STStorage"]) -> None:
        """
        Args:
            area_id: area containing the cluster
            storages: list of short term storage objects to be deleted
        """
        pass

    @abstractmethod
    def get_load_matrix(self, area_id: str) -> pd.DataFrame:
        """
        Args:
            area_id: concerned area.
        """
        # Currently we do not return index and column names.
        # Once AntaresWeb will introduce specific endpoint for each matrix it will perhaps change.
        # Same goes for other endpoints getting input matrices.
        pass

    @abstractmethod
    def get_reserves_matrix(self, area_id: str) -> pd.DataFrame:
        """
        Args:
            area_id: concerned area.
        """
        pass

    @abstractmethod
    def get_misc_gen_matrix(self, area_id: str) -> pd.DataFrame:
        """
        Args:
            area_id: concerned area.
        """
        pass

    @abstractmethod
    def get_solar_matrix(self, area_id: str) -> pd.DataFrame:
        """
        Args:
            area_id: concerned area.
        """
        pass

    @abstractmethod
    def get_wind_matrix(self, area_id: str) -> pd.DataFrame:
        """
        Args:
            area_id: concerned area.
        """
        pass

    @abstractmethod
    def update_areas_properties(self, dict_areas: Dict["Area", "AreaPropertiesUpdate"]) -> Dict[str, "AreaProperties"]:
        pass


class BaseHydroService(ABC):
    @abstractmethod
    def update_properties(self, area_id: str, properties: "HydroPropertiesUpdate") -> None:
        """
        Args:
            area_id: area in which hydro will be created
            properties: hydro properties
        """
        pass

    @abstractmethod
    def update_inflow_structure(self, area_id: str, inflow_structure: "InflowStructureUpdate") -> None:
        pass

    @abstractmethod
    def set_allocation(self, area_id: str, allocation: list["HydroAllocation"]) -> list["HydroAllocation"]:
        pass

    @abstractmethod
    def read_inflow_structure_for_one_area(self, area_id: str) -> "InflowStructure":
        """Reads the inflow structure for the given area"""
        pass

    @abstractmethod
    def get_maxpower(self, area_id: str) -> pd.DataFrame:
        pass

    @abstractmethod
    def get_reservoir(self, area_id: str) -> pd.DataFrame:
        pass

    @abstractmethod
    def get_inflow_pattern(self, area_id: str) -> pd.DataFrame:
        pass

    @abstractmethod
    def get_credit_modulations(self, area_id: str) -> pd.DataFrame:
        pass

    @abstractmethod
    def get_water_values(self, area_id: str) -> pd.DataFrame:
        pass

    @abstractmethod
    def get_ror_series(self, area_id: str) -> pd.DataFrame:
        pass

    @abstractmethod
    def get_mod_series(self, area_id: str) -> pd.DataFrame:
        pass

    @abstractmethod
    def get_mingen(self, area_id: str) -> pd.DataFrame:
        pass

    @abstractmethod
    def get_energy(self, area_id: str) -> pd.DataFrame:
        pass

    @abstractmethod
    def set_maxpower(self, area_id: str, series: pd.DataFrame) -> None:
        pass

    @abstractmethod
    def set_reservoir(self, area_id: str, series: pd.DataFrame) -> None:
        pass

    @abstractmethod
    def set_inflow_pattern(self, area_id: str, series: pd.DataFrame) -> None:
        pass

    @abstractmethod
    def set_credits_modulation(self, area_id: str, series: pd.DataFrame) -> None:
        pass

    @abstractmethod
    def set_water_values(self, area_id: str, series: pd.DataFrame) -> None:
        pass

    @abstractmethod
    def set_ror_series(self, area_id: str, series: pd.DataFrame) -> None:
        pass

    @abstractmethod
    def set_mod_series(self, area_id: str, series: pd.DataFrame) -> None:
        pass

    @abstractmethod
    def set_mingen(self, area_id: str, series: pd.DataFrame) -> None:
        pass

    @abstractmethod
    def set_energy(self, area_id: str, series: pd.DataFrame) -> None:
        pass


class BaseDistrictService(ABC):
    @abstractmethod
    def create_districts(self, districts: dict[str, "DistrictProperties"]) -> list["District"]:
        """Create districts and return their persisted values."""
        pass

    @abstractmethod
    def update_district_properties(
        self, district_id: str, properties: "DistrictPropertiesUpdate"
    ) -> "DistrictProperties":
        """Update a district and return its persisted properties."""
        pass

    @abstractmethod
    def delete_district(self, district_id: str) -> None:
        """Delete a district by its identifier."""
        pass


class BaseLinkService(ABC):
    @abstractmethod
    def create_link(
        self,
        area_from: str,
        area_to: str,
        properties: Optional["LinkProperties"] = None,
        ui: Optional["LinkUi"] = None,
    ) -> "Link":
        """
        Args:
            area_from: area where the link goes from
            area_to: area where the link goes to
            properties: link's properties
            ui: link's ui characteristics

        Returns:
            The created link
        """
        pass

    @abstractmethod
    def delete_link(self, link: "Link") -> None:
        """
        Args:
            link: link object to be deleted
        """
        pass

    @abstractmethod
    def update_link_ui(self, link: "Link", ui: "LinkUiUpdate") -> "LinkUi":
        """
        Args:
            link: concerned link
            ui: new ui. Only registered fields will be updated.
        """
        pass

    @abstractmethod
    def get_parameters(self, area_from: str, area_to: str) -> pd.DataFrame:
        """
        Returns: link parameters
        """
        pass

    @abstractmethod
    def set_parameters(self, series: pd.DataFrame, area_from: str, area_to: str) -> None:
        pass

    @abstractmethod
    def get_capacity_direct(self, area_from: str, area_to: str) -> pd.DataFrame:
        """
        Returns: the direct capacity of a link
        """
        pass

    @abstractmethod
    def set_capacity_direct(self, series: pd.DataFrame, area_from: str, area_to: str) -> None:
        pass

    @abstractmethod
    def get_capacity_indirect(self, area_from: str, area_to: str) -> pd.DataFrame:
        """
        Returns: the indirect capacity of a link
        """
        pass

    @abstractmethod
    def set_capacity_indirect(self, series: pd.DataFrame, area_from: str, area_to: str) -> None:
        pass

    @abstractmethod
    def update_links_properties(self, new_properties: Dict[str, "LinkPropertiesUpdate"]) -> Dict[str, "LinkProperties"]:
        pass


class BaseThermalService(ABC):
    @abstractmethod
    def set_thermal_matrix(
        self, thermal_cluster: "ThermalCluster", matrix: pd.DataFrame, ts_name: "ThermalClusterMatrixName"
    ) -> None:
        pass

    @abstractmethod
    def get_thermal_matrix(
        self, thermal_cluster: "ThermalCluster", ts_name: "ThermalClusterMatrixName"
    ) -> pd.DataFrame:
        """
        Args:
            thermal_cluster: cluster to retrieve matrix
            ts_name:  matrix name

        Returns: matrix requested

        """
        pass

    @abstractmethod
    def update_thermal_clusters_properties(
        self, new_properties: dict["ThermalCluster", "ThermalClusterPropertiesUpdate"]
    ) -> dict["ThermalCluster", "ThermalClusterProperties"]:
        pass


class BaseBindingConstraintService(ABC):
    @abstractmethod
    def create_binding_constraint(
        self,
        name: str,
        properties: Optional["BindingConstraintProperties"] = None,
        terms: Optional[list["ConstraintTerm"]] = None,
        less_term_matrix: Optional[pd.DataFrame] = None,
        equal_term_matrix: Optional[pd.DataFrame] = None,
        greater_term_matrix: Optional[pd.DataFrame] = None,
    ) -> "BindingConstraint":
        """
        Args:
            name: the binding constraint name
            properties: the properties of the constraint. If not provided, AntaresWeb will use its own default values.
            terms: the terms of the constraint. If not provided, no term will be created.
            less_term_matrix: matrix corresponding to the lower bound of the constraint. If not provided, no matrix will be created.
            equal_term_matrix: matrix corresponding to the equality bound of the constraint. If not provided, no matrix will be created.
            greater_term_matrix: matrix corresponding to the upper bound of the constraint. If not provided, no matrix will be created.

        Returns:
            The created binding constraint
        """
        pass

    @abstractmethod
    def create_multiple_binding_constraints(
        self, data: dict[str, tuple["BindingConstraintProperties", list["ConstraintTerm"]]]
    ) -> list["BindingConstraint"]:
        pass

    @abstractmethod
    def set_constraint_terms(self, constraint: "BindingConstraint", terms: list["ConstraintTerm"]) -> None:
        """
        Args:
            constraint: the constraint we want to set terms
            terms: the terms to set to the constraint.

        Returns:
            None
        """
        pass

    @abstractmethod
    def get_constraint_matrix(
        self, constraint: "BindingConstraint", matrix_name: "ConstraintMatrixName"
    ) -> pd.DataFrame:
        """
        Args:
            constraint: the concerned binding constraint
            matrix_name: the matrix suffix.
        """
        pass

    @abstractmethod
    def set_constraint_matrix(
        self, constraint: "BindingConstraint", matrix_name: "ConstraintMatrixName", matrix: pd.DataFrame
    ) -> None:
        """
        Args:
            constraint: the concerned binding constraint
            matrix_name: the matrix suffix.
            matrix: matrix to upload (in Dataframe format)
        """
        pass

    @abstractmethod
    def update_binding_constraints_properties(
        self, new_properties: Dict[str, "BindingConstraintPropertiesUpdate"]
    ) -> Dict[str, "BindingConstraintProperties"]:
        pass


class BaseStudyService(ABC):
    @property
    @abstractmethod
    def study_id(self) -> str:
        """The ID for the study"""
        pass

    @abstractmethod
    def delete_binding_constraints(self, constraints: list["BindingConstraint"]) -> None:
        """
        Args:
            constraints: binding constraints object to be deleted
        """
        pass

    @abstractmethod
    def delete(self, children: bool) -> None:
        """
        Deletes the study and its children if children is True
        """
        pass

    @abstractmethod
    def create_variant(self, variant_name: str) -> "Study":
        """
        Creates a new variant for the study

        Args:
            variant_name: the name of the new variant
        Returns: the variant
        """
        pass

    @abstractmethod
    def move_study(self, new_parent_path: Path) -> PurePath:
        """
        Moves the study to the new parent path

        Returns: the new path
        """
        pass

    @abstractmethod
    def read_outputs(self, current_outputs: dict[str, "Output"]) -> dict[str, "Output"]:
        """
        Gets the output list of a study

        Returns: Map from output name to the Output object
        """
        pass

    @abstractmethod
    def delete_outputs(self) -> None:
        """
        Deletes all the outputs of the study
        """
        pass

    @abstractmethod
    def delete_output(self, output_name: str) -> None:
        """
        Deletes given output from the study

        Args:
            output_name: To be deleted output
        """
        pass

    @abstractmethod
    def generate_thermal_timeseries(self, number_of_years: int, areas: dict[str, "Area"], seed: int) -> None:
        pass

    @abstractmethod
    def get_scenario_builder(self, nb_years: int, study_version: StudyVersion) -> "ScenarioBuilder":
        pass

    @abstractmethod
    def set_scenario_builder(self, scenario_builder: "ScenarioBuilder") -> None:
        pass


class BaseRenewableService(ABC):
    @abstractmethod
    def get_renewable_matrix(self, cluster_id: str, area_id: str) -> pd.DataFrame:
        """
        Args:
            cluster_id: renewable cluster id to retrieve matrix
            area_id: area id to retrieve matrix
        Returns: matrix requested

        """
        pass

    @abstractmethod
    def set_series(self, renewable_cluster: "RenewableCluster", matrix: pd.DataFrame) -> None:
        """
        Args:
            renewable_cluster: the renewable_cluster
            matrix: the renewable matrix we want to update
        Returns: None
        """
        pass

    @abstractmethod
    def update_renewable_clusters_properties(
        self, new_props: dict["RenewableCluster", "RenewableClusterPropertiesUpdate"]
    ) -> dict["RenewableCluster", "RenewableClusterProperties"]:
        pass


class BaseShortTermStorageService(ABC):
    @abstractmethod
    def get_storage_matrix(self, storage: "STStorage", ts_name: "STStorageMatrixName") -> pd.DataFrame:
        pass

    @abstractmethod
    def set_storage_matrix(self, storage: "STStorage", ts_name: "STStorageMatrixName", matrix: pd.DataFrame) -> None:
        pass

    @abstractmethod
    def update_st_storages_properties(
        self, new_properties: dict["STStorage", "STStoragePropertiesUpdate"]
    ) -> dict["STStorage", "STStorageProperties"]:
        pass

    @abstractmethod
    def update_st_storages_constraints(
        self, new_constraints: dict["STStorage", dict[str, "STStorageAdditionalConstraintUpdate"]]
    ) -> dict[str, dict[str, dict[str, "STStorageAdditionalConstraint"]]]:
        pass

    @abstractmethod
    def create_constraints(
        self, area_id: str, storage_id: str, constraints: list["STStorageAdditionalConstraint"]
    ) -> list["STStorageAdditionalConstraint"]:
        pass

    @abstractmethod
    def delete_constraints(self, area_id: str, storage_id: str, constraint_ids: list[str]) -> None:
        pass

    @abstractmethod
    def get_constraint_term(self, area_id: str, storage_id: str, constraint_id: str) -> pd.DataFrame:
        pass

    @abstractmethod
    def set_constraint_term(self, area_id: str, storage_id: str, constraint_id: str, matrix: pd.DataFrame) -> None:
        pass


class BaseRunService(ABC):
    @abstractmethod
    def run_antares_simulation(self, parameters: Optional[AntaresSimulationParameters] = None) -> Job:
        """
        Runs the Antares simulation.

        This method starts an antares simulation for the current study config and params

        Returns: A job representing the simulation task
        """
        pass

    @abstractmethod
    def run_xpansion_simulation(self, parameters: Optional[XpansionSimulationParameters] = None) -> Job:
        pass

    @abstractmethod
    def wait_job_completion(self, job: Job, time_out: int) -> None:
        """
        Waits for the completion of a job

        Args:
            job: The job to wait for
            time_out: Time limit for waiting (seconds)

        Raises: SimulationTimeOutError if exceeded timeout
        """
        pass


class BaseOutputService(ABC):
    @abstractmethod
    def get_matrix(self, output_id: str, file_path: str, frequency: "Frequency") -> pd.DataFrame:
        """
        Gets the matrix of the output

        Args:
            output_id: id of the output
            file_path: output path
            frequency: Matrix frequency (annual, monthly, weekly, daily, hourly)

        Returns: Pandas DataFrame
        """
        pass

    @abstractmethod
    def aggregate_values(
        self, output_id: str, aggregation_entry: "AggregationEntry", object_type: str, mc_type: str
    ) -> pd.DataFrame:
        """
        Creates a matrix of aggregated raw data

        Args:
            output_id: id of the output
            aggregation_entry: input (query_file, frequency, mc_years, ..)
            mc_type: all or ind (enum)
            object_type: links or areas (enum)

        Returns: Pandas DataFrame corresponding to the aggregated raw data
        """
        pass

    @abstractmethod
    def get_xpansion_result(self, output_id: str) -> "XpansionResult":
        """
        Parses the expansion/out.json file and converts it inside an XpansionResult object
        """
        pass

    @abstractmethod
    def get_xpansion_sensitivity_result(self, output_id: str) -> "XpansionSensitivityResult":
        """
        Parses the sensitivity/out.json file and converts it inside an XpansionResult object
        """
        pass

    @abstractmethod
    def get_solar_ts_numbers(self, area_id: str, output_id: str) -> dict[int, int]:
        pass

    @abstractmethod
    def get_wind_ts_numbers(self, area_id: str, output_id: str) -> dict[int, int]:
        pass

    @abstractmethod
    def get_load_ts_numbers(self, area_id: str, output_id: str) -> dict[int, int]:
        pass

    @abstractmethod
    def get_hydro_ts_numbers(self, area_id: str, output_id: str) -> dict[int, int]:
        pass

    @abstractmethod
    def get_link_ts_numbers(self, area_from: str, area_to: str, output_id: str) -> dict[int, int]:
        pass

    @abstractmethod
    def get_binding_constraint_ts_numbers(self, group_id: str, output_id: str) -> dict[int, int]:
        pass

    @abstractmethod
    def get_thermal_ts_numbers(self, area_id: str, thermal_id: str, output_id: str) -> dict[int, int]:
        pass

    @abstractmethod
    def get_st_storage_inflows_numbers(self, area_id: str, st_storage_id: str, output_id: str) -> dict[int, int]:
        pass

    @abstractmethod
    def get_st_storage_additional_constraints_numbers(
        self, area_id: str, st_storage_id: str, constraint_id: str, output_id: str
    ) -> dict[int, int]:
        pass

    @abstractmethod
    def get_raw_file_content(self, output_id: str, relative_path: Path) -> bytes:
        pass

    @abstractmethod
    def get_filtered_view(
        self,
        output_id: str,
        views_manifest: list["GemsTaxonomyViews"],
        view_id: str,
        time_granularity: "GemsTimeGranularity",
        scenario: bool,
        metric_locations: Optional[list[str]] = None,
        metric_ids: Optional[list[str]] = None,
        mc_years: Optional[list[int]] = None,
    ) -> pl.LazyFrame:
        pass


class BaseStudySettingsService(ABC):
    @abstractmethod
    def edit_study_settings(
        self, settings: StudySettingsUpdate, current_settings: StudySettings, study_version: StudyVersion
    ) -> StudySettings:
        """
        Edit the settings for a given study

        Args:
            settings: the settings to update with their values
            current_settings: the current settings of the study
            study_version: the version of the current study
        """
        pass

    @abstractmethod
    def set_playlist(self, new_playlist: dict[int, "PlaylistParameters"]) -> None:
        """
        Set a new playlist for the study
        """
        pass

    @abstractmethod
    def set_thematic_trimming(
        self, new_thematic_trimming: "ThematicTrimmingParameters"
    ) -> "ThematicTrimmingParameters":
        """
        Set new thematic trimming for the study
        """
        pass


class BaseXpansionService(ABC):
    @property
    @abstractmethod
    def study_id(self) -> str:
        """The ID for the study"""
        pass

    @abstractmethod
    def create_xpansion_configuration(self) -> "XpansionConfiguration":
        """
        Creates an Xpansion configuration for a given study
        """
        pass

    @abstractmethod
    def delete(self) -> None:
        """
        Deletes the Xpansion configuration for a given study
        """
        pass

    @abstractmethod
    def get_matrix(self, file_name: str, file_type: "XpansionMatrix") -> pd.DataFrame:
        """
        Returns an existing matrix (either capacity or weights) for a given study
        """
        pass

    @abstractmethod
    def delete_matrix(self, file_name: str, file_type: "XpansionMatrix") -> None:
        """
        Deletes an existing matrix (either capacity or weights) for a given study
        """
        pass

    @abstractmethod
    def set_matrix(self, file_name: str, series: pd.DataFrame, file_type: "XpansionMatrix") -> None:
        """
        Modifies or creates a matrix (either capacity or weights) for a given study
        """
        pass

    @abstractmethod
    def create_candidate(self, candidate: "XpansionCandidate") -> "XpansionCandidate":
        """
        Creates an Xpansion candidate inside a given study
        """
        pass

    @abstractmethod
    def update_candidate(self, name: str, candidate: "XpansionCandidateUpdate") -> "XpansionCandidate":
        """
        Updates an existing Xpansion candidate inside a given study
        """
        pass

    @abstractmethod
    def delete_candidates(self, names: set[str]) -> None:
        """
        Removes several candidates from a given study
        """
        pass

    @abstractmethod
    def remove_links_profile_from_candidate(
        self, candidate: "XpansionCandidate", profiles: list["XpansionLinkProfile"]
    ) -> "XpansionCandidate":
        """
        Edits a candidate by removing some reference he has to capacity files
        """
        pass

    @abstractmethod
    def create_constraint(
        self, constraint: "XpansionConstraint", file_name: str, existing_constraints: dict[str, "XpansionConstraint"]
    ) -> "XpansionConstraint":
        """
        Creates an xpansion additional-constraint for a given study
        """
        pass

    @abstractmethod
    def update_constraint(
        self,
        name: str,
        constraint: "XpansionConstraintUpdate",
        file_name: str,
        existing_constraints: dict[str, "XpansionConstraint"],
    ) -> "XpansionConstraint":
        """
        Updates an xpansion additional-constraint for a given study
        """
        pass

    @abstractmethod
    def delete_constraints(self, names: list[str], file_name: str) -> None:
        """
        Delete some xpansion additional-constraints for a given study
        """
        pass

    @abstractmethod
    def delete_constraints_file(self, file_name: str) -> None:
        """
        Delete a xpansion additional-constraints file for a given study
        """
        pass

    @abstractmethod
    def update_settings(
        self, settings: "XpansionSettingsUpdate", current_settings: "XpansionSettings"
    ) -> "XpansionSettings":
        """
        Updates the xpansion settings for a given study
        """
        pass

    @abstractmethod
    def remove_constraints_and_or_weights_from_settings(
        self, constraint: bool, weight: bool, settings: "XpansionSettings"
    ) -> "XpansionSettings":
        """
        Removes the additional constraint and/or yearly-weights from the xpansion settings for a given study
        """
        pass

    @abstractmethod
    def update_sensitivity(
        self,
        sensitivity: "XpansionSensitivityUpdate",
        current_settings: "XpansionSettings",
        current_sensitivity: "XpansionSensitivity",
    ) -> "XpansionSensitivity":
        """
        Removes the additional constraint and/or yearly-weights from the xpansion settings for a given study
        """
        pass


class BaseUserResourcesService(ABC):
    @property
    @abstractmethod
    def study_id(self) -> str:
        """The ID for the study"""
        pass

    @abstractmethod
    def add_resource(self, relative_path: Path, content: bytes) -> None:
        """
        Add a resource inside the `user` folder of the study
        """
        pass

    @abstractmethod
    def get_resource(self, relative_path: Path) -> bytes:
        """
        Get a resource inside the `user` folder of the study
        """
        pass


@dataclass(frozen=True)
class StudyServices:
    settings_service: BaseStudySettingsService
    study_service: BaseStudyService
    area_service: BaseAreaService
    link_service: BaseLinkService
    thermal_service: BaseThermalService
    hydro_service: BaseHydroService
    bc_service: BaseBindingConstraintService
    renewable_service: BaseRenewableService
    short_term_storage_service: BaseShortTermStorageService
    run_service: BaseRunService
    output_service: BaseOutputService
    xpansion_service: BaseXpansionService
    district_service: BaseDistrictService
    user_resources_service: BaseUserResourcesService
