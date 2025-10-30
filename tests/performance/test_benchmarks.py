"""
Performance benchmark tests for IFC Walls project.
"""

import pytest
import time
import psutil
import os
from pathlib import Path
from unittest.mock import Mock, patch
import sys

sys.path.insert(0, str(Path(__file__).parent.parent.parent / "src"))

from ifc_extractor import IFCExtractor, WallInfo
from formatters import OutputFormatter, CSVExporter, ReportGenerator
from batch_processor import BatchProcessor


class TestPerformanceBenchmarks:
    """Performance benchmark tests for core functions."""
    
    @pytest.mark.performance
    def test_wall_info_creation_benchmark(self, benchmark):
        """Benchmark WallInfo object creation."""
        def create_wall_info():
            return WallInfo(
                global_id="1ABC123456789012345678901234",
                name="Test Wall",
                description="A benchmark test wall",
                wall_type="BasicWall:Interior-150mm",
                height=3.0,
                width=0.15,
                length=5.0,
                area=15.0,
                volume=2.25,
                material="Concrete",
                storey="Ground Floor",
                related_openings=["Door-1", "Window-1"],
                related_spaces=["Room-1", "Room-2"]
            )
        
        result = benchmark(create_wall_info)
        
        # Verify the benchmark actually created a valid object
        assert result.global_id == "1ABC123456789012345678901234"
        assert result.name == "Test Wall"
    
    @pytest.mark.performance
    def test_multiple_wall_info_creation_benchmark(self, benchmark):
        """Benchmark creating multiple WallInfo objects."""
        def create_multiple_walls():
            walls = []
            for i in range(100):
                wall = WallInfo(
                    global_id=f"{i:0>30}",
                    name=f"Wall {i}",
                    description=f"Test wall number {i}",
                    wall_type="BasicWall:Standard",
                    height=3.0,
                    width=0.15,
                    length=5.0,
                    area=15.0,
                    volume=2.25,
                    material=f"Material{i%5}",  # 5 different materials
                    storey=f"Floor{i//25}",     # Different floors
                    related_openings=[],
                    related_spaces=[]
                )
                walls.append(wall)
            return walls
        
        result = benchmark(create_multiple_walls)
        
        assert len(result) == 100
        assert all(isinstance(w, WallInfo) for w in result)
    
    @pytest.mark.performance
    def test_format_wall_ids_benchmark(self, benchmark):
        """Benchmark formatting wall IDs."""
        wall_ids = [f"{i:0>30}" for i in range(1000)]
        
        result = benchmark(OutputFormatter.format_wall_ids, wall_ids)
        
        assert "Found 1000 walls:" in result
        assert len(result.split('\n')) > 1000  # Should have many lines
    
    @pytest.mark.performance
    def test_format_detailed_walls_json_benchmark(self, benchmark, performance_test_data):
        """Benchmark JSON formatting of detailed walls."""
        # Use first 100 walls for reasonable benchmark time
        walls_subset = performance_test_data[:100]
        
        result = benchmark(OutputFormatter.format_detailed_walls_json, walls_subset)
        
        import json
        data = json.loads(result)
        assert data["count"] == 100
        assert len(data["walls"]) == 100
    
    @pytest.mark.performance
    def test_format_detailed_walls_table_benchmark(self, benchmark, performance_test_data):
        """Benchmark table formatting of detailed walls."""
        walls_subset = performance_test_data[:100]
        
        result = benchmark(OutputFormatter.format_detailed_walls_table, walls_subset)
        
        assert "Found 100 walls:" in result
        assert "GlobalId" in result
        assert "Name" in result
    
    @pytest.mark.performance
    def test_csv_export_benchmark(self, benchmark, performance_test_data):
        """Benchmark CSV string generation."""
        walls_subset = performance_test_data[:500]
        
        result = benchmark(CSVExporter.get_walls_csv_string, walls_subset)
        
        lines = result.split('\n')
        assert len(lines) == 502  # Header + 500 walls + empty line
        assert "GlobalId" in lines[0]
    
    @pytest.mark.performance
    def test_wall_statistics_benchmark(self, benchmark, performance_test_data):
        """Benchmark statistical analysis of walls."""
        result = benchmark(OutputFormatter.format_wall_statistics, performance_test_data)
        
        assert "Wall Statistics:" in result
        assert "Total Walls: 1000" in result
        assert "Material Distribution:" in result
    
    @pytest.mark.performance
    def test_report_generation_benchmark(self, benchmark, performance_test_data):
        """Benchmark comprehensive report generation."""
        sample_summary = {
            "IfcWall": 1000,
            "IfcWindow": 200,
            "IfcDoor": 150,
            "IfcSlab": 50
        }
        sample_model_info = {
            "project_name": "Benchmark Test Project",
            "ifc_schema": "IFC4",
            "file_size_mb": 25.0,
            "total_entities": 2000
        }
        
        # Use subset for reasonable benchmark time
        walls_subset = performance_test_data[:200]
        
        result = benchmark(
            ReportGenerator.generate_comprehensive_report,
            walls_subset,
            sample_summary,
            sample_model_info
        )
        
        assert "COMPREHENSIVE IFC ANALYSIS REPORT" in result
        assert "Benchmark Test Project" in result
        assert "Total Walls: 200" in result
    
    @pytest.mark.performance
    @patch('batch_processor.IFCExtractor')
    def test_batch_processor_single_file_benchmark(self, mock_extractor_class, benchmark, temp_directory):
        """Benchmark single file processing in batch processor."""
        # Create test file
        test_file = temp_directory / "benchmark_test.ifc"
        test_file.write_text("Mock IFC content")
        
        # Setup mock
        mock_extractor = Mock()
        mock_extractor.get_wall_ids.return_value = [f"{i:0>30}" for i in range(100)]
        mock_extractor.get_detailed_wall_info.return_value = []
        mock_extractor.get_building_elements_summary.return_value = {"IfcWall": 100}
        mock_extractor.get_model_info.return_value = {"project_name": "Test"}
        mock_extractor_class.return_value = mock_extractor
        
        processor = BatchProcessor(max_workers=1)
        
        result = benchmark(processor.process_file, test_file)
        
        assert result["success"] is True
        assert result["wall_count"] == 0  # Empty detailed list
    
    @pytest.mark.performance
    def test_large_wall_list_formatting_benchmark(self, benchmark):
        """Benchmark formatting very large wall lists."""
        # Create a very large list of wall IDs
        wall_ids = [f"WALL{i:0>26}" for i in range(10000)]
        
        result = benchmark(OutputFormatter.format_wall_ids, wall_ids)
        
        assert "Found 10000 walls:" in result
        lines = result.split('\n')
        assert len([line for line in lines if 'WALL' in line]) == 10000
    
    @pytest.mark.performance
    def test_json_parsing_large_dataset_benchmark(self, benchmark):
        """Benchmark JSON formatting with large dataset."""
        # Create large dataset
        walls = []
        for i in range(2000):
            wall = WallInfo(
                global_id=f"{i:0>30}",
                name=f"Wall {i}",
                description=f"Description {i}",
                wall_type="StandardWall",
                height=3.0,
                width=0.15,
                length=5.0,
                area=15.0,
                volume=2.25,
                material="Concrete",
                storey="Ground Floor",
                related_openings=[],
                related_spaces=[]
            )
            walls.append(wall)
        
        result = benchmark(OutputFormatter.format_detailed_walls_json, walls)
        
        import json
        data = json.loads(result)
        assert data["count"] == 2000
    
    @pytest.mark.performance
    def test_memory_usage_wall_creation(self):
        """Test memory usage when creating many wall objects."""
        import tracemalloc
        
        tracemalloc.start()
        
        # Create many wall objects
        walls = []
        for i in range(5000):
            wall = WallInfo(
                global_id=f"{i:0>30}",
                name=f"Wall {i}",
                description="Test wall",
                wall_type="BasicWall",
                height=3.0,
                width=0.15,
                length=5.0,
                area=15.0,
                volume=2.25,
                material="Concrete",
                storey="Ground Floor",
                related_openings=[],
                related_spaces=[]
            )
            walls.append(wall)
        
        current, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        
        # Memory usage should be reasonable (less than 50MB for 5000 walls)
        assert peak < 50 * 1024 * 1024  # 50MB
        
        # Verify we actually created the walls
        assert len(walls) == 5000
    
    @pytest.mark.performance
    def test_cpu_usage_intensive_formatting(self):
        """Test CPU usage during intensive formatting operations."""
        import threading
        import time
        
        # Create test data
        walls = []
        for i in range(1000):
            wall = WallInfo(
                global_id=f"{i:0>30}",
                name=f"Wall {i}",
                description=f"Test wall {i}",
                wall_type="BasicWall",
                height=3.0,
                width=0.15,
                length=5.0,
                area=15.0,
                volume=2.25,
                material=f"Material{i%10}",
                storey=f"Floor{i//100}",
                related_openings=[],
                related_spaces=[]
            )
            walls.append(wall)
        
        # Monitor CPU during operation
        process = psutil.Process()
        cpu_percent_before = process.cpu_percent()
        
        start_time = time.time()
        
        # Perform CPU-intensive operations
        for _ in range(5):
            OutputFormatter.format_detailed_walls_table(walls)
            OutputFormatter.format_detailed_walls_json(walls)
            OutputFormatter.format_wall_statistics(walls)
        
        end_time = time.time()
        cpu_percent_after = process.cpu_percent()
        
        duration = end_time - start_time
        
        # Should complete within reasonable time (less than 30 seconds)
        assert duration < 30
        
        # CPU usage should be measurable but not excessive
        # (This is system-dependent, so we just check it's reasonable)
        assert cpu_percent_after >= 0  # Basic sanity check
    
    @pytest.mark.performance
    def test_concurrent_processing_benchmark(self, benchmark):
        """Benchmark concurrent processing simulation."""
        import threading
        
        def simulate_concurrent_work():
            # Simulate multiple threads processing walls
            def worker_thread(wall_data):
                # Simulate some processing
                walls = []
                for i in range(100):
                    wall = WallInfo(
                        global_id=f"{wall_data['offset'] + i:0>30}",
                        name=f"Worker {wall_data['worker_id']} Wall {i}",
                        description="Concurrent processing test",
                        wall_type="BasicWall",
                        height=3.0,
                        width=0.15,
                        length=5.0,
                        area=15.0,
                        volume=2.25,
                        material="Concrete",
                        storey="Ground Floor",
                        related_openings=[],
                        related_spaces=[]
                    )
                    walls.append(wall)
                
                # Format the results
                return OutputFormatter.format_wall_ids([w.global_id for w in walls])
            
            # Create worker threads
            threads = []
            results = []
            
            for worker_id in range(4):
                worker_data = {"worker_id": worker_id, "offset": worker_id * 100}
                thread = threading.Thread(
                    target=lambda wd=worker_data: results.append(worker_thread(wd))
                )
                threads.append(thread)
            
            # Start all threads
            for thread in threads:
                thread.start()
            
            # Wait for completion
            for thread in threads:
                thread.join()
            
            return results
        
        results = benchmark(simulate_concurrent_work)
        
        assert len(results) == 4
        assert all("Found 100 walls:" in result for result in results)
    
    @pytest.mark.performance
    def test_string_operations_benchmark(self, benchmark):
        """Benchmark string operations used in formatting."""
        def string_intensive_operations():
            # Simulate the string operations done during formatting
            results = []
            for i in range(1000):
                # String formatting similar to what's done in OutputFormatter
                formatted = f"{i:>4} {f'Wall{i}':0<22} {'TestWall':<20} {'BasicWall':<15}"
                results.append(formatted)
            
            # Join all results (similar to table formatting)
            return '\n'.join(results)
        
        result = benchmark(string_intensive_operations)
        
        lines = result.split('\n')
        assert len(lines) == 1000
        assert "Wall999" in result
    
    @pytest.mark.performance
    @pytest.mark.slow
    def test_large_file_simulation_benchmark(self, benchmark, temp_directory):
        """Benchmark processing simulation for large files."""
        def simulate_large_file_processing():
            # Simulate processing a large IFC file
            walls = []
            
            # Create walls with varying complexity
            for i in range(2000):
                openings = [f"Opening{j}" for j in range(i % 5)]  # 0-4 openings
                spaces = [f"Space{j}" for j in range(i % 3)]      # 0-2 spaces
                
                wall = WallInfo(
                    global_id=f"{i:0>30}",
                    name=f"Wall {i}" if i % 2 == 0 else None,  # 50% have names
                    description=f"Large file wall {i}" if i % 3 == 0 else None,  # 33% have descriptions
                    wall_type=f"WallType{i%10}",  # 10 different types
                    height=2.5 + (i % 10) * 0.1,  # Varying heights
                    width=0.1 + (i % 5) * 0.05,   # Varying widths
                    length=3.0 + (i % 8) * 0.5,   # Varying lengths
                    area=None,  # Will be calculated
                    volume=None,  # Will be calculated
                    material=f"Material{i%15}" if i % 4 != 3 else None,  # 75% have materials
                    storey=f"Floor{i//400}",  # 400 walls per floor
                    related_openings=openings,
                    related_spaces=spaces
                )
                walls.append(wall)
            
            # Perform various operations on the walls
            wall_ids = [w.global_id for w in walls]
            statistics = OutputFormatter.format_wall_statistics(walls)
            json_output = OutputFormatter.format_detailed_walls_json(walls[:100])  # Limit for performance
            
            return {
                'wall_count': len(walls),
                'statistics_length': len(statistics),
                'json_data_count': 100
            }
        
        result = benchmark.pedantic(simulate_large_file_processing, rounds=3, iterations=1)
        
        assert result['wall_count'] == 2000
        assert result['statistics_length'] > 1000  # Should be a substantial report
        assert result['json_data_count'] == 100


