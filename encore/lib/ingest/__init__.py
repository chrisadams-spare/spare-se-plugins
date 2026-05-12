"""encore ingest package — vendor profiles, event-pivot, shifts vs requests.

Top-level entry: `ingest.ingest_file(path)` returns an IngestResult that the
severity engine can merge into a profile.
"""
from .router import ingest_file, IngestResult  # noqa: F401
from .vendor_profiles import VENDOR_PROFILES, detect_vendor  # noqa: F401
