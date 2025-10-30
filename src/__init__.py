"""
IFC Building Elements Extractor Package

An advanced toolkit for extracting and analyzing building information from IFC files.
"""

__version__ = "2.0.0"
__author__ = "IFC Tools"

from .ifc_extractor import IFCExtractor, WallInfo
from .formatters import OutputFormatter, CSVExporter, ReportGenerator

__all__ = [
    "IFCExtractor",
    "WallInfo", 
    "OutputFormatter",
    "CSVExporter",
    "ReportGenerator"
]