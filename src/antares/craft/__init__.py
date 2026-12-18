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

from antares.craft.api_conf.api_conf import APIconf
from antares.craft.config.local_configuration import LocalConfiguration
from antares.craft.model.area import AdequacyPatchMode, Area, AreaProperties, AreaPropertiesUpdate, AreaUi, AreaUiUpdate
from antares.craft.model.binding_constraint import (
    BindingConstraintFrequency,
    BindingConstraintOperator,
    BindingConstraintProperties,
    BindingConstraintPropertiesUpdate,
    ClusterData,
    ConstraintTerm,
    LinkData,
)
from antares.craft.model.commons import FilterOption
from antares.craft.model.district import District, DistrictProperties, DistrictPropertiesUpdate
from antares.craft.model.hydro import HydroAllocation, HydroProperties, HydroPropertiesUpdate, InflowStructureUpdate
from antares.craft.model.link import (
    AssetType,
    LinkProperties,
    LinkPropertiesUpdate,
    LinkStyle,
    LinkUi,
    LinkUiUpdate,
    TransmissionCapacities,
)
from antares.craft.model.output.antares_output import (
    AntaresOutput,
    Frequency,
    MCAllAreasDataType,
    MCAllLinksDataType,
    MCIndAreasDataType,
    MCIndLinksDataType,
)
from antares.craft.model.output.gems.gems_output import GemsOutput, GemsTimeGranularity, GemsViewStatistic
from antares.craft.model.output.output import Output
from antares.craft.model.renewable import (
    RenewableClusterGroup,
    RenewableClusterProperties,
    RenewableClusterPropertiesUpdate,
    TimeSeriesInterpretation,
)
from antares.craft.model.scenario_builder import ScenarioBuilder
from antares.craft.model.settings.adequacy_patch import AdequacyPatchParametersUpdate, PriceTakingOrder
from antares.craft.model.settings.advanced_parameters import (
    AdvancedParametersUpdate,
    HydroHeuristicPolicy,
    HydroPricingMode,
    InitialReservoirLevel,
    PowerFluctuation,
    RenewableGenerationModeling,
    SeedParametersUpdate,
    SheddingPolicy,
    SimulationCore,
    UnitCommitmentMode,
)
from antares.craft.model.settings.general import (
    BuildingMode,
    GeneralParametersUpdate,
    Mode,
    Month,
    OutputChoices,
    WeekDay,
)
from antares.craft.model.settings.optimization import (
    ExportMPS,
    OptimizationParametersUpdate,
    OptimizationTransmissionCapacities,
    SimplexOptimizationRange,
    UnfeasibleProblemBehavior,
)
from antares.craft.model.settings.playlist_parameters import PlaylistParameters
from antares.craft.model.settings.study_settings import StudySettingsUpdate
from antares.craft.model.settings.thematic_trimming import ThematicTrimmingParameters
from antares.craft.model.simulation import (
    AntaresSimulationParametersAPI,
    AntaresSimulationParametersLocal,
    Solver,
    XpansionSimulationMode,
    XpansionSimulationParametersAPI,
)
from antares.craft.model.st_storage import (
    AdditionalConstraintOperator,
    AdditionalConstraintVariable,
    Occurrence,
    STStorageAdditionalConstraint,
    STStorageAdditionalConstraintUpdate,
    STStorageGroup,
    STStorageProperties,
    STStoragePropertiesUpdate,
)
from antares.craft.model.study import (
    Study,
    create_study_api,
    create_study_local,
    create_variant_api,
    import_study_api,
    read_outputs_api,
    read_outputs_local,
    read_study_api,
    read_study_local,
)
from antares.craft.model.thermal import (
    LawOption,
    LocalTSGenerationBehavior,
    ThermalClusterGroup,
    ThermalClusterProperties,
    ThermalClusterPropertiesUpdate,
    ThermalCostGeneration,
)
from antares.craft.model.xpansion.candidate import XpansionCandidate, XpansionCandidateUpdate, XpansionLinkProfile
from antares.craft.model.xpansion.constraint import ConstraintSign, XpansionConstraint, XpansionConstraintUpdate
from antares.craft.model.xpansion.sensitivity import XpansionSensitivity, XpansionSensitivityUpdate
from antares.craft.model.xpansion.settings import (
    Master,
    UcType,
    XpansionSettings,
    XpansionSettingsUpdate,
    XpansionSolver,
)

