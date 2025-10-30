#!/usr/bin/env python3
"""
Startup script for IFC Desktop GUI

This script starts the tkinter desktop application for IFC analysis.
"""

import sys
import tkinter as tk
from pathlib import Path

# Add src to path
src_path = Path(__file__).parent / "src"
sys.path.insert(0, str(src_path))

try:
    from src.gui_app import IFCAnalyzerGUI
    
    print("🖥️  Starting IFC Desktop Application...")
    print("📂 Use the GUI to select and analyze IFC files")
    print("⚡ Close the window to exit the application")
    print("-" * 50)
    
    # Create and run GUI
    root = tk.Tk()
    app = IFCAnalyzerGUI(root)
    root.mainloop()
    
except Exception as e:
    print(f"❌ Error starting GUI application: {e}")
    print("📋 Make sure you have installed all dependencies:")
    print("   pip install -r requirements.txt")
    print("🖥️  Note: GUI requires tkinter (usually included with Python)")
    sys.exit(1)