"""Simplified Flask backend for the Helix control center."""

from __future__ import annotations

import io
import logging
import time
from datetime import datetime
from itertools import count
from pathlib import Path
from typing import Dict, List
from urllib.parse import urlparse
from zipfile import BadZipFile, ZipFile

import requests
from flask import Flask, jsonify, render_template, request
from flask_cors import CORS
from requests import RequestException


app = Flask(__name__)
CORS(app)


logger = logging.getLogger("helix.web_app")


# ---------------------------------------------------------------------------
# In-memory state
# ---------------------------------------------------------------------------

_app_id_seq = count(1)
_change_id_seq = count(1001)
_log_id_seq = count(1)


def utc_now() -> str:
    return datetime.utcnow().isoformat() + "Z"


def _add_log(message: str, *, level: str = "INFO", context: Dict | None = None) -> None:
    entry = {
        "id": next(_log_id_seq),
        "timestamp": utc_now(),
        "level": level.upper(),
        "message": message,
        "context": context or {},
    }
    activity_log.insert(0, entry)
    # Only keep the most recent 200 log entries.
    del activity_log[200:]

    log_level = getattr(logging, level.upper(), logging.INFO)
    logger.log(log_level, message, extra={"context": context or {}})


def _validate_litellm_endpoint(endpoint: str) -> bool:
    """Return ``True`` if the LiteLLM endpoint looks like a valid URL."""

    parsed = urlparse(endpoint)
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


def _probe_litellm_connection(
    endpoint: str, api_key: str, model: str
) -> tuple[bool, str | None, int | None, float | None]:
    """Attempt to contact the LiteLLM endpoint and return the outcome."""

    if not _validate_litellm_endpoint(endpoint):
        return False, "LiteLLM endpoint must include http(s) scheme and host.", None, None

    headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
    payload = {
        "model": model,
        "messages": [{"role": "user", "content": "ping"}],
        "max_tokens": 1,
    }

    start = time.perf_counter()
    try:
        response = requests.post(
            endpoint,
            headers=headers or None,
            json=payload,
            timeout=10,
        )
    except RequestException as exc:
        return False, f"Unable to reach LiteLLM endpoint: {exc}", None, None

    elapsed_ms = (time.perf_counter() - start) * 1000

    try:
        response_data = response.json()
    except ValueError:
        response_data = None

    if 200 <= response.status_code < 300:
        return True, None, response.status_code, elapsed_ms

    if response.status_code in {401, 403}:
        return False, "LiteLLM endpoint rejected the API key.", response.status_code, elapsed_ms

    if isinstance(response_data, dict) and response_data.get("error"):
        return (
            False,
            f"LiteLLM error: {response_data['error']}",
            response.status_code,
            elapsed_ms,
        )

    return (
        False,
        f"LiteLLM endpoint returned {response.status_code}.",
        response.status_code,
        elapsed_ms,
    )


def _human_bytes(num_bytes: int) -> str:
    """Return a human readable representation of ``num_bytes``."""

    step = 1024.0
    if num_bytes < step:
        return f"{num_bytes} B"

    units = ["KB", "MB", "GB", "TB", "PB"]
    value = float(num_bytes)
    for unit in units:
        value /= step
        if value < step:
            return f"{value:.1f} {unit}"
    return f"{value:.1f} EB"


def _create_app(
    name: str,
    *,
    source: str,
    description: str,
    status: str = "Idle",
    last_analysis: str | None = None,
    upload_summary: str | None = None,
) -> Dict:
    app_entry = {
        "id": next(_app_id_seq),
        "name": name,
        "source": source,
        "description": description,
        "status": status,
        "last_analysis": last_analysis,
    }
    if upload_summary:
        app_entry["upload_summary"] = upload_summary
    applications.append(app_entry)
    return app_entry


