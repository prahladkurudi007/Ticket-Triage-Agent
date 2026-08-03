"""
CLI runner for the Ticket Triage Agent.

Usage:
    python run.py                 # runs the built-in sample tickets
    python run.py --ticket "..."  # triage a single ticket

Runs in MOCK mode with no setup. Set ANTHROPIC_API_KEY for real Claude:
    export ANTHROPIC_API_KEY=sk-...
    python run.py
"""

import argparse
import os
from agent.triage import triage, HUMAN_REVIEW_THRESHOLD

SAMPLES = [
    "I'm outside the venue right now and the QR code won't scan, it won't let me in!",
    "Can I get a refund? I can't make it to the event anymore.",
    "I was charged twice for the same ticket, please help.",
    "Has the start time changed? I heard the party got moved to 9pm.",
    "hey",
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ticket")
    args = ap.parse_args()

    mode = "REAL (Claude)" if os.getenv("ANTHROPIC_API_KEY") else "MOCK (no API key)"
    print(f"\n  Ticket Triage Agent | Mode: {mode}")
    print(f"  Human-review threshold: {HUMAN_REVIEW_THRESHOLD}\n")

    tickets = [args.ticket] if args.ticket else SAMPLES
    for t in tickets:
        v = triage(t)
        print("-" * 66)
        print(f'  TICKET: "{t}"')
        print(f"  -> {v.category.upper()} | {v.priority.upper()} | conf {v.confidence}")
        if v.route_to_human:
            print(f"  -> ROUTED TO HUMAN ({v.reason})")
        else:
            print(f"  -> AUTO-HANDLED. Reply: {v.suggested_reply}")
    print("-" * 66 + "\n")


if __name__ == "__main__":
    main()
