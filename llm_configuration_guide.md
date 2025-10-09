# LLM Configuration Guide for Helix

## Overview

Helix allows you to configure and use different LLM providers through a unified interface. You can provide API keys, choose models, and manage configurations directly through the UI or programmatically.

## 🚀 Quick Start

### Option 1: Through UI (Recommended)

```python
from helix.controlpane.llm_ui_state import LLMEnabledUIState

# Initialize UI state
ui_state = LLMEnabledUIState()

# Configure your LLM provider
ui_state.configure_llm_provider(
    provider="anthropic",
    api_key="sk-ant-api03-YOUR_KEY_HERE",
    model="claude-sonnet-4-5-20250929",
    config_name="my_claude"
)

# Test the connection
test_result = ui_state.test_llm_connection("my_claude")
if test_result.success:
    print(f"✓ Connected! Response time: {test_result.response_time}s")
```

### Option 2: Environment Variables

```bash
# Set environment variable
export ANTHROPIC_API_KEY="sk-ant-api03-YOUR_KEY_HERE"
export OPENAI_API_KEY="sk-YOUR_KEY_HERE"
```

```python
# Helix automatically loads from environment
from helix.config.llm_config import LLMConfig, LLMProvider

config = LLMConfig(
    provider=LLMProvider.ANTHROPIC,
    # api_key will be loaded from ANTHROPIC_API_KEY automatically
    model="claude-sonnet-4-5-20250929"
)

print(f"API key loaded: {config.api_key is not None}")
```

---

## 📋 Supported Providers

### 1. **Anthropic Claude** (Recommended)

```python
ui_state.configure_llm_provider(
    provider="anthropic",
    api_key="sk-ant-api03-...",
    model="claude-sonnet-4-5-20250929",  # or claude-opus-4-20250514
    temperature=0.3,
    max_tokens=4096
)
```

**Available Models:**
- `claude-sonnet-4-5-20250929` - Balanced (recommended)
- `claude-opus-4-20250514` - Most capable
- `claude-3-5-sonnet-20241022` - Previous generation

**Get API Key:** https://console.anthropic.com/

---

### 2. **OpenAI GPT**

```python
ui_state.configure_llm_provider(
    provider="openai",
    api_key="sk-...",
    model="gpt-4-turbo-preview",  # or gpt-4, gpt-3.5-turbo
    temperature=0.3,
    max_tokens=4096
)
```

**Available Models:**
- `gpt-4-turbo-preview` - Latest GPT-4
- `gpt-4` - Standard GPT-4
- `gpt-3.5-turbo` - Fast and cheap

**Get API Key:** https://platform.openai.com/api-keys

---

### 3. **Azure OpenAI**

```python
ui_state.configure_llm_provider(
    provider="azure_openai",
    api_key="YOUR_AZURE_KEY",
    model="gpt-4",
    endpoint="https://your-resource.openai.azure.com/openai/deployments/your-deployment",
    extra_params={
        "api_version": "2024-02-15-preview"
    }
)
```

**Get Started:** https://azure.microsoft.com/en-us/products/ai-services/openai-service

---

### 4. **Google Gemini**

```python
ui_state.configure_llm_provider(
    provider="google",
    api_key="YOUR_GOOGLE_API_KEY",
    model="gemini-pro",
    temperature=0.3
)
```

**Available Models:**
- `gemini-pro` - Text generation
- `gemini-pro-vision` - Multimodal

**Get API Key:** https://makersuite.google.com/app/apikey

---

### 5. **Ollama (Local - No API Key!)** ⭐

```python
ui_state.configure_llm_provider(
    provider="ollama",
    api_key=None,  # Not needed!
    model="codellama",
    endpoint="http://localhost:11434/api/generate"
)
```

**Setup Ollama:**
```bash
# 1. Install Ollama
curl -fsSL https://ollama.ai/install.sh | sh

# 2. Pull a model
ollama pull codellama
# or
ollama pull llama2
ollama pull mistral

# 3. Start Ollama (runs automatically)
ollama serve
```

**Available Models:**
- `codellama` - Best for code
- `llama2` - General purpose
- `mistral` - Fast and capable
- `phi` - Small and efficient

