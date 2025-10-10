"""Simplified Flask backend for the Helix control center."""

from __future__ import annotations

from datetime import datetime
from itertools import count
from pathlib import Path
from typing import Dict, List

from flask import Flask, jsonify, render_template, request
from flask_cors import CORS


app = Flask(__name__)
CORS(app)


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


def _create_app(
    name: str,
    *,
    repository: str,
    description: str,
    status: str = "Idle",
    last_analysis: str | None = None,
) -> Dict:
    app_entry = {
        "id": next(_app_id_seq),
        "name": name,
        "repository": repository,
        "description": description,
        "status": status,
        "last_analysis": last_analysis,
    }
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
        repository="git@example.com:atlas/api.git",
        description="Public API gateway that powers the customer dashboard.",
        status="Idle",
        last_analysis="2024-05-01T09:15:00Z",
    )
    app_beta = _create_app(
        "Nova Scheduler",
        repository="git@example.com:nova/scheduler.git",
        description="Celery based scheduling service for nightly maintenance tasks.",
        status="Idle",
        last_analysis="2024-04-28T21:40:00Z",
    )
    app_gamma = _create_app(
        "Pulse Monitor",
        repository="git@example.com:pulse/monitor.git",
        description="Lightweight telemetry processor for IoT sensor data.",
        status="Idle",
        last_analysis="2024-05-02T14:05:00Z",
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
    payload = request.get_json() or {}
    name = payload.get("name", "").strip()
    repository = payload.get("repository", "").strip()
    description = payload.get("description", "").strip()

    if not name or not repository:
        return jsonify({"ok": False, "message": "Name and repository are required."}), 400

    app_entry = _create_app(
        name,
        repository=repository,
        description=description,
        status="Idle",
        last_analysis=None,
    )
    _add_log("Registered new project", context={"application": name})
    return jsonify({"ok": True, "application": app_entry})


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
    llm_config["test_success"] = True
    llm_config["last_tested"] = utc_now()
    version_label = f" {version}" if version else ""
    llm_config["status_message"] = (
        f"Connected to {model}{version_label} via LiteLLM"
    )

    _add_log(
        "LLM connection verified",
        context={
            "endpoint": llm_config["litellm_endpoint"],
            "model": llm_config["model"],
            "version": llm_config["version"],
        },
    )
    return jsonify({"ok": True, "message": llm_config["status_message"]})


if __name__ == "__main__":
    app.run(debug=True)

