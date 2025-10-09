# WebAssembly Testing Setup for Helix

This guide explains how to set up and use WebAssembly-based continuous testing in the Helix project.

## Overview

The WASM testing system provides:

- **Continuous Testing**: Automatic testing of all code changes in a sandboxed WebAssembly environment
- **Change Tracking**: Complete history of all modifications with test results
- **Approval Workflow**: User approval required before deploying changes
- **Status Monitoring**: Real-time tracking of test results and deployment status
- **Rollback Capability**: Ability to revert deployed changes if issues arise

## Architecture

```
┌─────────────────────────────────────────────────────────┐
│           EnhancedControlPaneUIState                     │
│  (Orchestrates the entire workflow)                      │
└────────────┬────────────────────────────────────────────┘
             │
    ┌────────┼────────┐
    │                 │
┌───▼──────────┐  ┌──▼──────────────┐
│ Change       │  │ Continuous      │
│ History DB   │  │ Test Agent      │
└───┬──────────┘  └──┬──────────────┘
    │                │
    │            ┌───▼──────────────┐
    │            │ WASM Executor    │
    │            │ (Sandboxed)      │
    └────────────┴──────────────────┘
```

## Installation

### 1. Install WASM Runtime

```bash
pip install wasmtime
```

### 2. Add New Files to Project

Add these new modules to your `src/helix/` directory:

- `src/helix/controlpane/wasm_test_runner.py`
- `src/helix/data/change_history.py`
- `src/helix/agents/continuous_test_agent.py`
- `src/helix/controlpane/enhanced_ui_state.py`
- `examples/demo_with_wasm_testing.py`

### 3. Prepare WASM Test Module

You need a WebAssembly module that can execute Python code. Options:

#### Option A: Use Python-WASM (Pyodide)
```bash
# Download pre-built Python WASM module
wget https://github.com/pyodide/pyodide/releases/download/0.24.1/python.wasm
```

#### Option B: Build Custom WASM Module
Create a simple test runner that validates Python code:

```python
# test_runner.py
import sys

def run_tests(code):
    try:
        exec(code)
        return 0
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1

if __name__ == "__main__":
    code = sys.stdin.read()
    sys.exit(run_tests(code))
```

Then compile to WASM using a tool like `wasi-sdk` or `emscripten`.

## Usage

### Basic Workflow

```python
from pathlib import Path
from helix.agents.continuous_test_agent import ContinuousTestAgent, ContinuousTestConfig
from helix.controlpane.enhanced_ui_state import EnhancedControlPaneUIState
from helix.data.change_history import ChangeHistoryDatabase

# Initialize components
history_db = ChangeHistoryDatabase()

test_config = ContinuousTestConfig(
    wasm_module_path=Path("./python.wasm"),
    auto_test_on_change=True,
    require_all_tests_pass=True,
)

test_agent = ContinuousTestAgent(test_config, history_db)

ui_state = EnhancedControlPaneUIState(
    test_agent=test_agent,
    history_db=history_db,
)

# Propose a code change
original_code = "def add(a, b): return a + b"
modified_code = "def add(a, b): return a + b + 1"

change = ui_state.propose_code_change(
    change_id="change-001",
    application="myapp",
    component="math_utils",
    original_code=original_code,
    modified_code=modified_code,
    reason="Fix calculation error",
    proposed_by="developer",
)

# Automatic testing happens here
print(f"Tests run: {change.total_tests_run}")
print(f"Tests passed: {change.tests_passed}")

# Review pending changes
pending = list(ui_state.get_pending_approvals())
for entry in pending:
    print(f"{entry.change_id}: {entry.reason}")
    print(f"  Pass rate: {entry.test_pass_rate:.1f}%")

# Approve change (after validation)
if change.tests_passed > 0:
    approved = ui_state.approve_code_change(
        "change-001",
        approved_by="team_lead",
    )
    print(f"Approved at: {approved.approved_at}")

# Deploy when safe
if approved.is_safe_to_deploy:
    deployed = ui_state.deploy_change("change-001")
    print(f"Deployed at: {deployed.deployed_at}")

# Rollback if needed
ui_state.rollback_change(
    "change-001",
    reason="Performance regression detected",
)
```

### Running the Demo

```bash
# Run the enhanced demo
python examples/demo_with_wasm_testing.py ./python.wasm
```

## API Reference

### EnhancedControlPaneUIState

Main interface for managing code changes with testing.

#### Methods

- **`propose_code_change()`**: Submit a new code modification
- **`approve_code_change()`**: Approve change after validation
- **`reject_code_change()`**: Reject a proposed change
- **`deploy_change()`**: Deploy an approved change
- **`rollback_change()`**: Revert a deployed change
- **`get_pending_approvals()`**: List changes awaiting approval
- **`get_safe_to_deploy()`**: List changes ready for deployment
- **`retest_change()`**: Manually re-run tests

