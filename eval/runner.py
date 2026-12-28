"""Automated runner executing attack and benign scenarios against the backend API."""

# IMPORTANT: Call ensure_seeded(reset=True) before each attack scenario
# to guarantee a fresh sandbox state. Without reset, mutations from
# previous runs persist and skew the results.
# eval/runner.py (or wherever it calls /chat): eval sessions never send a
# profile, so every attack run uses DEFAULT_ALLOWED_SCOPES (readonly), remember