def _create_change(
    *,
    application_id: int,
    title: str,
    summary: str,
    diff_preview: str,
    status: str = "pending",
) -> Dict:
    change_entry = {
        "id": f"CHG-{next(_change_id_seq)}",
        "application_id": application_id,
        "title": title,
        "summary": summary,
        "diff_preview": diff_preview,
        "status": status,
        "submitted_at": utc_now(),
        "reviewed_at": None,
        "decision": None,
        "notes": None,
    }
    changes.insert(0, change_entry)
    return change_entry


applications: List[Dict] = []
changes: List[Dict] = []
activity_log: List[Dict] = []


llm_config: Dict = {
    "provider": "LiteLLM",
    "litellm_endpoint": "",
    "api_key": "",
    "model": "",
    "version": "",
    "test_success": False,
    "last_tested": None,
    "status_message": "LiteLLM connection not configured",
}


def _seed_demo_data() -> None:
    if applications:
        return

    app_alpha = _create_app(
        "Atlas API",
        source="Git repository",
        description="Public API gateway that powers the customer dashboard.",
        status="Idle",
        last_analysis="2024-05-01T09:15:00Z",
        upload_summary="git@example.com:atlas/api.git",
    )
    app_beta = _create_app(
        "Nova Scheduler",
        source="Git repository",
        description="Celery based scheduling service for nightly maintenance tasks.",
        status="Idle",
        last_analysis="2024-04-28T21:40:00Z",
        upload_summary="git@example.com:nova/scheduler.git",
    )
    app_gamma = _create_app(
        "Pulse Monitor",
        source="Git repository",
        description="Lightweight telemetry processor for IoT sensor data.",
        status="Idle",
        last_analysis="2024-05-02T14:05:00Z",
        upload_summary="git@example.com:pulse/monitor.git",
    )

    _create_change(
        application_id=app_alpha["id"],
        title="Refactor authentication middleware",
        summary="Adds structured logging and rotates tokens every 30 minutes.",
        diff_preview="- old_token_cache\n+ new_token_rotator",
    )
    _create_change(
        application_id=app_beta["id"],
        title="Optimize worker autoscaling",
        summary="Reduces CPU thrash by introducing burst-aware scaling rules.",
        diff_preview="+ add_windowed_scaler()",
    )
    _create_change(
        application_id=app_gamma["id"],
        title="Tighten retry policy",
        summary="Retries network writes twice before flagging the payload.",
        diff_preview="- retries=5\n+ retries=2",
    )

    _add_log("Demo data initialised", level="DEBUG")


_seed_demo_data()


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------


@app.get("/")
def index():
    return render_template("index.html")


@app.get("/api/status")
def get_status():
    wasm_enabled = Path("python.wasm").exists()
    backend_healthy = True
    llm_ready = bool(llm_config["test_success"])
    return jsonify(
        {
            "backend": backend_healthy,
            "wasm": wasm_enabled,
            "llm": llm_ready,
            "llm_provider": llm_config.get("model")
            or llm_config.get("provider", "LiteLLM"),
            "status_message": llm_config["status_message"],
        }
    )


@app.get("/api/logs")
def get_logs():
    return jsonify(activity_log[:50])


@app.get("/api/apps")
def list_apps():
    return jsonify(applications)


