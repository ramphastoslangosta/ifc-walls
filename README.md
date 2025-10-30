# IFC Building Elements Extractor

An advanced Python CLI tool to read IFC (Industry Foundation Classes) files and extract comprehensive information about walls and other building elements. This tool provides detailed analysis, multiple output formats, batch processing capabilities, and statistical reporting.

## Features

### Core Functionality
- **Wall Analysis**: Extract detailed wall information including dimensions, materials, relationships
- **Building Elements Summary**: Count and analyze all building elements (walls, doors, windows, slabs, beams, etc.)
- **Statistical Analysis**: Generate comprehensive statistics and material distribution reports
- **Batch Processing**: Process multiple IFC files simultaneously with parallel processing
- **Multiple Output Formats**: List, table, JSON, CSV formats with export capabilities

### Advanced Features
- **Material Analysis**: Track material usage and distribution across walls
- **Relationship Mapping**: Find connections between walls, openings, and building storeys
- **Geometric Properties**: Extract dimensions (height, width, length, area, volume)
- **Comprehensive Reports**: Generate detailed analysis reports combining all data
- **Parallel Processing**: Handle large datasets efficiently with concurrent processing
- **Export Capabilities**: Save detailed data to CSV files for further analysis

## Setup

1. Create and activate a virtual environment:
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate  # On macOS/Linux
   ```

2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

## User Interfaces

The IFC Building Elements Extractor now provides **three different interfaces** to suit your preferences:

### 🌐 Web Interface (Recommended for most users)
```bash
# Start the web server
python run_web.py

# Then open http://localhost:5000 in your browser
```
**Features:**
- Drag & drop file upload
- Interactive charts and visualizations
- Real-time processing status
- Export options (CSV, JSON, PDF reports)
- Batch processing with progress tracking
- Mobile-friendly responsive design

### 🖥️ Desktop GUI Application
```bash
# Start the desktop application
python run_gui.py
```
**Features:**
- Native desktop interface with tabs
- File browser integration
- Multi-threaded processing
- Export capabilities
- Batch processing with status tracking
- Cross-platform (Windows, macOS, Linux)

### ⌨️ Command Line Interface
```bash
# Basic wall ID list
python src/main.py building.ifc

# JSON format
python src/main.py building.ifc --format json
```
**Features:**
- Powerful for automation and scripting
- All analysis modes available
- Perfect for batch operations
- Integration with other tools

## Usage Examples

### Web Interface Usage
1. **Start the server:** `python run_web.py`
2. **Open browser:** Navigate to `http://localhost:5000`
3. **Upload files:** Drag & drop or click to select IFC files
4. **View results:** Interactive charts, tables, and statistics
5. **Export data:** Download CSV, JSON, or comprehensive reports

### GUI Application Usage
1. **Launch app:** `python run_gui.py`
2. **Select file:** Use Browse button or enter file path
3. **Choose options:** Select analysis types (detailed, statistics, etc.)
4. **Analyze:** Click Analyze button and view results in tabs
5. **Export:** Use export buttons for CSV, JSON, or text reports

### Command Line Usage

### Detailed Analysis Modes
```bash
# Detailed wall information with properties
python src/main.py building.ifc --detailed

# Statistical analysis
python src/main.py building.ifc --analysis

# Building elements summary
python src/main.py building.ifc --summary

# Comprehensive report
python src/main.py building.ifc --report
```

### Export and Output Options
```bash
# Export detailed data to CSV
python src/main.py building.ifc --export walls.csv

# Different output formats
python src/main.py building.ifc --detailed --format table
python src/main.py building.ifc --detailed --format csv
python src/main.py building.ifc --detailed --format json

# Limit results for large models
python src/main.py building.ifc --detailed --limit 20
```

### Batch Processing
```bash
# Process all IFC files in a directory
python src/batch_processor.py --directory /path/to/ifc/files/

# Process specific files
python src/batch_processor.py --files file1.ifc file2.ifc file3.ifc

# Save batch results as JSON
python src/batch_processor.py --directory models/ --output results.json

# Use parallel processing
python src/batch_processor.py --directory models/ --workers 8
```

## Example Outputs

### Basic Wall List
```
Found 4 walls in 'Building-Architecture.ifc':
  1. 1AQAupaRP1txwK1AGiN61V
  2. 3wdauVJT5Fx9drrREiDqA$
  3. 0OfZwWc8j9QP5uX8xPTxDH
  4. 1uS5vfZPn9R8PlAaVd73on
```

### Detailed Wall Information
```
Found 4 walls:

No.  GlobalId               Name                 Type            Height   Width    Material        Storey    
==============================================================================================================
1    1AQAupaRP1txwK1AGiN61V house - outer wall   house - outer   N/A      200.00   stone_sand-lim  00 ground 
2    3wdauVJT5Fx9drrREiDqA$ house - outer wall   house - outer   N/A      200.00   stone_sand-lim  00 ground 
3    0OfZwWc8j9QP5uX8xPTxDH house - outer wall   house - outer   N/A      200.00   stone_sand-lim  00 ground 
4    1uS5vfZPn9R8PlAaVd73on plumbing wall        plumbing wall   N/A      24.00    gypsum_fiber-b  00 ground 
```

