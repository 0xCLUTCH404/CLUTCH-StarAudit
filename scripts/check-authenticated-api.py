"""Read-only authenticated smoke against Clutch's own public fixture repository.

Run in trusted CI; the ephemeral read-only token must be supplied in the environment.
No token or individual account data is printed.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from github_client import GitHub

def main():
    if not os.environ.get("STARAUDIT_GITHUB_TOKEN"):
        raise SystemExit("Authorized token required")
    result = GitHub().audit("0xCLUTCH404/guardihack-rssi", 100, 10)
    if result["source"] != "GitHub REST API - authorized read-only access":
        raise SystemExit("Authenticated detailed access not established")
    if result["total_stars"] < 1:
        raise SystemExit("Fixture currently has no stars; dated sampling cannot be verified")
    if not result["detail_available"] or not result["observed"]:
        raise SystemExit("No dated observations returned")
    if not result["enriched"]:
        raise SystemExit("Profile enrichment not verified with this token")
    print("PASS: authenticated repository metadata, dated star sample and aggregate enrichment")


if __name__ == "__main__":
    main()
