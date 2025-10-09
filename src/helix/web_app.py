"""Flask web application for Helix UI."""

import logging
from pathlib import Path
from uuid import uuid4

from flask import Flask, jsonify, render_template, request
from flask_cors import CORS
from werkzeug.utils import secure_filename

from helix.agents.continuous_test_agent import ContinuousTestAgent, ContinuousTestConfig
from helix.controlpane.llm_ui_state import LLMEnabledUIState
from helix.controlpane.ui_state import UploadSource, UploadSourceType
from helix.data.change_history import ChangeHistoryDatabase
from helix.utils.logging import configure_logging

# Initialize Flask app
app = Flask(__name__)
CORS(app)

# Configure logging
configure_logging()
logger = logging.getLogger('helix.web')

# Initialize Helix components
history_db = ChangeHistoryDatabase()

# Check if WASM module exists
wasm_path = Path('python.wasm')
test_agent = None

if wasm_path.exists():
    test_config = ContinuousTestConfig(
        wasm_module_path=wasm_path,
        auto_test_on_change=True,
        require_all_tests_pass=True,
    )
    test_agent = ContinuousTestAgent(test_config, history_db)
    logger.info("WASM testing enabled")
else:
    logger.warning("WASM module not found - testing disabled")

# Initialize UI state
ui_state = LLMEnabledUIState(
    history_db=history_db,
    test_agent=test_agent,
)

logger.info("Helix web UI initialized")


# ===================================================================
# Routes
# ===================================================================

@app.route('/')
def index():
    """Main dashboard page."""
    return render_template('index.html')


@app.route('/api/status')
def status():
    """Get system status."""
    active_config = getattr(ui_state.llm_config_manager, '_active_config', None)

    return jsonify({
        'status': 'online',
        'wasm_enabled': test_agent is not None,
        'llm_configured': ui_state.get_active_llm_config().is_configured(),
        'active_llm': ui_state.get_active_llm_config().model,
        'active_llm_config': active_config,
    })


@app.route('/api/statistics')
def statistics():
    """Get statistics."""
    stats = ui_state.get_statistics()
    llm_stats = ui_state.get_llm_usage_stats()

    return jsonify({
        'changes': stats,
        'llm': llm_stats,
    })


@app.route('/api/applications/overview')
def applications_overview():
    """Detailed application inventory for Applications tab."""
    return jsonify(ui_state.get_application_overview())


@app.route('/api/testing/overview')
def testing_overview():
    """Testing metrics and recent executions."""
    return jsonify(ui_state.get_testing_overview())


@app.route('/api/history/timeline')
def history_timeline():
    """Timeline of recent change events."""
    return jsonify(ui_state.get_change_timeline())


@app.route('/api/analytics/insights')
def analytics_insights():
    """Aggregated analytics for Analytics tab."""
    return jsonify(ui_state.get_analytics_overview())


@app.route('/api/changes', methods=['GET'])
def get_changes():
    """Get all changes."""
    application = request.args.get('application')

    if application:
        changes = list(ui_state.get_change_history(application))
    else:
        changes = list(ui_state.history_db._entries.values())

    return jsonify([
        {
            'change_id': c.change_id,
            'application': c.application,
            'component': c.component,
            'reason': c.reason,
            'approval_status': c.approval_status,
            'tests_passed': c.tests_passed,
            'total_tests_run': c.total_tests_run,
            'test_pass_rate': c.test_pass_rate,
            'proposed_at': c.proposed_at.isoformat(),
            'is_safe_to_deploy': c.is_safe_to_deploy,
        }
        for c in changes
    ])


@app.route('/api/changes/pending', methods=['GET'])
def get_pending_approvals():
    """Get pending approvals."""
    pending = list(ui_state.get_pending_approvals())

    return jsonify([
        {
            'change_id': c.change_id,
            'application': c.application,
            'component': c.component,
            'reason': c.reason,
            'tests_passed': c.tests_passed,
            'total_tests_run': c.total_tests_run,
            'test_pass_rate': c.test_pass_rate,
            'proposed_at': c.proposed_at.isoformat(),
        }
        for c in pending
    ])