**Advantages:**
- ✅ **Free** - No API costs
- ✅ **Private** - Data never leaves your machine
- ✅ **Fast** - No network latency
- ✅ **Offline** - Works without internet

---

### 6. **Custom Endpoint**

```python
ui_state.configure_llm_provider(
    provider="custom",
    api_key="YOUR_CUSTOM_KEY",
    model="custom-model",
    endpoint="https://your-llm-api.com/v1/generate",
    extra_params={
        "custom_param": "value"
    }
)
```

---

## 🎯 Configuration Methods

### Method 1: Direct Configuration

```python
from helix.controlpane.llm_ui_state import LLMEnabledUIState

ui_state = LLMEnabledUIState()

# Configure with all parameters
config = ui_state.configure_llm_provider(
    provider="anthropic",
    api_key="sk-ant-api03-...",
    model="claude-sonnet-4-5-20250929",
    config_name="production",
    temperature=0.2,      # Lower = more deterministic
    max_tokens=8192,      # Maximum response length
    timeout=60,           # Request timeout in seconds
    streaming=False,      # Enable streaming responses
    retries=3,            # Number of retries on failure
    cache_responses=True  # Cache responses for efficiency
)
```

### Method 2: Using Presets

```python
# Load a preset configuration
config = ui_state.load_preset_config("anthropic_claude")

# Add to manager with your API key
ui_state.llm_config_manager.add_config("my_config", config)
ui_state.update_llm_api_key("my_config", "sk-ant-api03-...")

# Set as active
ui_state.set_active_llm_config("my_config")
```

**Available Presets:**
- `anthropic_claude` - Claude Sonnet
- `openai_gpt4` - GPT-4 Turbo
- `openai_gpt35` - GPT-3.5 Turbo
- `google_gemini` - Gemini Pro
- `local_ollama` - Local Ollama

### Method 3: From Dictionary

```python
from helix.config.llm_config import LLMConfig

config_data = {
    "provider": "anthropic",
    "api_key": "sk-ant-api03-...",
    "model": "claude-sonnet-4-5-20250929",
    "temperature": 0.3,
    "max_tokens": 4096
}

config = LLMConfig.from_dict(config_data)
ui_state.llm_config_manager.add_config("from_dict", config)
```

---

## 🔧 Managing Configurations

### List All Configurations

```python
configs = ui_state.list_llm_configs()

for name, info in configs.items():
    print(f"{name}:")
    print(f"  Provider: {info['provider']}")
    print(f"  Model: {info['model']}")
    print(f"  API Key: {'✓' if info['api_key_configured'] else '✗'}")
```

### Switch Active Configuration

```python
# Switch to different configuration
ui_state.set_active_llm_config("my_gpt4")

# Get current active config
active = ui_state.get_active_llm_config()
print(f"Using: {active.provider} / {active.model}")
```

### Update API Key

```python
# Update API key without recreating config
ui_state.update_llm_api_key("my_config", "new-api-key-here")
```

### Remove Configuration

```python
ui_state.remove_llm_config("old_config")
```

---

## ✅ Testing LLM Connection

### Test Active Configuration

```python
result = ui_state.test_llm_connection()

if result.success:
    print(f"✓ Connection successful!")
    print(f"Response time: {result.response_time:.2f}s")
    print(f"Model info: {result.model_info}")
else:
    print(f"✗ Connection failed: {result.error_message}")
```

### Test Specific Configuration

```python
result = ui_state.test_llm_connection("my_gpt4")
```

### View All Test Results

```python
results = ui_state.get_llm_test_results()

for result in results:
    status = "✓" if result.success else "✗"
    print(f"{status} {result.timestamp}: {result.response_time:.2f}s")
```

---

## 📊 Usage Statistics

```python
stats = ui_state.get_llm_usage_stats()

print(f"Total analyses: {stats['total_analyses']}")
print(f"Active provider: {stats['llm_provider']}")
print(f"Active model: {stats['llm_model']}")
print(f"Successful tests: {stats['successful_tests']}")
print(f"Failed tests: {stats['failed_tests']}")
print(f"Avg response time: {stats['average_response_time']:.2f}s")
```

