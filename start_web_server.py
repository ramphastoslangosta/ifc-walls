#!/usr/bin/env python3
"""
Simple script to start the IFC Walls web application
"""
import sys
from pathlib import Path

# Add src directory to path
src_path = Path(__file__).parent / "src"
sys.path.insert(0, str(src_path))

from web_app import app

if __name__ == "__main__":
    print("IFC Walls Web Application")
    print("=" * 40)
    print("Starting web server...")
    print("Available routes:")
    for rule in app.url_map.iter_rules():
        methods = list(rule.methods - {'HEAD', 'OPTIONS'})
        print(f"  {rule.rule} - {methods}")
    print()
    print("Web server running at: http://127.0.0.1:5000")
    print("Press Ctrl+C to stop the server")
    print()
    
    # Start the web application
    app.run(debug=True, host='127.0.0.1', port=5000, use_reloader=False)