@app.route('/api/changes/<change_id>', methods=['GET'])
def get_change(change_id):
    """Get specific change details."""
    change = ui_state.history_db.get_entry(change_id)

    if not change:
        return jsonify({'error': 'Change not found'}), 404

    return jsonify({
        'change_id': change.change_id,
        'application': change.application,
        'component': change.component,
        'original_code': change.original_code,
        'modified_code': change.modified_code,
        'diff_summary': change.diff_summary,
        'reason': change.reason,
        'approval_status': change.approval_status,
        'proposed_at': change.proposed_at.isoformat(),
        'approved_at': change.approved_at.isoformat() if change.approved_at else None,
        'tests_passed': change.tests_passed,
        'total_tests_run': change.total_tests_run,
        'test_results': [
            {
                'test_id': t.test_id,
                'timestamp': t.timestamp.isoformat(),
                'passed': t.passed,
                'exit_code': t.exit_code,
                'stdout': t.stdout,
                'stderr': t.stderr,
            }
            for t in change.test_results
        ],
    })


@app.route('/api/changes/propose', methods=['POST'])
def propose_change():
    """Propose a new code change."""
    data = request.json

    try:
        change = ui_state.propose_code_change(
            change_id=data['change_id'],
            application=data['application'],
            component=data['component'],
            original_code=data['original_code'],
            modified_code=data['modified_code'],
            reason=data['reason'],
            change_type=data.get('change_type', 'upgrade'),
            severity=data.get('severity', 'medium'),
            proposed_by=data.get('proposed_by', 'user'),
            tags=data.get('tags', []),
        )

        return jsonify({
            'success': True,
            'change_id': change.change_id,
            'tests_run': change.total_tests_run,
        })

    except Exception as e:
        logger.error(f"Error proposing change: {e}")
        return jsonify({'error': str(e)}), 400


@app.route('/api/changes/<change_id>/approve', methods=['POST'])
def approve_change(change_id):
    """Approve a change."""
    data = request.json
    approved_by = data.get('approved_by', 'user')

    try:
        change = ui_state.approve_code_change(change_id, approved_by)

        return jsonify({
            'success': True,
            'change_id': change.change_id,
            'approved_at': change.approved_at.isoformat(),
        })

    except Exception as e:
        logger.error(f"Error approving change: {e}")
        return jsonify({'error': str(e)}), 400


@app.route('/api/changes/<change_id>/reject', methods=['POST'])
def reject_change(change_id):
    """Reject a change."""
    data = request.json
    reason = data.get('reason', 'Rejected by user')

    try:
        change = ui_state.reject_code_change(change_id, reason)

        return jsonify({
            'success': True,
            'change_id': change.change_id,
        })

    except Exception as e:
        logger.error(f"Error rejecting change: {e}")
        return jsonify({'error': str(e)}), 400


@app.route('/api/changes/<change_id>/retest', methods=['POST'])
def retest_change(change_id):
    """Retest a change."""
    if not test_agent:
        return jsonify({'error': 'WASM testing not enabled'}), 400

    try:
        result = ui_state.retest_change(change_id)

        return jsonify({
            'success': True,
            'passed': result.passed,
            'exit_code': result.exit_code,
            'stdout': result.stdout,
            'stderr': result.stderr,
        })

    except Exception as e:
        logger.error(f"Error retesting change: {e}")
        return jsonify({'error': str(e)}), 400


@app.route('/api/llm/configs', methods=['GET'])
def get_llm_configs():
    """Get all LLM configurations and identify the active one."""

    return jsonify({
        'active': getattr(ui_state.llm_config_manager, '_active_config', None),
        'configs': ui_state.list_llm_configs(),
    })


@app.route('/api/llm/tests', methods=['GET'])
def get_llm_tests():
    """Return recorded LLM connection tests."""
    return jsonify(ui_state.get_llm_test_history())


@app.route('/api/llm/configure', methods=['POST'])
def configure_llm():
    """Configure LLM provider."""
    data = request.get_json(silent=True) or {}

    try:
        config = ui_state.configure_llm_provider(
            provider=data['provider'],
            api_key=data['api_key'],
            model=data.get('model'),
            endpoint=data.get('endpoint'),
            config_name=data.get('config_name', 'user_config'),
        )

        return jsonify({
            'success': True,
            'config_name': data.get('config_name', 'user_config'),
            'provider': config.provider.value,
        })

    except Exception as e:
        logger.error(f"Error configuring LLM: {e}")
        return jsonify({'error': str(e)}), 400


