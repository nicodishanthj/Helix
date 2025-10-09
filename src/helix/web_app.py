"""Flask web application for Helix UI."""

from flask import Flask, render_template, jsonify, request, send_from_directory
from flask_cors import CORS
from pathlib import Path
import logging

from helix.controlpane.enhanced_ui_state import EnhancedControlPaneUIState
from helix.controlpane.llm_ui_state import LLMEnabledUIState
from helix.agents.continuous_test_agent import ContinuousTestAgent, ContinuousTestConfig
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
    return jsonify({
        'status': 'online',
        'wasm_enabled': test_agent is not None,
        'llm_configured': ui_state.get_active_llm_config().is_configured(),
        'active_llm': ui_state.get_active_llm_config().model,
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
    """Get all LLM configurations."""
    return jsonify(ui_state.list_llm_configs())


@app.route('/api/llm/tests', methods=['GET'])
def get_llm_tests():
    """Return recorded LLM connection tests."""
    return jsonify(ui_state.get_llm_test_history())


@app.route('/api/llm/configure', methods=['POST'])
def configure_llm():
    """Configure LLM provider."""
    data = request.json

    try:
        config = ui_state.configure_llm_provider(
            provider=data['provider'],
            api_key=data['api_key'],
            model=data.get('model'),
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
    data = request.json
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