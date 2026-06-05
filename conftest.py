import os
import sys

# Ensure the repo root is importable so tests can `from src import ...` and
# `import cli` regardless of where pytest is invoked from.
sys.path.insert(0, os.path.dirname(__file__))