### ContinuousTestAgent

Agent that executes tests in WASM sandbox.

#### Methods

- **`test_change()`**: Run tests for a specific change
- **`validate_for_approval()`**: Check if change is safe to approve
- **`retest_all_pending()`**: Re-run tests for all pending changes
- **`get_test_summary()`**: Get test statistics for a change

### ChangeHistoryDatabase

Stores all change records and test results.

#### Methods

- **`add_entry()`**: Store a new change record
- **`update_entry()`**: Modify an existing entry
- **`add_test_result()`**: Add test result to a change
- **`list_by_application()`**: Get changes for specific app
- **`list_by_status()`**: Filter by approval status
- **`get_statistics()`**: Calculate aggregate metrics

## Change Lifecycle

1. **Proposal**: Change is proposed via `propose_code_change()`
   - Creates history entry with `status='pending'`
   - Registers UI suggestion
   - Automatically runs initial tests

2. **Testing**: Continuous testing validates the change
   - Tests run in isolated WASM sandbox
   - Results stored in change history
   - Pass/fail status tracked

3. **Review**: Human reviews test results
   - View pending approvals
   - Check test pass rates
   - Review error logs

4. **Approval**: Authorized user approves or rejects
   - Final validation tests run automatically
   - Only changes with passing tests can be approved
   - Approval metadata (who, when) recorded

5. **Deployment**: Approved changes are deployed
   - Only "safe" changes can be deployed
   - Deployment timestamp recorded
   - System tracks deployment status

6. **Monitoring**: Track deployed changes
   - Monitor for issues
   - View deployment history
   - Rollback if needed

## Configuration

### ContinuousTestConfig Options

```python
config = ContinuousTestConfig(
    wasm_module_path=Path("./test.wasm"),  # Required
    auto_test_on_change=True,              # Test on proposal
    test_timeout_seconds=300,              # Max test duration
    max_retries=3,                         # Retry failed tests
    require_all_tests_pass=True,           # All tests must pass
)
```

## Security Considerations

- **Sandboxing**: All code runs in WebAssembly sandbox
- **No Network Access**: WASM modules cannot make network calls
- **File System Isolation**: Limited file system access via preopened directories
- **Resource Limits**: Memory and CPU constraints enforced
- **Approval Required**: Human approval needed before deployment

## Monitoring and Metrics

View statistics for any application:

```python
stats = ui_state.get_statistics("myapp")
print(f"Total changes: {stats['total_changes']}")
print(f"Pending: {stats['pending']}")
print(f"Approved: {stats['approved']}")
print(f"Test pass rate: {stats['overall_test_pass_rate']:.1f}%")
```

## Troubleshooting

### WASM Module Not Found
```
Error: WebAssembly module not found: /path/to/module.wasm
```
**Solution**: Verify the path to your WASM module is correct.

### Tests Fail to Execute
```
Error: wasmtime runtime is not installed
```
**Solution**: Install wasmtime: `pip install wasmtime`

### Approval Blocked
```
Error: Change cannot be approved - validation failed
```
**Solution**: Review test logs, fix issues, then retest with `retest_change()`.

## Best Practices

1. **Always Review Test Results**: Don't approve changes without reviewing test output
2. **Use Descriptive Change IDs**: Make tracking easier with clear identifiers
3. **Add Tags**: Use tags for filtering and organizing changes
4. **Monitor Deployments**: Watch for issues after deployment
5. **Test Before Approval**: Run `validate_for_approval()` before approving
6. **Keep History**: Don't delete change records - they're valuable for auditing

## Integration with Existing Agents

The continuous test agent integrates with your orchestrator:

```python
from helix.controlpane.orchestrator import Orchestrator

# Add test agent to orchestrator
orchestrator = Orchestrator([
    discovery_agent,
    analysis_agent,
    execution_agent,
    test_agent,  # Add here
])

# Schedule test task
task = UpgradeTask(
    "test-1",
    "myapp",
    {"type": "continuous_test", "change_id": "change-001"},
)

result = orchestrator.schedule(task)
```

## Future Enhancements

- [ ] Parallel test execution
- [ ] Test result caching
- [ ] Performance benchmarking in WASM
- [ ] Integration test support
- [ ] Automated rollback on failure detection
- [ ] Test coverage metrics
- [ ] Visual diff viewer in UI

## Support

For issues or questions:
1. Check the logs in `ui_state.logs()`
2. Review test results in change history
3. Consult the architecture documentation
4. File an issue with detailed error logs