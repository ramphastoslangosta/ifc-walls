#!/usr/bin/env python3
"""
IFC Desktop GUI Application

A tkinter-based desktop application for analyzing IFC files with a user-friendly interface.
"""

import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext
import threading
import json
from pathlib import Path
from typing import List, Optional
import webbrowser

try:
    from .ifc_extractor import IFCExtractor, WallInfo
    from .formatters import OutputFormatter, CSVExporter, ReportGenerator
    from .batch_processor import BatchProcessor
except ImportError:
    from ifc_extractor import IFCExtractor, WallInfo
    from formatters import OutputFormatter, CSVExporter, ReportGenerator
    from batch_processor import BatchProcessor


class IFCAnalyzerGUI:
    """Main GUI application class."""
    
    def __init__(self, root):
        self.root = root
        self.root.title("IFC Building Elements Extractor")
        self.root.geometry("1000x700")
        self.root.minsize(800, 600)
        
        # Variables
        self.current_file = tk.StringVar()
        self.current_analysis = None
        self.processing = False
        
        # Create the interface
        self.create_widgets()
        self.center_window()
        
    def center_window(self):
        """Center the window on screen."""
        self.root.update_idletasks()
        x = (self.root.winfo_screenwidth() // 2) - (self.root.winfo_width() // 2)
        y = (self.root.winfo_screenheight() // 2) - (self.root.winfo_height() // 2)
        self.root.geometry(f"+{x}+{y}")
    
    def create_widgets(self):
        """Create and layout the GUI widgets."""
        # Create notebook for tabs
        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        # Single file analysis tab
        self.single_frame = ttk.Frame(self.notebook)
        self.notebook.add(self.single_frame, text="Single File Analysis")
        self.create_single_file_tab()
        
        # Batch processing tab
        self.batch_frame = ttk.Frame(self.notebook)
        self.notebook.add(self.batch_frame, text="Batch Processing")
        self.create_batch_tab()
        
        # Results tab
        self.results_frame = ttk.Frame(self.notebook)
        self.notebook.add(self.results_frame, text="Results")
        self.create_results_tab()
        
        # Status bar
        self.status_var = tk.StringVar(value="Ready")
        self.status_bar = ttk.Label(self.root, textvariable=self.status_var, relief=tk.SUNKEN)
        self.status_bar.pack(side=tk.BOTTOM, fill=tk.X)
    
    def create_single_file_tab(self):
        """Create the single file analysis tab."""
        # File selection frame
        file_frame = ttk.LabelFrame(self.single_frame, text="File Selection", padding=10)
        file_frame.pack(fill=tk.X, padx=10, pady=5)
        
        ttk.Label(file_frame, text="IFC File:").grid(row=0, column=0, sticky=tk.W)
        self.file_entry = ttk.Entry(file_frame, textvariable=self.current_file, width=50)
        self.file_entry.grid(row=0, column=1, padx=(10, 5), sticky=tk.W+tk.E)
        
        ttk.Button(file_frame, text="Browse", command=self.browse_file).grid(row=0, column=2, padx=5)
        ttk.Button(file_frame, text="Analyze", command=self.analyze_file).grid(row=0, column=3, padx=5)
        
        file_frame.columnconfigure(1, weight=1)
        
        # Analysis options frame
        options_frame = ttk.LabelFrame(self.single_frame, text="Analysis Options", padding=10)
        options_frame.pack(fill=tk.X, padx=10, pady=5)
        
        self.detailed_var = tk.BooleanVar(value=True)
        self.statistics_var = tk.BooleanVar(value=True)
        self.elements_var = tk.BooleanVar(value=True)
        
        ttk.Checkbutton(options_frame, text="Detailed wall information", 
                       variable=self.detailed_var).grid(row=0, column=0, sticky=tk.W)
        ttk.Checkbutton(options_frame, text="Statistical analysis", 
                       variable=self.statistics_var).grid(row=0, column=1, sticky=tk.W)
        ttk.Checkbutton(options_frame, text="Building elements summary", 
                       variable=self.elements_var).grid(row=0, column=2, sticky=tk.W)
        
        # Progress bar
        self.progress_var = tk.DoubleVar()
        self.progress_bar = ttk.Progressbar(self.single_frame, variable=self.progress_var, 
                                          mode='indeterminate')
        self.progress_bar.pack(fill=tk.X, padx=10, pady=5)
        
        # Quick info frame
        info_frame = ttk.LabelFrame(self.single_frame, text="Quick Info", padding=10)
        info_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)
        
        self.info_text = scrolledtext.ScrolledText(info_frame, height=15, width=80)
        self.info_text.pack(fill=tk.BOTH, expand=True)
        
        # Export buttons frame
        export_frame = ttk.Frame(self.single_frame)
        export_frame.pack(fill=tk.X, padx=10, pady=5)
        
        ttk.Button(export_frame, text="Export CSV", command=self.export_csv).pack(side=tk.LEFT, padx=5)
        ttk.Button(export_frame, text="Export JSON", command=self.export_json).pack(side=tk.LEFT, padx=5)
        ttk.Button(export_frame, text="Export Report", command=self.export_report).pack(side=tk.LEFT, padx=5)
        ttk.Button(export_frame, text="Clear Results", command=self.clear_results).pack(side=tk.RIGHT, padx=5)
    
    def create_batch_tab(self):
        """Create the batch processing tab."""
        # File selection frame
        batch_file_frame = ttk.LabelFrame(self.batch_frame, text="File Selection", padding=10)
        batch_file_frame.pack(fill=tk.X, padx=10, pady=5)
        
        ttk.Button(batch_file_frame, text="Add Files", command=self.add_batch_files).pack(side=tk.LEFT, padx=5)
        ttk.Button(batch_file_frame, text="Add Directory", command=self.add_batch_directory).pack(side=tk.LEFT, padx=5)
        ttk.Button(batch_file_frame, text="Clear List", command=self.clear_batch_files).pack(side=tk.LEFT, padx=5)
        ttk.Button(batch_file_frame, text="Process All", command=self.process_batch).pack(side=tk.RIGHT, padx=5)
        
        # Files list frame
        list_frame = ttk.LabelFrame(self.batch_frame, text="Selected Files", padding=10)
        list_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)
        
        # Create treeview for file list
        columns = ('File', 'Size', 'Status')
        self.batch_tree = ttk.Treeview(list_frame, columns=columns, show='headings', height=10)
        
        self.batch_tree.heading('File', text='File Name')
        self.batch_tree.heading('Size', text='Size (MB)')
        self.batch_tree.heading('Status', text='Status')
        
        self.batch_tree.column('File', width=400)
        self.batch_tree.column('Size', width=100)
        self.batch_tree.column('Status', width=100)
        
        # Scrollbars for treeview
        v_scrollbar = ttk.Scrollbar(list_frame, orient=tk.VERTICAL, command=self.batch_tree.yview)
        h_scrollbar = ttk.Scrollbar(list_frame, orient=tk.HORIZONTAL, command=self.batch_tree.xview)
        self.batch_tree.configure(yscrollcommand=v_scrollbar.set, xscrollcommand=h_scrollbar.set)
        
        self.batch_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        v_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        h_scrollbar.pack(side=tk.BOTTOM, fill=tk.X)
        
        # Batch files storage
        self.batch_files = []
        
        # Batch progress
        self.batch_progress_var = tk.DoubleVar()
        self.batch_progress_bar = ttk.Progressbar(self.batch_frame, variable=self.batch_progress_var)
        self.batch_progress_bar.pack(fill=tk.X, padx=10, pady=5)
    
    def create_results_tab(self):
        """Create the results display tab."""
        # Results text area with tabs
        results_notebook = ttk.Notebook(self.results_frame)
        results_notebook.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)
        
        # Summary tab
        summary_frame = ttk.Frame(results_notebook)
        results_notebook.add(summary_frame, text="Summary")
        self.summary_text = scrolledtext.ScrolledText(summary_frame)
        self.summary_text.pack(fill=tk.BOTH, expand=True)
        
        # Detailed tab
        detailed_frame = ttk.Frame(results_notebook)
        results_notebook.add(detailed_frame, text="Detailed Results")
        self.detailed_text = scrolledtext.ScrolledText(detailed_frame)
        self.detailed_text.pack(fill=tk.BOTH, expand=True)
        
        # Statistics tab
        stats_frame = ttk.Frame(results_notebook)
        results_notebook.add(stats_frame, text="Statistics")
        self.stats_text = scrolledtext.ScrolledText(stats_frame)
        self.stats_text.pack(fill=tk.BOTH, expand=True)
    
    def browse_file(self):
        """Open file dialog to select IFC file."""
        filename = filedialog.askopenfilename(
            title="Select IFC File",
            filetypes=[("IFC files", "*.ifc"), ("All files", "*.*")]
        )
        if filename:
            self.current_file.set(filename)
    
    def analyze_file(self):
        """Analyze the selected IFC file."""
        if not self.current_file.get():
            messagebox.showerror("Error", "Please select an IFC file first.")
            return
        
        file_path = Path(self.current_file.get())
        if not file_path.exists():
            messagebox.showerror("Error", "Selected file does not exist.")
            return
        
        # Start analysis in separate thread
        threading.Thread(target=self._analyze_file_thread, args=(file_path,), daemon=True).start()
    
    def _analyze_file_thread(self, file_path):
        """Analyze file in separate thread."""
        try:
            self.processing = True
            self.status_var.set("Processing...")
            self.progress_bar.start()
            
            # Extract data
            extractor = IFCExtractor(file_path)
            walls = extractor.get_detailed_wall_info()
            summary = extractor.get_building_elements_summary()
            model_info = extractor.get_model_info()
            
            self.current_analysis = {
                'file_path': file_path,
                'extractor': extractor,
                'walls': walls,
                'summary': summary,
                'model_info': model_info
            }
            
            # Update UI in main thread
            self.root.after(0, self._update_analysis_results)
            
        except Exception as e:
            self.root.after(0, lambda: messagebox.showerror("Error", f"Analysis failed: {str(e)}"))
        finally:
            self.processing = False
            self.root.after(0, lambda: self.progress_bar.stop())
            self.root.after(0, lambda: self.status_var.set("Ready"))
    
    def _update_analysis_results(self):
        """Update the analysis results in the UI."""
        if not self.current_analysis:
            return
        
        data = self.current_analysis
        walls = data['walls']
        summary = data['summary']
        model_info = data['model_info']
        
        # Update quick info
        info_text = f"Analysis Results for: {data['file_path'].name}\n"
        info_text += "=" * 50 + "\n\n"
        info_text += f"Project: {model_info.get('project_name', 'N/A')}\n"
        info_text += f"IFC Schema: {model_info.get('ifc_schema', 'N/A')}\n"
        info_text += f"File Size: {model_info.get('file_size_mb', 'N/A')} MB\n"
        info_text += f"Total Entities: {model_info.get('total_entities', 'N/A')}\n\n"
        
        info_text += f"Total Walls Found: {len(walls)}\n"
        if walls:
            walls_with_material = len([w for w in walls if w.material])
            walls_with_openings = len([w for w in walls if w.related_openings])
            info_text += f"Walls with Materials: {walls_with_material}\n"
            info_text += f"Walls with Openings: {walls_with_openings}\n\n"
        
        info_text += "Building Elements:\n"
        for element_type, count in summary.items():
            if count > 0:
                clean_name = element_type.replace('Ifc', '')
                info_text += f"  {clean_name}: {count}\n"
        
        self.info_text.delete(1.0, tk.END)
        self.info_text.insert(tk.END, info_text)
        
        # Update results tabs
        self._update_results_tabs()
        
        # Switch to results tab
        self.notebook.select(2)  # Results tab index
    
    def _update_results_tabs(self):
        """Update the detailed results tabs."""
        if not self.current_analysis:
            return
        
        data = self.current_analysis
        walls = data['walls']
        summary = data['summary']
        model_info = data['model_info']
        
        # Summary tab
        summary_content = OutputFormatter.format_building_summary(summary, model_info)
        self.summary_text.delete(1.0, tk.END)
        self.summary_text.insert(tk.END, summary_content)
        
        # Detailed results tab
        if self.detailed_var.get():
            detailed_content = OutputFormatter.format_detailed_walls_table(walls[:100])  # Limit for GUI
            if len(walls) > 100:
                detailed_content += f"\n... and {len(walls) - 100} more walls.\n"
        else:
            wall_ids = [w.global_id for w in walls]
            detailed_content = OutputFormatter.format_wall_ids(wall_ids)
        
        self.detailed_text.delete(1.0, tk.END)
        self.detailed_text.insert(tk.END, detailed_content)
        
        # Statistics tab
        if self.statistics_var.get():
            stats_content = OutputFormatter.format_wall_statistics(walls)
        else:
            stats_content = "Statistical analysis disabled. Enable it in analysis options."
        
        self.stats_text.delete(1.0, tk.END)
        self.stats_text.insert(tk.END, stats_content)
    
    def add_batch_files(self):
        """Add files to batch processing list."""
        filenames = filedialog.askopenfilenames(
            title="Select IFC Files",
            filetypes=[("IFC files", "*.ifc"), ("All files", "*.*")]
        )
        
        for filename in filenames:
            file_path = Path(filename)
            if file_path not in [f[0] for f in self.batch_files]:
                size_mb = file_path.stat().st_size / (1024 * 1024)
                self.batch_files.append((file_path, size_mb))
                
                self.batch_tree.insert('', tk.END, values=(
                    file_path.name,
                    f"{size_mb:.1f}",
                    "Ready"
                ))
    
    def add_batch_directory(self):
        """Add all IFC files from a directory."""
        directory = filedialog.askdirectory(title="Select Directory with IFC Files")
        if directory:
            dir_path = Path(directory)
            ifc_files = list(dir_path.rglob("*.ifc"))
            
            if not ifc_files:
                messagebox.showinfo("Info", "No IFC files found in selected directory.")
                return
            
            added_count = 0
            for file_path in ifc_files:
                if file_path not in [f[0] for f in self.batch_files]:
                    size_mb = file_path.stat().st_size / (1024 * 1024)
                    self.batch_files.append((file_path, size_mb))
                    
                    self.batch_tree.insert('', tk.END, values=(
                        file_path.name,
                        f"{size_mb:.1f}",
                        "Ready"
                    ))
                    added_count += 1
            
            messagebox.showinfo("Info", f"Added {added_count} IFC files from directory.")
    
    def clear_batch_files(self):
        """Clear the batch files list."""
        self.batch_files.clear()
        for item in self.batch_tree.get_children():
            self.batch_tree.delete(item)
    
    def process_batch(self):
        """Process all files in batch."""
        if not self.batch_files:
            messagebox.showerror("Error", "No files selected for batch processing.")
            return
        
        # Start batch processing in separate thread
        threading.Thread(target=self._process_batch_thread, daemon=True).start()
    
    def _process_batch_thread(self):
        """Process batch files in separate thread."""
        try:
            self.processing = True
            self.root.after(0, lambda: self.status_var.set("Processing batch..."))
            self.root.after(0, lambda: self.batch_progress_bar.start())
            
            # Extract file paths
            file_paths = [f[0] for f in self.batch_files]
            
            # Process files
            processor = BatchProcessor(max_workers=2)  # Reduced for GUI
            results = processor.process_files(file_paths)
            
            # Update tree with results
            for i, result in enumerate(results):
                status = "Success" if result['success'] else "Failed"
                self.root.after(0, lambda idx=i, st=status: self._update_batch_status(idx, st))
            
            # Generate report
            report = processor.generate_summary_report(results)
            
            # Update results tab
            self.root.after(0, lambda: self._update_batch_results(report, results))
            
        except Exception as e:
            self.root.after(0, lambda: messagebox.showerror("Error", f"Batch processing failed: {str(e)}"))
        finally:
            self.processing = False
            self.root.after(0, lambda: self.batch_progress_bar.stop())
            self.root.after(0, lambda: self.status_var.set("Ready"))
    
    def _update_batch_status(self, index, status):
        """Update batch processing status."""
        items = self.batch_tree.get_children()
        if index < len(items):
            item = items[index]
            values = list(self.batch_tree.item(item, 'values'))
            values[2] = status  # Status column
            self.batch_tree.item(item, values=values)
    
    def _update_batch_results(self, report, results):
        """Update batch results in UI."""
        self.summary_text.delete(1.0, tk.END)
        self.summary_text.insert(tk.END, report)
        
        # Switch to results tab
        self.notebook.select(2)
    
    def export_csv(self):
        """Export current analysis to CSV."""
        if not self.current_analysis or not self.current_analysis['walls']:
            messagebox.showerror("Error", "No analysis results to export.")
            return
        
        filename = filedialog.asksaveasfilename(
            title="Save CSV File",
            defaultextension=".csv",
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")]
        )
        
        if filename:
            try:
                CSVExporter.export_walls_csv(self.current_analysis['walls'], Path(filename))
                messagebox.showinfo("Success", f"Data exported to {filename}")
            except Exception as e:
                messagebox.showerror("Error", f"Export failed: {str(e)}")
    
    def export_json(self):
        """Export current analysis to JSON."""
        if not self.current_analysis:
            messagebox.showerror("Error", "No analysis results to export.")
            return
        
        filename = filedialog.asksaveasfilename(
            title="Save JSON File",
            defaultextension=".json",
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")]
        )
        
        if filename:
            try:
                json_content = OutputFormatter.format_detailed_walls_json(self.current_analysis['walls'])
                with open(filename, 'w') as f:
                    f.write(json_content)
                messagebox.showinfo("Success", f"Data exported to {filename}")
            except Exception as e:
                messagebox.showerror("Error", f"Export failed: {str(e)}")
    
    def export_report(self):
        """Export comprehensive report."""
        if not self.current_analysis:
            messagebox.showerror("Error", "No analysis results to export.")
            return
        
        filename = filedialog.asksaveasfilename(
            title="Save Report File",
            defaultextension=".txt",
            filetypes=[("Text files", "*.txt"), ("All files", "*.*")]
        )
        
        if filename:
            try:
                data = self.current_analysis
                report = ReportGenerator.generate_comprehensive_report(
                    data['walls'], data['summary'], data['model_info']
                )
                with open(filename, 'w') as f:
                    f.write(report)
                messagebox.showinfo("Success", f"Report exported to {filename}")
            except Exception as e:
                messagebox.showerror("Error", f"Export failed: {str(e)}")
    
    def clear_results(self):
        """Clear all results."""
        self.info_text.delete(1.0, tk.END)
        self.summary_text.delete(1.0, tk.END)
        self.detailed_text.delete(1.0, tk.END)
        self.stats_text.delete(1.0, tk.END)
        self.current_analysis = None


def main():
    """Main function to run the GUI application."""
    root = tk.Tk()
    app = IFCAnalyzerGUI(root)
    
    # Set application icon (if available)
    try:
        root.iconbitmap('icon.ico')  # Add an icon if you have one
    except:
        pass
    
    root.mainloop()


if __name__ == "__main__":
    main()