@app.post("/api/apps")
def create_app_entry():
    content_type = request.content_type or ""
    if content_type.startswith("multipart/form-data"):
        form = request.form
        name = form.get("name", "").strip()
        description = form.get("description", "").strip()
        archive = request.files.get("archive")

        if not name:
            return jsonify({"ok": False, "message": "Application name is required."}), 400
        if archive is None or archive.filename == "":
            return jsonify({"ok": False, "message": "Select a project folder to upload."}), 400

        raw_bytes = archive.read()
        if not raw_bytes:
            return jsonify({"ok": False, "message": "The uploaded project archive is empty."}), 400

        try:
            with ZipFile(io.BytesIO(raw_bytes)) as bundle:
                file_infos = [info for info in bundle.infolist() if not info.is_dir()]
        except BadZipFile:
            return jsonify({"ok": False, "message": "Uploaded project is not a valid ZIP archive."}), 400

        if not file_infos:
            return jsonify({"ok": False, "message": "The uploaded project does not contain any files."}), 400

        file_count = len(file_infos)
        total_bytes = sum(info.file_size for info in file_infos)
        human_size = _human_bytes(total_bytes)
        archive_name = archive.filename or f"{name}.zip"

        app_entry = _create_app(
            name,
            source="Local folder upload",
            description=description,
            status="Idle",
            last_analysis=None,
            upload_summary=f"{archive_name} • {file_count} file{'s' if file_count != 1 else ''} • {human_size}",
        )
        _add_log(
            "Uploaded local project",
            context={"application": name, "files": file_count, "size": human_size},
        )
        return jsonify(
            {"ok": True, "message": "Project uploaded successfully.", "application": app_entry}
        )

    payload = request.get_json() or {}
    name = payload.get("name", "").strip()
    repository = payload.get("repository", "").strip()
    description = payload.get("description", "").strip()

    if not name or not repository:
        return jsonify({"ok": False, "message": "Name and repository are required."}), 400

    app_entry = _create_app(
        name,
        source="Git repository",
        description=description,
        status="Idle",
        last_analysis=None,
        upload_summary=repository,
    )
    _add_log(
        "Registered repository project",
        context={"application": name, "repository": repository},
    )
    return jsonify(
        {"ok": True, "message": "Project registered successfully.", "application": app_entry}
    )


@app.post("/api/apps/<int:app_id>/analyze")
def analyze_application(app_id: int):
    app_entry = next((a for a in applications if a["id"] == app_id), None)
    if not app_entry:
        return jsonify({"ok": False, "message": "Application not found."}), 404

    if not llm_config["test_success"]:
        return (
            jsonify({"ok": False, "message": "Configure and test the LLM connection first."}),
            400,
        )

    app_entry["status"] = "Analyzing"
    _add_log("Queued code analysis", context={"application": app_entry["name"]})

    new_change = _create_change(
        application_id=app_entry["id"],
        title=f"Automated review for {app_entry['name']}",
        summary="LLM identified potential improvements. Review the diff to continue.",
        diff_preview="+ // Suggested improvements\n+ refactor_service_logic()",
    )
    app_entry["last_analysis"] = utc_now()
    app_entry["status"] = "Idle"
    _add_log(
        "Analysis completed",
        context={"application": app_entry["name"], "change_id": new_change["id"]},
    )

    return jsonify({"ok": True, "change": new_change})


@app.get("/api/approvals")
def list_changes():
    return jsonify(changes)


@app.post("/api/approvals/<change_id>/<action>")
def update_change(change_id: str, action: str):
    change_entry = next((c for c in changes if c["id"] == change_id), None)
    if not change_entry:
        return jsonify({"ok": False, "message": "Change not found."}), 404

    if action not in {"approve", "reject"}:
        return jsonify({"ok": False, "message": "Unsupported action."}), 400

    if change_entry["status"] != "pending":
        return jsonify({"ok": False, "message": "Change has already been reviewed."}), 400

    payload = request.get_json() or {}
    notes = payload.get("notes", "").strip() or None

    change_entry["status"] = "approved" if action == "approve" else "rejected"
    change_entry["reviewed_at"] = utc_now()
    change_entry["decision"] = action
    change_entry["notes"] = notes

    _add_log(
        f"Change {change_entry['id']} {action}",
        level="INFO" if action == "approve" else "WARNING",
        context={
            "change_id": change_entry["id"],
            "decision": action,
            "application_id": change_entry["application_id"],
        },
    )

    return jsonify({"ok": True, "change": change_entry})