@app.route('/api/llm/test', methods=['POST'])
def test_llm():
    """Test LLM connection."""
    data = request.get_json(silent=True) or {}
    config_name = data.get('config_name')

    try:
        result = ui_state.test_llm_connection(config_name)

        return jsonify({
            'success': result.success,
            'response_time': result.response_time,
            'error_message': result.error_message,
        })

    except Exception as e:
        logger.error(f"Error testing LLM: {e}")
        return jsonify({'error': str(e)}), 400


@app.route('/api/logs', methods=['GET'])
def get_logs():
    """Get system logs."""
    logs = list(ui_state.logs())

    return jsonify([
        {
            'timestamp': log.timestamp.isoformat(),
            'level': log.level,
            'message': log.message,
            'context': log.context,
        }
        for log in logs[-50:]  # Last 50 logs
    ])


@app.route('/api/llm/activate', methods=['POST'])
def activate_llm_configuration():
    """Activate a saved LLM configuration."""

    data = request.get_json(silent=True) or {}
    config_name = data.get('config_name')

    if not config_name:
        return jsonify({'error': 'config_name is required'}), 400

    try:
        ui_state.set_active_llm_config(config_name)
        return jsonify({'success': True, 'active_config': config_name})
    except Exception as exc:  # pylint: disable=broad-except
        logger.error("Error activating LLM config %s: %s", config_name, exc)
        return jsonify({'error': str(exc)}), 400


@app.route('/api/projects/upload', methods=['POST'])
def upload_project():
    """Handle project archive uploads for code conversion."""

    if 'project' not in request.files:
        return jsonify({'error': 'No project file provided'}), 400

    project_file = request.files['project']
    if project_file.filename == '':
        return jsonify({'error': 'Empty filename provided'}), 400

    filename = secure_filename(project_file.filename) or 'project-archive'
    identifier = f"upload-{uuid4().hex}"
    upload_dir = Path('uploads')
    upload_dir.mkdir(parents=True, exist_ok=True)

    started = False

    try:
        data = project_file.read()
        total_bytes = len(data)
        destination = upload_dir / f"{identifier}-{filename}"

        ui_state.start_upload(
            identifier,
            source=UploadSource(
                kind=UploadSourceType.ARCHIVE,
                location=str(destination),
                display_name=filename,
            ),
            bytes_total=total_bytes or None,
        )
        started = True

        if total_bytes:
            ui_state.update_upload(identifier, bytes_uploaded=total_bytes)

        destination.write_bytes(data)
        ui_state.complete_upload(identifier, message='Upload completed successfully')
        ui_state.append_log(
            'info',
            f'Project uploaded: {filename}',
            context=f'upload_id={identifier}',
        )

        return jsonify({
            'success': True,
            'upload_id': identifier,
            'filename': filename,
            'bytes': total_bytes,
        })

    except Exception as exc:  # pylint: disable=broad-except
        if started:
            ui_state.fail_upload(identifier, message=str(exc))
        logger.error("Upload failed for %s: %s", filename, exc)
        ui_state.append_log('error', f'Upload failed for {filename}', context=str(exc))
        return jsonify({'error': f'Upload failed: {exc}'}), 500


@app.route('/api/uploads', methods=['GET'])
def list_uploads():
    """Return current project upload sessions for the UI."""

    uploads = [
        {
            'upload_id': session.identifier,
            'display_name': session.source.display_name or session.source.location,
            'status': session.status,
            'bytes_uploaded': session.bytes_uploaded,
            'bytes_total': session.bytes_total,
            'progress': session.progress,
            'message': session.message,
        }
        for session in ui_state.uploads()
    ]

    uploads.sort(key=lambda item: item['upload_id'], reverse=True)
    return jsonify(uploads)


if __name__ == '__main__':
    print("=" * 60)
    print("Starting Helix Web UI")
    print("=" * 60)
    print(f"WASM Testing: {'Enabled' if test_agent else 'Disabled'}")
    print(f"LLM Provider: {ui_state.get_active_llm_config().provider.value}")
    print("=" * 60)
    print("\nOpen your browser to: http://localhost:5000")
    print("=" * 60)

    app.run(debug=True, host='0.0.0.0', port=5000)