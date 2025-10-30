#!/usr/bin/env python3
"""
Startup script for IFC Web Interface

This script starts the Flask web application for IFC analysis.
"""

import sys
from pathlib import Path

# Add src to path
src_path = Path(__file__).parent / "src"
sys.path.insert(0, str(src_path))

try:
    from src.web_app import app
    print("🌐 Starting IFC Web Interface...")
    print("📂 Upload IFC files and analyze them through your browser")
    print("🔗 Open your browser and go to: http://localhost:8080")
    print("⚡ Press Ctrl+C to stop the server")
    print("-" * 50)
    
    app.run(debug=False, host='0.0.0.0', port=8080)
except KeyboardInterrupt:
    print("\n👋 Server stopped. Goodbye!")
except Exception as e:
    print(f"❌ Error starting web interface: {e}")
    print("📋 Make sure you have installed all dependencies:")
    print("   pip install -r requirements.txt")
    sys.exit(1)