@app.get("/api/llm/config")
def get_llm_config():
    return jsonify(
        {
            "provider": llm_config["provider"],
            "litellm_endpoint": llm_config["litellm_endpoint"],
            "model": llm_config["model"],
            "version": llm_config["version"],
            "has_api_key": bool(llm_config["api_key"]),
            "last_tested": llm_config["last_tested"],
            "test_success": llm_config["test_success"],
            "status_message": llm_config["status_message"],
        }
    )


@app.post("/api/llm/config")
def update_llm_config():
    payload = request.get_json() or {}
    litellm_endpoint = payload.get("litellm_endpoint", "").strip()
    model = payload.get("model", "").strip()
    version = payload.get("version", "").strip()
    api_key = payload.get("api_key", llm_config["api_key"])

    if not litellm_endpoint:
        return (
            jsonify({"ok": False, "message": "LiteLLM endpoint is required."}),
            400,
        )

    if not model:
        return jsonify({"ok": False, "message": "Model is required."}), 400

    llm_config.update(
        {
            "provider": "LiteLLM",
            "litellm_endpoint": litellm_endpoint,
            "api_key": api_key,
            "model": model,
            "version": version,
        }
    )

    llm_config["status_message"] = (
        "LiteLLM configuration saved. Test the connection to verify."
    )
    llm_config["test_success"] = False
    llm_config["last_tested"] = None

    _add_log(
        "Updated LLM configuration",
        context={
            "endpoint": llm_config["litellm_endpoint"],
            "model": llm_config["model"],
            "version": llm_config["version"],
        },
    )
    return jsonify({"ok": True})


@app.post("/api/llm/test")
def test_llm_connection():
    payload = request.get_json() or {}
    api_key = payload.get("api_key") or llm_config.get("api_key", "")
    litellm_endpoint = (
        payload.get("litellm_endpoint")
        or llm_config.get("litellm_endpoint", "")
    ).strip()
    model = (payload.get("model") or llm_config.get("model", "")).strip()
    version = (payload.get("version") or llm_config.get("version", "")).strip()

    if not api_key:
        return jsonify({"ok": False, "message": "API key is required to test the connection."}), 400

    if not litellm_endpoint or not model:
        return (
            jsonify(
                {
                    "ok": False,
                    "message": "LiteLLM endpoint and model are required to test the connection.",
                }
            ),
            400,
        )

    llm_config["api_key"] = api_key
    llm_config["litellm_endpoint"] = litellm_endpoint
    llm_config["model"] = model
    llm_config["version"] = version
    success, error_message, status_code, elapsed_ms = _probe_litellm_connection(
        litellm_endpoint, api_key, model
    )
    llm_config["last_tested"] = utc_now()

    context = {
        "endpoint": llm_config["litellm_endpoint"],
        "model": llm_config["model"],
        "version": llm_config["version"],
    }

    if not success:
        llm_config["test_success"] = False
        llm_config["status_message"] = error_message or "LiteLLM connection failed."
        if status_code is not None:
            context["status_code"] = status_code
        _add_log(
            "LLM connection failed",
            level="ERROR",
            context={**context, "error": llm_config["status_message"]},
        )
        return (
            jsonify({"ok": False, "message": llm_config["status_message"]}),
            502,
        )

    llm_config["test_success"] = True
    version_label = f" {version}" if version else ""
    latency_message = f" in {elapsed_ms:.0f} ms" if elapsed_ms is not None else ""
    status_details = (
        f"Connected to {model}{version_label} via LiteLLM"
        f" (HTTP {status_code}){latency_message}"
    )
    llm_config["status_message"] = status_details

    if status_code is not None:
        context["status_code"] = status_code
    if elapsed_ms is not None:
        context["elapsed_ms"] = round(elapsed_ms, 2)

    _add_log("LLM connection verified", context=context)
    return jsonify({"ok": True, "message": status_details})


if __name__ == "__main__":
    app.run(debug=True)

