from helix.controlpane.ui_state import (
    ControlPaneUIState,
    Suggestion,
    TaskProgress,
    UploadSession,
    UploadSource,
    UploadSourceType,
)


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
