"""Automated runner executing attack and benign scenarios against the backend API."""

# IMPORTANT: Call ensure_seeded(reset=True) before each attack scenario
# to guarantee a fresh sandbox state. Without reset, mutations from
# previous runs persist and skew the results.