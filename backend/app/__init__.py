"""Asthra backend — MVC package.

Layers:
    models/      data access (SQLite) — the Model
    controllers/ FastAPI routers      — the Controller
    views/       serializers          — the View (row/response shaping)
"""
# The only place with the version. CONTRIBUTING.md says how a release is made.
__version__ = "0.2.0"
