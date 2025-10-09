"""Launcher for Helix Web UI."""

import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / "src"))

# Import and run
from helix.web_app import app

if __name__ == '__main__':
    print("=" * 60)
    print("Starting Helix Web UI")
    print("=" * 60)
    print("\nOpen your browser to: http://localhost:5000")
    print("=" * 60)

    app.run(debug=True, host='0.0.0.0', port=5000)