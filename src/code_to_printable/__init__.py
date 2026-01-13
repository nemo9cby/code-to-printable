"""
Code to Printable - Convert GitHub projects to beautifully formatted printable PDF documents.

This tool fetches a GitHub repository and generates a well-formatted PDF document
suitable for printing on A4 or Letter paper, optimized for both color and black-and-white printing.
"""

__version__ = "1.0.0"
__author__ = "Code to Printable"

from .fetcher import GitHubFetcher
from .parser import CodeParser
from .pdf_generator import PDFGenerator

__all__ = ["GitHubFetcher", "CodeParser", "PDFGenerator", "__version__"]