---

## 🎨 UI Integration

The React component provides a visual interface for:

1. **Provider Selection** - Dropdown to choose provider
2. **API Key Input** - Secure password field
3. **Model Selection** - Dropdown with available models
4. **Advanced Settings** - Temperature, max tokens, etc.
5. **Test Connection** - Button to test configuration
6. **Save Configuration** - Persist settings
7. **Saved Configs List** - View and switch between configs
8. **Usage Statistics** - View LLM usage metrics

See the React component in the artifacts above for the full UI implementation.

---

## 🔐 Security Best Practices

### 1. **Never Hardcode API Keys**

❌ **Bad:**
```python
config = ui_state.configure_llm_provider(
    provider="anthropic",
    api_key="sk-ant-api03-hardcoded-key-bad"  # DON'T DO THIS!
)
```

✅ **Good:**
```python
import os

api_key = os.getenv("ANTHROPIC_API_KEY")
config = ui_state.configure_llm_provider(
    provider="anthropic",
    api_key=api_key
)
```

### 2. **Use Environment Variables**

```bash
# .env file (add to .gitignore!)
ANTHROPIC_API_KEY=sk-ant-api03-...
OPENAI_API_KEY=sk-...
```

```python
from dotenv import load_dotenv
load_dotenv()

# Keys automatically loaded
config = LLMConfig(provider=LLMProvider.ANTHROPIC)
```

### 3. **Rotate Keys Regularly**

```python
# Update key when rotating
ui_state.update_llm_api_key("production", new_key)
```

### 4. **Use Local LLM for Sensitive Data**

```python
# For sensitive code analysis, use local Ollama
ui_state.configure_llm_provider(
    provider="ollama",
    api_key=None,  # No key needed - data stays local
    model="codellama"
)
```

---

## ⚙️ Advanced Configuration

### Custom Timeout and Retries

```python
config = ui_state.configure_llm_provider(
    provider="anthropic",
    api_key="...",
    timeout=120,      # 2 minutes
    retries=5,        # Retry 5 times
    extra_params={
        "retry_delay": 2  # Wait 2 seconds between retries
    }
)
```

### Streaming Responses

```python
config = ui_state.configure_llm_provider(
    provider="anthropic",
    api_key="...",
    streaming=True  # Enable streaming
)
```

### Response Caching

```python
config = ui_state.configure_llm_provider(
    provider="anthropic",
    api_key="...",
    cache_responses=True  # Cache identical requests
)
```

### Multiple Configurations for Different Tasks

```python
# High-accuracy config for analysis
ui_state.configure_llm_provider(
    provider="anthropic",
    api_key="...",
    model="claude-opus-4-20250514",
    config_name="analysis",
    temperature=0.1,  # Very deterministic
    max_tokens=4096
)

# Fast config for simple tasks
ui_state.configure_llm_provider(
    provider="openai",
    api_key="...",
    model="gpt-3.5-turbo",
    config_name="fast",
    temperature=0.3,
    max_tokens=2048
)

# Local config for privacy
ui_state.configure_llm_provider(
    provider="ollama",
    model="codellama",
    config_name="private"
)

# Switch based on task
ui_state.set_active_llm_config("analysis")  # For important analysis
ui_state.set_active_llm_config("fast")      # For quick tasks
ui_state.set_active_llm_config("private")   # For sensitive code
```

---

## 🐛 Troubleshooting

### Problem: API Key Not Working

```python
# Test connection to diagnose
result = ui_state.test_llm_connection()

if not result.success:
    print(f"Error: {result.error_message}")
    
    # Common issues:
    # 1. Invalid API key format
    # 2. Expired API key
    # 3. Insufficient credits
    # 4. Rate limit exceeded
```

### Problem: Timeout Errors

```python
# Increase timeout
config = ui_state.configure_llm_provider(
    provider="anthropic",
    api_key="...",
    timeout=180,  # 3 minutes
    max_tokens=2048  # Reduce tokens for faster response
)
```

### Problem: Local Ollama Not Working

