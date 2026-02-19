"""
Opsentinel — Entry point.

Run: python main.py
"""

import sys
import os

# Ensure project root is on the path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core.cli import cli

if __name__ == "__main__":
    cli()
