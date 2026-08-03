"""
Evaluation harness for the Ticket Triage Agent.

Runs the agent against a labeled test set and checks category, priority,
and human-routing expectations. This is the reliability layer: before
trusting an agent in production, you measure whether its decisions match
expected outcomes, and track that number as prompts or models change.

Usage:
    python evals/run_evals.py
"""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from agent.triage import triage


def load_cases(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def check(case, v):
    if "expected_category" in case and v.category != case["expected_category"]:
        return False
    if "expected_priority" in case and v.priority != case["expected_priority"]:
        return False
    if "expect_human" in case and v.route_to_human != case["expect_human"]:
        return False
    return True


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    cases = load_cases(os.path.join(here, "test_cases.json"))

    mode = "REAL (Claude)" if os.getenv("ANTHROPIC_API_KEY") else "MOCK (no API key)"
    print(f"\n  Running {len(cases)} eval cases | Mode: {mode}\n")
    print(f"  {'CASE':<42} {'CAT':<13} RESULT")
    print("  " + "-" * 66)

    passed = 0
    for c in cases:
        v = triage(c["ticket"])
        ok = check(c, v)
        passed += ok
        print(f"  {c['name']:<42} {v.category:<13} {'PASS' if ok else 'FAIL'}")

    pct = 100 * passed / len(cases)
    print("  " + "-" * 66)
    print(f"\n  Accuracy: {passed}/{len(cases)} ({pct:.0f}%)\n")
    sys.exit(0 if passed == len(cases) else 1)


if __name__ == "__main__":
    main()
