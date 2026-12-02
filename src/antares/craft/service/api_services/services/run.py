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
import time

from typing import Any, Optional, cast

from typing_extensions import override

from antares.craft.api_conf.api_conf import APIconf
from antares.craft.api_conf.request_wrapper import RequestWrapper
from antares.craft.exceptions.exceptions import (
    AntaresSimulationRunningError,
    AntaresSimulationUnzipError,
    APIError,
    SimulationFailedError,
    SimulationTimeOutError,
    TaskFailedError,
    XpansionSimulationRunningError,
)
from antares.craft.model.simulation import (
    AntaresSimulationParameters,
    AntaresSimulationParametersAPI,
    Job,
    JobStatus,
    SimulationParameters,
    Solver,
    XpansionSimulationMode,
    XpansionSimulationParameters,
    XpansionSimulationParametersAPI,
)
from antares.craft.service.api_services.utils import wait_task_completion
from antares.craft.service.base_services import BaseRunService


def convert_parameters_to_api_query(parameters: AntaresSimulationParametersAPI, url: str) -> tuple[str, dict[str, Any]]:
    sign = "?"
    if parameters.launcher is not None:
        url += f"{sign}launcher={parameters.launcher}"
        sign = "&"
    if parameters.preset is not None:
        url += f"{sign}solver_presets_id={parameters.preset}"
        sign = "&"
    if parameters.solver_version is not None:
        url += f"{sign}version={parameters.solver_version}"

    body: dict[str, Any] = {}
    if parameters.unzip_output:
        body["auto_unzip"] = True
    if parameters.output_suffix is not None:
        body["output_suffix"] = parameters.output_suffix
    if parameters.other_options:
        body["other_options"] = parameters.other_options
    if parameters.nb_cpu:
        body["nb_cpu"] = parameters.nb_cpu
    if parameters.solver is not None and parameters.solver != Solver.SIRIUS:
        body["other_options"] = body.get("other_options", "") + parameters.solver.value

    return url, body


def convert_xpansion_parameters_to_api_query(
    parameters: XpansionSimulationParametersAPI, url: str
) -> tuple[str, dict[str, Any]]:
    if parameters.launcher is not None:
        url += f"?launcher={parameters.launcher}"

    body: dict[str, Any] = {}
    if parameters.unzip_output:
        body["auto_unzip"] = True
    if parameters.output_suffix is not None:
        body["output_suffix"] = parameters.output_suffix
    if parameters.nb_cpu:
        body["nb_cpu"] = parameters.nb_cpu
    if parameters.other_options:
        body["other_options"] = parameters.other_options

    body["xpansion"] = {"enabled": True}
    if parameters.simulation_mode:
        if parameters.simulation_mode == XpansionSimulationMode.ADEQUACY_CRITERION:
            body["xpansion"]["adequacy_criterion"] = True
        else:
            body["xpansion"]["sensitivity_mode"] = True
            body["xpansion"]["output_id"] = parameters.sensitivity_output_id

    return url, body


def _get_unarchiving_task_id(job: Job, tasks: list[dict[str, Any]]) -> str | None:
    for task in tasks:
        task_name = task["name"]
        output_id = task_name.split("/")[-1].split(" ")[0]
        if output_id == job.output_id:
            return cast(str, task["id"])
    # Since AntaresWeb v2.35.0, unarchiving task is not created anymore for managed studies.
    return None


class RunApiService(BaseRunService):
    def __init__(self, config: APIconf, study_id: str):
        super().__init__()
        self.config = config
        self.study_id = study_id
        self._base_url = f"{self.config.get_host()}/api/v1"
        self._wrapper = RequestWrapper(self.config.set_up_api_conf())
        self._run_url = f"{self._base_url}/launcher/run/{self.study_id}"

    @override
    def run_antares_simulation(self, parameters: Optional[AntaresSimulationParameters] = None) -> Job:
        parameters = parameters or AntaresSimulationParametersAPI()
        if not isinstance(parameters, AntaresSimulationParametersAPI):
            raise AntaresSimulationRunningError(self.study_id, "You used local parameters to run an API study")

        url, payload = convert_parameters_to_api_query(parameters, self._run_url)

        try:
            return self._run_study(url, payload, parameters)
        except APIError as e:
            raise AntaresSimulationRunningError(self.study_id, e.message) from e

    @override
    def run_xpansion_simulation(self, parameters: Optional[XpansionSimulationParameters] = None) -> Job:
        parameters = parameters or XpansionSimulationParametersAPI()
        if not isinstance(parameters, XpansionSimulationParametersAPI):
            raise XpansionSimulationRunningError(self.study_id, "You used local parameters to run an API study")

        url, payload = convert_xpansion_parameters_to_api_query(parameters, self._run_url)

        try:
            return self._run_study(url, payload, parameters)
        except APIError as e:
            raise XpansionSimulationRunningError(self.study_id, e.message) from e

    def _run_study(self, url: str, payload: dict[str, Any], parameters: SimulationParameters) -> Job:
        response = self._wrapper.post(url, json=payload)
        job_id = response.json()["job_id"]
        return self._get_job_from_id(job_id, parameters)

    def _get_job_from_id(self, job_id: str, parameters: SimulationParameters) -> Job:
        url = f"{self._base_url}/launcher/jobs/{job_id}"
        response = self._wrapper.get(url)
        job_info = response.json()
        status = JobStatus.from_str(job_info["status"])
        output_id = job_info.get("output_id")
        return Job(job_id=job_id, status=status, parameters=parameters, output_id=output_id)

    @override
    def wait_job_completion(self, job: Job, time_out: int) -> None:
        start_time = time.time()
        repeat_interval = 5
        if job.status == JobStatus.SUCCESS:
            self._update_job(job)

        while job.status in (JobStatus.RUNNING, JobStatus.PENDING):
            if time.time() - start_time > time_out:
                raise SimulationTimeOutError(job.job_id, time_out)
            time.sleep(repeat_interval)
            self._update_job(job)

        if job.status == JobStatus.FAILED or not job.output_id:
            raise SimulationFailedError(self.study_id, job.job_id)

        if job.parameters.unzip_output:
            try:
                self._wait_unzip_output(self.study_id, job, time_out)
            except AntaresSimulationUnzipError as e:
                raise SimulationFailedError(self.study_id, job.job_id) from e

        return None

    def _update_job(self, job: Job) -> None:
        updated_job = self._get_job_from_id(job.job_id, job.parameters)
        job.status = updated_job.status
        job.output_id = updated_job.output_id

    def _wait_unzip_output(self, ref_id: str, job: Job, time_out: int) -> None:
        url = f"{self._base_url}/tasks"
        payload = {"type": ["UNARCHIVE"], "ref_id": ref_id}
        try:
            response = self._wrapper.post(url, json=payload)
            tasks = response.json()
            if task_id := _get_unarchiving_task_id(job, tasks):
                wait_task_completion(self._base_url, self._wrapper, task_id, time_out=time_out)
        except (APIError, TaskFailedError) as e:
            raise AntaresSimulationUnzipError(self.study_id, job.job_id, e.message) from e
