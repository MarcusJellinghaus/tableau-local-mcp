"""_get_hyper_process retries a failed Hyper start and gives up after the last attempt."""

from typing import Any

import pytest
from tableauhyperapi import HyperException
from tableauhyperapi.hyperexception import ContextId

from tableau_local_mcp import hyper_engine


class _FlakyHyperProcess:
    """Stands in for HyperProcess: the first `failures` starts raise HyperException."""

    failures = 0
    starts: list[dict[str, str]] = []

    def __init__(self, telemetry: Any, parameters: dict[str, str]) -> None:
        del telemetry  # HyperProcess's signature; unused by the stand-in
        type(self).starts.append(parameters)
        if len(type(self).starts) <= type(self).failures:
            raise HyperException(ContextId(0), f"start {len(type(self).starts)} failed")
        self.parameters = parameters


@pytest.fixture
def flaky(monkeypatch: pytest.MonkeyPatch) -> type[_FlakyHyperProcess]:
    _FlakyHyperProcess.starts = []
    monkeypatch.setattr(hyper_engine, "HyperProcess", _FlakyHyperProcess)
    return _FlakyHyperProcess


def test_start_that_fails_once_is_retried(flaky: type[_FlakyHyperProcess]) -> None:
    flaky.failures = 1

    process = hyper_engine._get_hyper_process({"external_file_blacklist": "*"})

    assert isinstance(process, _FlakyHyperProcess)
    assert len(flaky.starts) == 2
    assert flaky.starts[0] == flaky.starts[1]
    assert process.parameters["external_file_blacklist"] == "*"
    assert "log_dir" in process.parameters


def test_last_failure_propagates(flaky: type[_FlakyHyperProcess]) -> None:
    flaky.failures = hyper_engine._HYPER_START_ATTEMPTS

    with pytest.raises(HyperException) as raised:
        hyper_engine._get_hyper_process()

    assert len(flaky.starts) == hyper_engine._HYPER_START_ATTEMPTS
    assert raised.value.main_message == (
        f"start {hyper_engine._HYPER_START_ATTEMPTS} failed"
    )
