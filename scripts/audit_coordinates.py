#!/usr/bin/env python3
"""
CLI tool for auditing coordinate quality of tracking observations.
Usage:
  python scripts/audit_coordinates.py data/outputs/<job_id>/observations.json
"""
import argparse
import json
import sys
from pathlib import Path

# Add backend to sys.path
backend_path = Path(__file__).resolve().parent.parent / "backend"
if str(backend_path) not in sys.path:
    sys.path.insert(0, str(backend_path))

import cv2
from app.services.coordinate_audit import CoordinateAuditService


def main():
    parser = argparse.ArgumentParser(description="Audit coordinate quality for MatchPulse observations.")
    parser.add_argument("observations_file", type=str, help="Path to observations.json")
    parser.add_argument("--out-diagnostic", type=str, default=None, help="Optional output PNG path for visual diagnostic")
    args = parser.parse_args()

    obs_path = Path(args.observations_file)
    if not obs_path.exists():
        print(f"Error: Observations file not found at {obs_path}", file=sys.stderr)
        sys.exit(1)

    print(f"Loading observations from {obs_path} ...")
    obs = json.loads(obs_path.read_text(encoding="utf-8"))

    auditor = CoordinateAuditService()
    report = auditor.audit(obs)

    print("\n" + "=" * 50)
    print("MATCHPULSE COORDINATE QUALITY AUDIT REPORT")
    print("=" * 50)
    print(f"Total Observations:        {report['total_observations']}")
    print(f"Mapped Observations:       {report['counts']['mapped']}")
    print(f"Out-of-Bounds:             {report['counts']['out_of_bounds']}")
    print(f"Unmapped:                  {report['counts']['unmapped']}")
    print(f"Coverage Ratio:            {report['mapping_coverage_ratio'] * 100:.2f}%")
    print(f"Duplicate Records:         {report['duplicate_observations_count']}")
    print(f"Jumps (>5.0m):             {report['consecutive_jumps_over_5m']}")
    print(f"Implausible Speeds (>12.5m/s): {report['implausible_speeds_count']}")
    print(f"Max Observed Speed:        {report['max_observed_speed_mps']} m/s")
    print(f"Quality Assessment:        {report['quality_status'].upper()}")
    print("=" * 50)

    if args.out_diagnostic:
        diag_img = auditor.render_visual_diagnostic(obs, report)
        cv2.imwrite(args.out_diagnostic, diag_img)
        print(f"Diagnostic canvas saved to {args.out_diagnostic}")


if __name__ == "__main__":
    main()
