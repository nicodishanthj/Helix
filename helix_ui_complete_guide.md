# Helix UI - Complete Guide

## 📱 Overview

The Helix UI is a comprehensive dashboard for managing Python application upgrades. It consists of **8 main tabs** plus a top navigation bar with system-wide features.

---

## 🎯 UI Structure

```
┌────────────────────────────────────────────────────────┐
│  Top Navigation Bar                                     │
│  [Logo] [Search] [Notifications] [User Menu]          │
└────────────────────────────────────────────────────────┘
┌──────────┬─────────────────────────────────────────────┐
│          │                                              │
│ Sidebar  │         Main Content Area                   │
│          │                                              │
│ - Overview                                              │
│ - Applications                                          │
│ - Approvals (2)                                         │
│ - Testing                                               │
│ - History                                               │
│ - Analytics                                             │
│ - LLM Config                                            │
│ - Settings                                              │
│          │                                              │
│ System   │                                              │
│ Status   │                                              │
└──────────┴─────────────────────────────────────────────┘
```

---

## 🏠 Tab 1: Overview (Dashboard)

**Purpose:** High-level view of your entire Helix system

### Features:

#### 1. **Stats Cards** (Top Row)
- **Total Applications**: Number of apps being managed
- **Pending Approvals**: Changes waiting for review
- **Upgrades This Week**: Recent upgrade activity
- **Average Risk Score**: Overall risk assessment

#### 2. **Quick Actions** (3 Big Buttons)
- **Discover New Apps**: Scan repositories to find Python projects
- **Run Analysis**: Start analyzing applications for upgrades
- **Upload Project**: Manually add a new Python project

#### 3. **Active Applications** (Left Column)
Shows all applications with:
- Application name
- Current Python version
- Target Python version
- Status (analyzing/ready/testing)
- Risk level (low/medium/high)

#### 4. **Recent Activity** (Right Column)
Live feed of:
- Test results
- Analysis completions
- Approvals
- Deployments
- Errors

### Use Cases:
- Quick health check of all systems
- See what needs attention
- Jump to specific tasks
- Monitor real-time activity

---

## 📦 Tab 2: Applications

**Purpose:** Manage all Python applications in your organization

### Features:

#### 1. **Applications Table**
Columns:
- **Application Name**: e.g., "payments-api"
- **Current Version**: e.g., "Python 3.10"
- **Target Version**: e.g., "Python 3.12"
- **Status**: analyzing | ready | testing | deployed
- **Risk**: Low | Medium | High
- **Actions**: View Details button

#### 2. **Actions**
- **Add Application**: Upload new Python project
- **View Details**: Deep dive into specific app
- **Filter/Search**: Find specific applications
- **Sort**: By version, status, risk

#### 3. **Application Details Page** (Click any app)
Shows:
- Repository information
- Dependency list
- Upgrade history
- Test results
- Risk analysis
- Code changes

### Example Workflow:
```
1. User clicks "Add Application"
2. Uploads Python project or enters Git URL
3. Helix scans project structure
4. Shows Python version, dependencies
5. User confirms and adds to dashboard
6. Application appears in table
```

---

## ✅ Tab 3: Approvals (Most Important!)

**Purpose:** Review and approve AI-generated code changes

### Features:

#### 1. **Pending Approvals List**
Each approval card shows:
- **Change ID**: e.g., "change-001"
- **Application**: Which app is being modified
- **Component**: Which file is changing
- **Reason**: Why the change is needed
- **Test Results**: e.g., "5/5 tests passed"
- **Risk Score**: e.g., "0.15 (LOW)"

#### 2. **Action Buttons**
- **👁️ View Diff**: See code changes side-by-side
- **✅ Approve**: Accept and queue for deployment
- **❌ Reject**: Decline the change
- **🔄 Retest**: Run tests again

