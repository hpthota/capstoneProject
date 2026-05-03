#!/usr/bin/env python3
"""one place to run the agreed regression + readiness checks. Deployment-focused evaluator with structured JSON summary output."""

from __future__ import annotations

import argparse
import json
import os
import shlex
import subprocess
import sys
import time
import urllib.error
import urllib.request
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path


@dataclass
class CheckResult:
    name: str
    passed: bool
    return_code: int
    duration_s: float
    command: str
    cwd: str
    output_tail: list[str]


def _run_shell_check(name: str, command: str, cwd: Path) -> CheckResult:
    started = time.perf_counter()
    proc = subprocess.run(
        command,
        cwd=str(cwd),
        shell=True,
        text=True,
        capture_output=True,
        env={**os.environ},
    )
    elapsed = time.perf_counter() - started
    merged = "\n".join([proc.stdout.strip(), proc.stderr.strip()]).strip()
    tail = merged.splitlines()[-20:] if merged else []
    return CheckResult(
        name=name,
        passed=proc.returncode == 0,
        return_code=proc.returncode,
        duration_s=round(elapsed, 3),
        command=command,
        cwd=str(cwd),
        output_tail=tail,
    )


def _run_endpoint_check(name: str, url: str, timeout_s: float) -> CheckResult:
    started = time.perf_counter()
    output = ""
    code = 0
    passed = False
    try:
        with urllib.request.urlopen(url, timeout=timeout_s) as resp:  # nosec B310
            status = getattr(resp, "status", 200)
            body = resp.read(300).decode("utf-8", errors="replace")
            passed = 200 <= status < 300
            output = f"status={status} body_snippet={body!r}"
            code = 0 if passed else 1
    except urllib.error.HTTPError as exc:
        code = 1
        output = f"http_error status={exc.code} reason={exc.reason}"
    except Exception as exc:  # pylint: disable=broad-except
        code = 1
        output = f"request_error type={type(exc).__name__} detail={exc}"

    elapsed = time.perf_counter() - started
    return CheckResult(
        name=name,
        passed=passed,
        return_code=code,
        duration_s=round(elapsed, 3),
        command=f"GET {url}",
        cwd=str(Path.cwd()),
        output_tail=[output],
    )


def _summary_payload(
    *,
    checks: list[CheckResult],
    report_path: Path,
    full_mode: bool,
    checked_live_endpoints: bool,
) -> dict[str, object]:
    total = len(checks)
    passed = sum(1 for c in checks if c.passed)
    failed = total - passed
    return {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "python": sys.executable,
        "full_mode": full_mode,
        "checked_live_endpoints": checked_live_endpoints,
        "totals": {"total_checks": total, "passed": passed, "failed": failed},
        "checks": [asdict(c) for c in checks],
        "report_path": str(report_path),
    }


def _print_console_summary(payload: dict[str, object]) -> None:
    totals = payload["totals"]  # type: ignore[index]
    assert isinstance(totals, dict)
    print("\n=== Final Deployment Evaluator Summary ===")
    print(
        f"Checks: {totals['passed']} passed / {totals['total_checks']} total / {totals['failed']} failed"
    )
    for check in payload["checks"]:  # type: ignore[index]
        assert isinstance(check, dict)
        mark = "PASS" if check["passed"] else "FAIL"
        print(f"- [{mark}] {check['name']} ({check['duration_s']}s)")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--report",
        default="artifacts/final_deployment_evaluator_summary.json",
        help="Where to write JSON summary report.",
    )
    parser.add_argument(
        "--full",
        action="store_true",
        help="Include full app test discovery and wm_api tests.",
    )
    parser.add_argument(
        "--check-live-endpoints",
        action="store_true",
        help="Check wm_api and Streamlit HTTP endpoints.",
    )
    parser.add_argument(
        "--timeout-seconds",
        type=float,
        default=5.0,
        help="Timeout for live endpoint checks.",
    )
    args = parser.parse_args()

    repo_root = Path(__file__).resolve().parents[2]
    checks: list[CheckResult] = []
    py_exe = shlex.quote(sys.executable)

    if args.full:
        checks.append(
            _run_shell_check(
                "full_app_test_discovery",
                f"PYTHONPATH=src {py_exe} -m unittest discover -s src/tests -p 'test_*.py' -v",
                repo_root,
            )
        )
        checks.append(
            _run_shell_check(
                "wm_api_test_discovery",
                f"PYTHONPATH=. {py_exe} -m unittest discover -s tests -p 'test_*.py' -v",
                repo_root / "wm_api",
            )
        )

    checks.append(
        _run_shell_check(
            "phase3to6_smoke_suite",
            f"PYTHONPATH=src {py_exe} -m unittest src.tests.test_phase3to6_regression_smoke -v",
            repo_root,
        )
    )
    checks.append(
        _run_shell_check(
            "phase8_readiness_suite",
            f"PYTHONPATH=src {py_exe} -m unittest src.tests.test_phase8_deployment_readiness -v",
            repo_root,
        )
    )

    if args.check_live_endpoints:
        checks.append(
            _run_endpoint_check("wm_api_health", "http://127.0.0.1:8000/health", args.timeout_seconds)
        )
        checks.append(
            _run_endpoint_check("streamlit_root", "http://127.0.0.1:8501/", args.timeout_seconds)
        )

    report_path = Path(args.report)
    if not report_path.is_absolute():
        report_path = repo_root / report_path
    report_path.parent.mkdir(parents=True, exist_ok=True)

    payload = _summary_payload(
        checks=checks,
        report_path=report_path,
        full_mode=args.full,
        checked_live_endpoints=args.check_live_endpoints,
    )
    report_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    _print_console_summary(payload)
    print(f"JSON report written to: {report_path}")
    return 0 if payload["totals"]["failed"] == 0 else 1  # type: ignore[index]


if __name__ == "__main__":
    raise SystemExit(main())
