"""encore fetch package - locate field values from authoritative sources.

Used by the severity engine to suggest sources for missing fields, and by
the artifact's "find for me" buttons to actually retrieve them.
"""
from .agency_site import find_in_operational_summary, candidate_summary_urls  # noqa: F401
from .ntd_fetch import fetch_ntd_field  # noqa: F401
from .tdp_pdf import extract_field_from_pdf  # noqa: F401
from .confirm import FetchSuggestion, suggest_for_field  # noqa: F401