### Statistical Analysis
```
Wall Statistics:
========================================
Total Walls: 4
Named Walls: 4 (100.0%)
With Material: 4 (100.0%)
With Openings: 0 (0.0%)

Material Distribution:
-------------------------
stone_sand-lime     :   3 ( 75.0%)
gypsum_fiber-board_panel:   1 ( 25.0%)

Storey Distribution:
--------------------
00 groundfloor :   4 (100.0%)

Width Statistics (n=4):
  Min: 24.00, Max: 200.00, Avg: 156.00
```

### Building Elements Summary
```
IFC Model Summary:
==================================================
File: Building-Architecture.ifc
Project: ifc silly sample scene - project
IFC Schema: IFC4
File Size: 0.22 MB
Total Entities: 116

Building Elements:
------------------------------
Wall           :      4
Door           :      0
Window         :      0
Slab           :      3
Beam           :      0
Column         :      0
Stair          :      0
Roof           :      1
Space          :      2
```

## Requirements

- Python 3.7+
- ifcopenshell library

## Command Line Options

### Main Tool (`src/main.py`)

**Modes** (mutually exclusive):
- `--detailed`, `-d`: Show detailed wall information
- `--analysis`, `-a`: Show statistical analysis
- `--summary`, `-s`: Show building elements summary  
- `--report`, `-r`: Generate comprehensive report

**Output Formats**:
- `--format {list,table,json,csv}`: Choose output format
- `--export EXPORT`: Export to CSV file
- `--limit LIMIT`: Limit number of results

### Batch Processor (`src/batch_processor.py`)

**Input Options** (mutually exclusive):
- `--directory`, `-d`: Process all IFC files in directory
- `--files`, `-f`: Process specific files

**Processing Options**:
- `--output`, `-o`: Save results as JSON
- `--workers`, `-w`: Number of parallel workers (default: 4)
- `--pattern`: File pattern for directory search (default: *.ifc)

## Architecture

The tool is built with a modular architecture for extensibility and maintainability:

### Core Modules
- **`ifc_extractor.py`**: Main extraction logic and data models
- **`formatters.py`**: Output formatting and export capabilities
- **`batch_processor.py`**: Parallel processing for multiple files
- **`main.py`**: CLI interface and command handling

### Data Models
- **`WallInfo`**: Comprehensive wall data structure
- **`IFCExtractor`**: Main extraction class with caching
- **`OutputFormatter`**: Multiple format support
- **`CSVExporter`**: Export functionality
- **`BatchProcessor`**: Parallel file processing

## Quick Start

1. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

2. **Choose your interface:**
   - **Web Interface:** `python run_web.py` → Open http://localhost:5000
   - **Desktop GUI:** `python run_gui.py`
   - **Command Line:** `python src/main.py your_file.ifc --detailed`

3. **Test with sample files:**
   The repository includes sample IFC files in `Sample-Test-Files/` for testing.

## Project Structure

```
ifc-walls/
├── run_web.py               # Web interface launcher
├── run_gui.py               # Desktop GUI launcher
├── src/
│   ├── __init__.py          # Package initialization
│   ├── main.py              # Command line interface
│   ├── web_app.py           # Flask web application
│   ├── gui_app.py           # Tkinter desktop GUI
│   ├── ifc_extractor.py     # Core extraction logic
│   ├── formatters.py        # Output formatting
│   ├── batch_processor.py   # Parallel batch processing
│   └── templates/           # Web interface templates
│       ├── base.html        # Base template
│       ├── index.html       # Upload page
│       ├── analysis.html    # Results page
│       ├── batch.html       # Batch upload page
│       └── batch_results.html # Batch results
├── Sample-Test-Files/       # Sample IFC files for testing
├── uploads/                 # Web interface file uploads
├── results/                 # Generated export files
├── requirements.txt         # Python dependencies
├── README.md               # This file
└── .gitignore              # Git ignore rules
```

## Interface Comparison

| Feature | Web Interface | Desktop GUI | Command Line |
|---------|---------------|-------------|-------------|
| **Ease of Use** | ⭐⭐⭐⭐⭐ | ⭐⭐⭐⭐ | ⭐⭐⭐ |
| **Visualization** | ⭐⭐⭐⭐⭐ | ⭐⭐ | - |
| **Automation** | ⭐⭐ | ⭐ | ⭐⭐⭐⭐⭐ |
| **Batch Processing** | ⭐⭐⭐⭐⭐ | ⭐⭐⭐⭐ | ⭐⭐⭐⭐⭐ |
| **Export Options** | ⭐⭐⭐⭐⭐ | ⭐⭐⭐⭐ | ⭐⭐⭐⭐ |
| **Remote Access** | ⭐⭐⭐⭐⭐ | - | ⭐⭐⭐⭐⭐ |
| **Installation** | ⭐⭐⭐ | ⭐⭐⭐⭐ | ⭐⭐⭐⭐⭐ |

## Web Interface Features

### 📊 Interactive Dashboard
- **Material Distribution Charts**: Pie charts showing material usage
- **Building Elements Graphs**: Bar charts of all building components
- **Statistics Cards**: Key metrics at a glance
- **Responsive Tables**: Sortable wall details with pagination

### 🚀 Advanced Processing
- **Drag & Drop Upload**: Simple file selection
- **Progress Tracking**: Real-time processing status
- **Error Handling**: Clear error messages and recovery
- **Multi-format Export**: CSV, JSON, and text reports

### 📱 Modern Design
- **Bootstrap 5**: Professional, responsive interface
- **Font Awesome Icons**: Consistent iconography
- **Chart.js Integration**: Interactive charts and graphs
- **Mobile Support**: Works on tablets and phones
