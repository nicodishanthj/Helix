from datetime import datetime, timezone

import pytest

from helix.controlpane.llm_ui_state import LLMEnabledUIState
from helix.controlpane.ui_state import (
    ControlPaneUIState,
    Suggestion,
    TaskProgress,
    UploadSession,
    UploadSource,
    UploadSourceType,
)
from helix.data.change_history import ChangeHistoryDatabase, TestResultSnapshot

try:  # pragma: no cover - optional dependency in tests
    from helix.config.enhanced_llm_config import SecureConfigStore
except ImportError:  # pragma: no cover - fallback when enhanced config unavailable
    SecureConfigStore = None  # type: ignore


@pytest.fixture
def temp_config_store(tmp_path):
    if SecureConfigStore is None:
        return None
    return SecureConfigStore(tmp_path / "ui_state")


def test_folder_upload_tracks_progress() -> None:
    state = ControlPaneUIState()
    session = state.start_upload(
        "upload-1",
        source=UploadSource(UploadSourceType.FOLDER, "/projects/demo"),
        bytes_total=200,
    )

    assert isinstance(session, UploadSession)
    assert session.source.location == "/projects/demo"
    assert session.status == "uploading"
    assert session.progress == 0.0

    state.update_upload("upload-1", bytes_uploaded=100)
    assert state.get_upload("upload-1").progress == 0.5

    state.complete_upload("upload-1")
    completed = state.get_upload("upload-1")
    assert completed.status == "completed"
    assert completed.progress == 1.0


def test_task_progress_and_messages() -> None:
    state = ControlPaneUIState()
    task = state.register_task("task-1", name="analysis", total_steps=4)

    assert isinstance(task, TaskProgress)
    assert task.status == "running"

    state.update_task("task-1", completed_steps=2, message="Scanning dependencies")
    running = state.get_task("task-1")
    assert running.percent_complete == 50.0
    assert running.current_message == "Scanning dependencies"

    state.complete_task("task-1", message="Finished")
    completed = state.get_task("task-1")
    assert completed.status == "completed"
    assert completed.percent_complete == 100.0
    assert completed.current_message == "Finished"


def test_wasm_log_retains_recent_entries() -> None:
    state = ControlPaneUIState(max_log_entries=3)

    for index in range(5):
        state.append_log("info", f"message {index}")

    messages = [entry.message for entry in state.logs()]
    assert messages == ["message 2", "message 3", "message 4"]


def test_approving_suggestion_triggers_wasm_execution() -> None:
    executed: list[str] = []

    def fake_executor(code: str) -> None:
        executed.append(code)

    state = ControlPaneUIState(wasm_executor=fake_executor)
    suggestion = state.register_suggestion(
        "suggestion-1",
        application="payments",
        modified_code="print('hello world')",
    )

    assert isinstance(suggestion, Suggestion)
    assert suggestion.status == "pending"

    approved = state.approve_suggestion("suggestion-1")
    assert approved.status == "approved"
    assert executed == ["print('hello world')"]

    persisted = state.get_suggestion("suggestion-1")
    assert persisted.status == "approved"


def test_dashboard_aggregations_expose_metrics(temp_config_store) -> None:
    history = ChangeHistoryDatabase()
    ui = LLMEnabledUIState(history_db=history, test_agent=None, config_store=temp_config_store)

    change_one = ui.propose_code_change(
        change_id="chg-001",
        application="payments",
        component="billing/invoice.py",
        original_code="print('old')",
        modified_code="print('new')",
        reason="Add new payment flow",
    )

    history.add_test_result(
        change_one.change_id,
        TestResultSnapshot(
            test_id="t-1",
            timestamp=datetime.now(timezone.utc),
            exit_code=0,
            stdout="ok",
            stderr="",
            passed=True,
        ),
    )

    ui.approve_code_change(change_one.change_id, approved_by="lead", skip_validation=True)
    history.update_entry(
        change_one.change_id,
        deployed=True,
        deployed_at=datetime.now(timezone.utc),
    )

    change_two = ui.propose_code_change(
        change_id="chg-002",
        application="billing",
        component="service/api.py",
        original_code="x = 1",
        modified_code="x = 2",
        reason="Update API handler",
    )

    history.add_test_result(
        change_two.change_id,
        TestResultSnapshot(
            test_id="t-2",
            timestamp=datetime.now(timezone.utc),
            exit_code=1,
            stdout="",
            stderr="failure",
            passed=False,
        ),
    )

    applications = ui.get_application_overview()
    assert len(applications) == 2

    payments = next(item for item in applications if item["application"] == "payments")
    assert payments["status"] == "deployed"
    assert payments["tests_passed"] == 1
    assert payments["risk_level"] == "low"

    billing = next(item for item in applications if item["application"] == "billing")
    assert billing["pending_changes"] == 1
    assert billing["risk_level"] == "high"

    testing_overview = ui.get_testing_overview()
    assert testing_overview["metrics"]["total_tests"] == 2
    assert testing_overview["metrics"]["tests_failed"] == 1
    assert change_two.change_id in testing_overview["active_changes"]

    timeline = ui.get_change_timeline()
    kinds = {event["kind"] for event in timeline}
    assert {"proposed", "test"}.issubset(kinds)
    assert "deployed" in kinds

    analytics = ui.get_analytics_overview()
    assert analytics["totals"]["total_changes"] == 2
    assert analytics["approval_rate"] == 50.0
    assert analytics["risk_distribution"]["low"] == 1
    assert analytics["risk_distribution"]["high"] == 1