__all__ = [
    # Instantiation classes and methods
    "Study",
    "APIconf",
    "LocalConfiguration",
    "create_study_api",
    "import_study_api",
    "read_study_api",
    "create_variant_api",
    "read_outputs_api",
    "read_study_local",
    "create_study_local",
    "read_outputs_local",
    # Enums
    "PriceTakingOrder",
    "InitialReservoirLevel",
    "HydroHeuristicPolicy",
    "HydroPricingMode",
    "PowerFluctuation",
    "SheddingPolicy",
    "UnitCommitmentMode",
    "SimulationCore",
    "RenewableGenerationModeling",
    "Mode",
    "Month",
    "WeekDay",
    "BuildingMode",
    "OutputChoices",
    "OptimizationTransmissionCapacities",
    "UnfeasibleProblemBehavior",
    "SimplexOptimizationRange",
    "ExportMPS",
    "AdequacyPatchMode",
    "BindingConstraintFrequency",
    "BindingConstraintOperator",
    "TransmissionCapacities",
    "AssetType",
    "LinkStyle",
    "RenewableClusterGroup",
    "TimeSeriesInterpretation",
    "STStorageGroup",
    "LawOption",
    "ThermalClusterGroup",
    "LocalTSGenerationBehavior",
    "ThermalCostGeneration",
    "Frequency",
    "MCIndAreasDataType",
    "MCAllAreasDataType",
    "MCIndLinksDataType",
    "MCAllLinksDataType",
    "ConstraintSign",
    "UcType",
    "Master",
    "XpansionSolver",
    "XpansionLinkProfile",
    "AdditionalConstraintVariable",
    "AdditionalConstraintOperator",
    "XpansionSimulationMode",
    "GemsTimeGranularity",
    "GemsViewStatistic",
    # Model classes
    "AdequacyPatchParametersUpdate",
    "AdvancedParametersUpdate",
    "SeedParametersUpdate",
    "GeneralParametersUpdate",
    "OptimizationParametersUpdate",
    "PlaylistParameters",
    "ThematicTrimmingParameters",
    "StudySettingsUpdate",
    "ScenarioBuilder",
    "District",
    "DistrictProperties",
    "DistrictPropertiesUpdate",
    "Area",
    "AreaProperties",
    "AreaPropertiesUpdate",
    "AreaUi",
    "AreaUiUpdate",
    "LinkData",
    "ClusterData",
    "ConstraintTerm",
    "BindingConstraintProperties",
    "BindingConstraintPropertiesUpdate",
    "FilterOption",
    "HydroProperties",
    "HydroPropertiesUpdate",
    "HydroAllocation",
    "LinkProperties",
    "LinkPropertiesUpdate",
    "LinkUi",
    "LinkUiUpdate",
    "RenewableClusterProperties",
    "RenewableClusterPropertiesUpdate",
    "Solver",
    "AntaresSimulationParametersLocal",
    "AntaresSimulationParametersAPI",
    "XpansionSimulationParametersAPI",
    "STStorageProperties",
    "STStoragePropertiesUpdate",
    "ThermalClusterProperties",
    "ThermalClusterPropertiesUpdate",
    "XpansionCandidate",
    "XpansionCandidateUpdate",
    "XpansionSettings",
    "XpansionSettingsUpdate",
    "XpansionConstraint",
    "XpansionConstraintUpdate",
    "XpansionSensitivity",
    "XpansionSensitivityUpdate",
    "InflowStructureUpdate",
    "Occurrence",
    "STStorageAdditionalConstraint",
    "STStorageAdditionalConstraintUpdate",
    "Output",
    "AntaresOutput",
    "GemsOutput",
]
