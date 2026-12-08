"""Vendored subset of Kaggle's learntools checkers.

The full package imports every course at package import time, including heavy
TensorFlow/BigQuery tracks.  The notebook runner imports only the course module
named by the exercise setup code, so this package intentionally keeps the
top-level namespace small.
"""

__version__ = "0.3.5"
