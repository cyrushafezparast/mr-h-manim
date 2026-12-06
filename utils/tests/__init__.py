"""The engine's tests: what can be checked without rendering. Run from the project root:

  .venv\\Scripts\\python.exe -m unittest discover -s utils/tests -t .

They live here, not loose in utils/: utils/timing.py's out-of-date check hashes every .py file
directly in utils/, so a test file there would mark every clip out of date.
"""