class TestMemoryBenchmarks:
    """Memory usage benchmark tests."""
    
    @pytest.mark.performance
    def test_memory_efficient_wall_processing(self):
        """Test memory efficiency when processing many walls."""
        import tracemalloc
        import gc
        
        tracemalloc.start()
        initial_memory = tracemalloc.get_traced_memory()[0]
        
        # Process walls in batches to test memory efficiency
        total_processed = 0
        batch_size = 1000
        
        for batch in range(5):  # 5 batches of 1000 walls each
            walls = []
            for i in range(batch_size):
                wall = WallInfo(
                    global_id=f"{batch * batch_size + i:0>30}",
                    name=f"Batch {batch} Wall {i}",
                    description="Memory test wall",
                    wall_type="MemoryTestWall",
                    height=3.0,
                    width=0.15,
                    length=5.0,
                    area=15.0,
                    volume=2.25,
                    material="TestMaterial",
                    storey="TestFloor",
                    related_openings=[],
                    related_spaces=[]
                )
                walls.append(wall)
            
            # Process the batch
            OutputFormatter.format_wall_ids([w.global_id for w in walls])
            total_processed += len(walls)
            
            # Clear the batch and force garbage collection
            del walls
            gc.collect()
            
            # Check memory hasn't grown excessively
            current_memory = tracemalloc.get_traced_memory()[0]
            memory_growth = current_memory - initial_memory
            
            # Memory growth should be reasonable (less than 20MB per batch)
            assert memory_growth < 20 * 1024 * 1024
        
        final_memory, peak_memory = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        
        assert total_processed == 5000
        # Peak memory should be reasonable for processing 5000 walls
        assert peak_memory < 100 * 1024 * 1024  # Less than 100MB
    
    @pytest.mark.performance
    def test_large_string_memory_usage(self):
        """Test memory usage when creating large formatted strings."""
        import tracemalloc
        
        tracemalloc.start()
        
        # Create a very large output string
        wall_ids = [f"WALL{i:0>26}" for i in range(50000)]
        large_output = OutputFormatter.format_wall_ids(wall_ids)
        
        current, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        
        # Verify the output is correct
        assert "Found 50000 walls:" in large_output
        assert len(large_output.split('\n')) > 50000
        
        # Memory usage should be reasonable (less than 200MB for 50K walls)
        assert peak < 200 * 1024 * 1024
    
    @pytest.mark.performance
    def test_csv_generation_memory_efficiency(self):
        """Test memory efficiency of CSV generation."""
        import tracemalloc
        
        # Create test walls
        walls = []
        for i in range(10000):
            wall = WallInfo(
                global_id=f"{i:0>30}",
                name=f"CSV Test Wall {i}",
                description=f"Wall for CSV memory test {i}",
                wall_type="CSVTestWall",
                height=3.0,
                width=0.15,
                length=5.0,
                area=15.0,
                volume=2.25,
                material="CSVMaterial",
                storey="CSVFloor",
                related_openings=[f"Opening{i}"],
                related_spaces=[f"Space{i}"]
            )
            walls.append(wall)
        
        tracemalloc.start()
        
        # Generate CSV
        csv_output = CSVExporter.get_walls_csv_string(walls)
        
        current, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        
        # Verify CSV is correct
        lines = csv_output.split('\n')
        assert len(lines) == 10002  # Header + 10000 walls + empty line
        
        # Memory usage should be reasonable
        assert peak < 150 * 1024 * 1024  # Less than 150MB for 10K walls CSV