#### 3. **Detailed View** (Click "View Diff")
Shows:
- **Original Code** (left)
- **Modified Code** (right)
- **Highlighted Changes** (what's different)
- **Test Output** (console logs)
- **LLM Explanation** (why change was made)
- **Risk Assessment** (detailed breakdown)

### Approval Workflow:
```
1. LLM generates code change
2. Automatic tests run in WASM sandbox
3. Change appears in "Approvals" tab
4. Human reviewer sees:
   - What changed
   - Why it changed
   - Test results
   - Risk score
5. Reviewer clicks "Approve" or "Reject"
6. If approved → Queued for deployment
7. If rejected → Change is discarded
```

### Example Approval Card:
```
┌─────────────────────────────────────────────────────┐
│ change-001                          [Needs Review]  │
│ payments-api / payment_processor.py                 │
│                                                     │
│ Reason: Add support for GBP and JPY currencies     │
│                                                     │
│ ┌──────────────┐  ┌──────────────┐                │
│ │ Test Results │  │ Risk Score   │                │
│ │   5/5 ✓      │  │   0.15       │                │
│ │   Passed     │  │   LOW        │                │
│ └──────────────┘  └──────────────┘                │
│                                                     │
│ [✓ Approve] [👁️ View Diff] [✗ Reject]            │
└─────────────────────────────────────────────────────┘
```

---

## 🧪 Tab 4: Testing

**Purpose:** Monitor all automated tests in WASM sandbox

### Features:

#### 1. **Testing Statistics**
- **Total Tests Run**: Lifetime count
- **Tests Passed**: Success count
- **Tests Failed**: Failure count
- **Success Rate**: Percentage

#### 2. **Recent Test Runs**
Table showing:
- Change ID
- Test type (unit/integration/security)
- Duration (e.g., "2.3s")
- Status (PASSED/FAILED)
- Timestamp
- Error details (if failed)

#### 3. **Test Details** (Click any test)
Shows:
- Full test output (stdout/stderr)
- Exit code
- Environment details
- Code that was tested
- Test configuration

#### 4. **Manual Test Trigger**
Button to rerun tests for specific changes

### Use Cases:
- Monitor test health
- Debug failing tests
- See test coverage
- Verify sandbox is working

---

## 📜 Tab 5: History

**Purpose:** Complete audit log of all changes

### Features:

#### 1. **Change History Timeline**
Shows every action:
- **Deployed**: Code went to production
- **Approved**: Human approved change
- **Tested**: Tests were executed
- **Rolled Back**: Change was reverted
- **Rejected**: Change was declined

#### 2. **Filter Options**
- By application
- By user (who performed action)
- By date range
- By status (success/failure)
- By change type

#### 3. **Detailed Event View**
Each event shows:
- Action type
- Application name
- User who performed action
- Timestamp
- Before/after code
- Associated test results
- Reason (if rollback)

#### 4. **Export Options**
- Export as CSV
- Export as JSON
- Generate PDF report

### Use Cases:
- Audit compliance
- Debugging deployments
- Understanding what changed when
- Rollback analysis

---

## 📊 Tab 6: Analytics

**Purpose:** Insights and trends about upgrades

### Features:

#### 1. **Key Metrics**
- **Upgrade Success Rate**: % of successful upgrades
- **Average Time to Deploy**: Discovery → Production time
- **Risk Distribution**: Breakdown of risk levels
- **Cost Savings**: Estimated developer time saved

#### 2. **Python Version Distribution**
Bar chart showing:
- How many apps on each Python version
- Target version compliance
- Upgrade progress over time

#### 3. **Trends Over Time**
Line graphs for:
- Upgrades per week/month
- Test pass rates
- Average risk scores
- LLM response times

#### 4. **Application Insights**
- Most upgraded applications
- Applications with highest risk
- Applications needing attention
- Upgrade velocity by team

#### 5. **LLM Usage Statistics**
- API calls made
- Tokens consumed
- Cost estimation
- Average response time
- Success rate

### Use Cases:
- Executive reports
- Team performance tracking
- Cost analysis
- Identifying problems
- Celebrating wins

---

## ⚡ Tab 7: LLM Configuration

**Purpose:** Configure AI models for code analysis

### Features:

#### 1. **Provider Selection**
Dropdown with options:
- Anthropic Claude
- OpenAI GPT
- Azure OpenAI
- Google Gemini
- Ollama (Local)
- Custom Endpoint

#### 2. **Configuration Form**
- **API Key**: Secure password input
- **Model**: Dropdown of available models
- **Endpoint**: Custom URL (if needed)
- **Temperature**: Slider (0.0 - 1.0)
- **Max Tokens**: Number input
- **Timeout**: Seconds

#### 3. **Test Connection**
Button that:
- Sends test request to LLM
- Shows response time
- Displays success/failure
- Shows error details if failed

#### 4. **Saved Configurations**
List of saved configs with:
- Configuration name
- Provider
- Model
- Status (Active/Inactive)
- "Set Active" button

#### 5. **Usage Statistics**
- Total analyses performed
- Current provider/model
- Successful tests
- Failed tests
- Average response time

### Workflow:
```
1. User selects "Anthropic" from dropdown
2. Enters API key in password field
3. Selects "claude-sonnet-4-5-20250929" model
4. Adjusts temperature to 0.3
5. Clicks "Test Connection"
6. System shows "✓ Connected (1.2s)"
7. User clicks "Save Configuration"
8. Config saved as "my_claude"
9. User clicks "Set Active"
10. All future analyses use this LLM
```

---

## ⚙️ Tab 8: Settings

**Purpose:** Configure Helix policies and system preferences

### Features:

#### 1. **Upgrade Policy Settings**
- **Target Python Versions**: Which versions to upgrade to
- **Auto-upgrade Window**: Days to wait before auto-upgrade
- **Manual Approval Requirements**:
  - ☑ Require for major versions
  - ☐ Require for minor versions
  - ☐ Require for patch versions

#### 2. **Risk Management Settings**
- **Max Simultaneous Upgrades**: How many at once
- **Rollback Error Threshold**: When to auto-rollback
- **Manual Approval Risk Level**: Which risk needs human approval

#### 3. **Notification Settings**
- Email notifications
- Slack integration
- Webhook URLs
- Alert thresholds

#### 4. **Repository Settings**
- Git credentials
- Default branch
- PR template
- Commit message format

#### 5. **Team Management**
- User roles
- Approval permissions
- Access control

#### 6. **WASM Sandbox Settings**
- Test timeout
- Resource limits
- Allowed operations

---

## 🔔 Top Navigation Features

### 1. **Search Bar**
- Search applications by name
- Search changes by ID
- Search by file name
- Jump to specific components

### 2. **Notifications Bell**
Shows:
- New approvals needed
- Test failures
- Deployments completed
- System alerts
- LLM connection issues

Click to see:
- Full notification list
- Mark as read
- Jump to related item

### 3. **User Menu**
- Profile settings
- API keys management
- Logout
- Help documentation
- System status

---

## 🎨 Sidebar Features

### System Status Panel
Shows real-time status of:
- **Discovery Agent**: 🟢 Online
- **Analysis Agent**: 🟢 Online
- **Test Agent**: 🟢 Online
- **LLM Connection**: 🟢 Connected

Click any status to see details:
- Last activity
- Error logs
- Restart option

---

## 🔄 Complete User Journey Example

### Scenario: Upgrading "payments-api" from Python 3.10 → 3.12

#### Step 1: Overview Tab
```
User logs in → Sees dashboard
Notices: "payments-api" status = "analyzing"
```

#### Step 2: Applications Tab
```
Clicks on "payments-api" → Views details
Sees: Current = 3.10, Target = 3.12
Clicks "Run Analysis" button
```

#### Step 3: Watch Discovery
```
Discovery Agent scans repository
Finds: 25 Python files, 12 dependencies
Identifies: 3 deprecated API calls
```

#### Step 4: LLM Analysis
```
Analysis Agent (powered by Claude):
1. Chunks code into logical pieces
2. Sends each chunk to LLM
3. LLM identifies issues
4. LLM generates fixes
```

#### Step 5: Testing Tab
```
User switches to "Testing" tab
Sees: Tests running in WASM sandbox
5/5 tests pass ✓
```

#### Step 6: Approvals Tab
```
Notification: "1 new approval needed"
User clicks "Approvals" tab
Sees change card:
  - change-001
  - payment_processor.py
  - "Update asyncio API for 3.12"
  - Tests: 5/5 passed
  - Risk: 0.08 (LOW)
  
User clicks "View Diff"
Reviews changes:
  OLD: asyncio.get_event_loop()
  NEW: asyncio.run()
  
User clicks "Approve"
```

#### Step 7: History Tab
```
Change moves to deployment queue
User can see in History:
  "2 min ago - Approved by tech_lead"
```

#### Step 8: Deployment
```
System automatically:
1. Creates Git branch
2. Commits changes
3. Creates Pull Request
4. Runs CI/CD tests
5. Deploys to staging
```

#### Step 9: Analytics Tab
```
User checks Analytics:
- Upgrade success rate: 94% → 95%
- Python 3.12 apps: 11 → 12
- Time to deploy: 2.1 days
```

---

## 🎯 Key UI Principles

### 1. **Everything is Visible**
- No hidden states
- Real-time updates
- Clear status indicators

### 2. **Human in the Loop**
- AI suggests, humans approve
- Clear approval workflow
- Easy to review changes

### 3. **Safety First**
- Test before deploy
- Show risk scores
- Easy rollback

### 4. **Transparency**
- Full audit log
- See why changes were made
- LLM explanations visible

---

## 💡 Pro Tips

### For Daily Use:
1. **Start with Overview** - Quick health check
2. **Check Approvals** - Address urgent items
3. **Monitor Testing** - Catch issues early
4. **Review Analytics** - Weekly trends

### For Troubleshooting:
1. **History Tab** - Find what changed
2. **Testing Tab** - See test output
3. **System Status** - Check agent health
4. **LLM Config** - Test connection

### For Reporting:
1. **Analytics Tab** - Generate metrics
2. **Export History** - Audit reports
3. **Screenshot Dashboard** - Executive updates

---

## 🚀 Coming Soon (Future Tabs)

- **Rollbacks Tab**: Manage and monitor rollbacks
- **Security Tab**: CVE tracking and security patches
- **Dependencies Tab**: Dependency graph visualization
- **Teams Tab**: Multi-team collaboration
- **Reports Tab**: Custom report builder

---

This comprehensive UI makes Helix powerful yet easy to use - AI does the heavy lifting, humans make the decisions, and everyone stays informed! 🎉