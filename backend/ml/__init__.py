"""Framework-free ML core for CreditIQ.

Nothing in this package imports Flask. The training script and the web API
both build on the same feature schema, preprocessing and decision policy, so
what is evaluated at training time is exactly what is served at inference.
"""