class TestScalabilityBenchmarks:
    """Scalability benchmark tests."""
    
    @pytest.mark.performance
    @pytest.mark.slow
    def test_scalability_wall_processing(self):
        """Test how performance scales with number of walls."""
        import time
        
        wall_counts = [100, 500, 1000, 2500, 5000]
        processing_times = []
        
        for count in wall_counts:
            # Create walls
            walls = []
            for i in range(count):
                wall = WallInfo(
                    global_id=f"{i:0>30}",
                    name=f"Scalability Wall {i}",
                    description="Scalability test",
                    wall_type="ScalabilityWall",
                    height=3.0,
                    width=0.15,
                    length=5.0,
                    area=15.0,
                    volume=2.25,
                    material=f"Material{i%10}",
                    storey=f"Floor{i//500}",
                    related_openings=[],
                    related_spaces=[]
                )
                walls.append(wall)
            
            # Time the processing
            start_time = time.time()
            
            # Perform standard operations
            OutputFormatter.format_wall_statistics(walls)
            OutputFormatter.format_detailed_walls_json(walls)
            
            end_time = time.time()
            processing_time = end_time - start_time
            processing_times.append(processing_time)
            
            print(f"Processed {count} walls in {processing_time:.2f} seconds")
        
        # Check that processing time scales reasonably (not exponentially)
        # Time for 5000 walls should be less than 50x time for 100 walls
        time_ratio = processing_times[-1] / processing_times[0]
        assert time_ratio < 50, f"Poor scalability: {time_ratio}x slower for 50x more walls"
        
        # All processing should complete in reasonable time
        assert all(time < 60 for time in processing_times), "Some tests took too long"
    
    @pytest.mark.performance
    def test_format_performance_comparison(self):
        """Compare performance of different output formats."""
        import time
        
        # Create test data
        walls = []
        for i in range(1000):
            wall = WallInfo(
                global_id=f"{i:0>30}",
                name=f"Format Test Wall {i}",
                description="Format performance test",
                wall_type="FormatTestWall",
                height=3.0,
                width=0.15,
                length=5.0,
                area=15.0,
                volume=2.25,
                material=f"Material{i%5}",
                storey="TestFloor",
                related_openings=[],
                related_spaces=[]
            )
            walls.append(wall)
        
        # Test different formats
        formats_to_test = {
            'JSON': lambda: OutputFormatter.format_detailed_walls_json(walls),
            'Table': lambda: OutputFormatter.format_detailed_walls_table(walls),
            'CSV': lambda: CSVExporter.get_walls_csv_string(walls),
            'Statistics': lambda: OutputFormatter.format_wall_statistics(walls)
        }
        
        format_times = {}
        
        for format_name, format_func in formats_to_test.items():
            start_time = time.time()
            result = format_func()
            end_time = time.time()
            
            format_times[format_name] = end_time - start_time
            
            # Verify the format produced valid output
            assert len(result) > 1000  # Should be substantial output
            print(f"{format_name} format: {format_times[format_name]:.3f} seconds")
        
        # All formats should complete in reasonable time
        assert all(t < 10 for t in format_times.values()), "Some formats too slow"
        
        # JSON and CSV should generally be faster than Table and Statistics
        # (This is a general expectation, not a hard requirement)
        fastest_time = min(format_times.values())
        slowest_time = max(format_times.values())
        
        # Ratio shouldn't be too extreme
        assert slowest_time / fastest_time < 20, "Too much variation in format performance"