```bash
# Check if Ollama is running
curl http://localhost:11434/api/tags

# If not, start it
ollama serve

# Pull model if missing
ollama pull codellama
```

### Problem: Connection Refused

```python
# Check endpoint URL
config = ui_state.get_active_llm_config()
print(f"Endpoint: {config.endpoint}")

# Update if incorrect
ui_state.configure_llm_provider(
    provider="anthropic",
    api_key="...",
    endpoint="https://api.anthropic.com/v1/messages"
)
```

---

## 💡 Tips and Best Practices

### 1. **Start with Presets**
```python
# Use presets to get started quickly
config = ui_state.load_preset_config("anthropic_claude")
```

### 2. **Test Before Using**
```python
# Always test after configuration
result = ui_state.test_llm_connection()
if not result.success:
    print("Fix configuration before proceeding")
```

### 3. **Use Appropriate Temperature**
```python
# Code generation: 0.2-0.3 (more deterministic)
# Creative writing: 0.7-0.9 (more creative)
# Analysis: 0.1-0.2 (very precise)
```

### 4. **Monitor Usage**
```python
# Check stats regularly
stats = ui_state.get_llm_usage_stats()
print(f"API calls: {stats['total_analyses']}")
```

### 5. **Use Local LLM for Development**
```python
# Save API costs during development
ui_state.configure_llm_provider(
    provider="ollama",
    model="codellama",
    config_name="dev"
)
```

---

## 📝 Complete Example

```python
from helix.controlpane.llm_ui_state import LLMEnabledUIState
from helix.data.change_history import ChangeHistoryDatabase
import os

# Initialize
history_db = ChangeHistoryDatabase()
ui_state = LLMEnabledUIState(history_db=history_db)

# Configure production LLM
ui_state.configure_llm_provider(
    provider="anthropic",
    api_key=os.getenv("ANTHROPIC_API_KEY"),
    model="claude-sonnet-4-5-20250929",
    config_name="production",
    temperature=0.3,
    max_tokens=4096
)

# Configure local LLM for development
ui_state.configure_llm_provider(
    provider="ollama",
    model="codellama",
    config_name="development"
)

# Test production config
result = ui_state.test_llm_connection("production")
if result.success:
    print(f"✓ Production LLM ready ({result.response_time:.2f}s)")
    
    # Set as active
    ui_state.set_active_llm_config("production")
    
    # Now use Helix with this LLM
    # ... your Helix workflow here ...
    
else:
    print(f"✗ Production LLM failed, using local")
    ui_state.set_active_llm_config("development")

# View statistics
stats = ui_state.get_llm_usage_stats()
print(f"\nUsage: {stats['total_analyses']} analyses")
print(f"Provider: {stats['llm_provider']}")
print(f"Model: {stats['llm_model']}")
```

---

## 🚀 Next Steps

1. **Choose a provider** - Start with Ollama (free) or Anthropic Claude (best quality)
2. **Get API key** - Or install Ollama for local use
3. **Configure in UI** - Use the React UI or Python API
4. **Test connection** - Verify everything works
5. **Start using Helix** - Begin analyzing and upgrading code!

---

## 📚 Additional Resources

- **Anthropic Claude Docs:** https://docs.anthropic.com/
- **OpenAI API Docs:** https://platform.openai.com/docs/
- **Ollama Documentation:** https://ollama.ai/
- **Helix Documentation:** See `docs/architecture.md`

---

## ❓ FAQ

**Q: Which provider is best?**
A: For code analysis, Claude Sonnet 4.5 is recommended for quality. For budget/privacy, use Ollama locally.

**Q: Can I use multiple providers?**
A: Yes! Configure multiple and switch between them as needed.

**Q: Is my API key secure?**
A: Keys are stored in memory only and never logged. Use environment variables for additional security.

**Q: Can I use Helix offline?**
A: Yes, with Ollama! No internet connection needed.

**Q: What if I run out of API credits?**
A: Switch to a different configured provider or use Ollama locally.

---

## 📞 Support

For issues or questions about LLM configuration:
1. Check the troubleshooting section above
2. Review the logs: `ui_state.logs()`
3. Test your configuration: `ui_state.test_llm_connection()`
4. File an issue with error details