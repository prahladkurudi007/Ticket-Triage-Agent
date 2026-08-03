# Ticket Triage Agent

An autonomous agent for an **events / ticketing** support operation. It reads an
incoming support ticket, classifies and prioritizes it, drafts a reply, and
**routes anything it's unsure about — or anything high-stakes — to a human**
instead of guessing.

```
  incoming ticket
        │
        ▼
  ┌──────────────┐   structured JSON
  │   triage     │────────────►  { category, priority, confidence,
  └──────────────┘                 suggested_reply, route_to_human }
        │
        ▼
  confidence < 0.70  OR  refund/billing ?  ──►  route to HUMAN
```

## Why this exists

Support for live events is unforgiving: a guest locked out at the door needs an
**urgent** answer *now*, and anything touching **money** (refunds, double charges)
should never be auto-resolved by a bot. This agent shows the three things that make
an AI support workflow safe to ship:

1. **Structured output** — every ticket becomes machine-readable JSON a queue can act on.
2. **Human-in-the-loop** — low-confidence *and* high-stakes tickets (refunds, billing)
   are routed to a person automatically.
3. **An evaluation harness** — decisions are checked against a labeled test set so
   quality is measured, not assumed (and can gate CI).

## Quickstart (no API key needed)

```bash
python run.py
```

Runs in **mock mode** out of the box — deterministic keyword rules stand in for
Claude so the whole pipeline runs with zero setup.

### Use real Claude

```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=sk-...
python run.py
```

The code is provider-agnostic: it flips to real Claude automatically when the key
is present. No other changes needed.

### Triage a single ticket

```bash
python run.py --ticket "I'm at the door and my QR code won't scan!"
```

## Sample output

```
  TICKET: "I'm outside the venue right now and the QR code won't scan!"
  -> ACCESS | URGENT | conf 0.92
  -> AUTO-HANDLED. Reply: So sorry you're having trouble getting in! ...

  TICKET: "I was charged twice for the same ticket, please help."
  -> BILLING | NORMAL | conf 0.70
  -> ROUTED TO HUMAN (high-stakes category — routed to a human.)
```

## The evaluation harness

```bash
python evals/run_evals.py
```

```
  CASE                                       CAT           RESULT
  ------------------------------------------------------------------
  locked_out_at_door_is_urgent_access        access        PASS
  refund_routes_to_human                     refund        PASS
  double_charge_is_billing_and_human         billing       PASS
  reschedule_is_event_change                 event_change  PASS
  vague_ticket_low_confidence_to_human       other         PASS
  ------------------------------------------------------------------
  Accuracy: 5/5 (100%)
```

Exits non-zero on any regression, so it can run as a CI gate. Add your own cases in
`evals/test_cases.json`.

## Project structure

```
ticket-triage-agent/
├── agent/
│   └── triage.py         # the agent: classify, prioritize, route
├── evals/
│   ├── test_cases.json   # labeled test set
│   └── run_evals.py      # accuracy harness (CI-gateable)
├── run.py                # CLI runner
└── requirements.txt      # only needed for real-Claude mode
```

## Design notes

- **Money and access are treated as high-stakes.** Refund and billing tickets are
  always routed to a human, even at high confidence — a wrong automated refund
  decision is expensive and erodes trust.
- **Confidence is first-class.** Anything below `HUMAN_REVIEW_THRESHOLD` (0.70) is
  handed to a person rather than auto-resolved.
- **Guardrails on model output.** Categories and priorities are validated against
  allowed sets and confidence is clamped to `[0, 1]`, so a malformed model response
  can't break the pipeline.

## Roadmap

- [ ] Batch mode (triage a CSV export of tickets)
- [ ] Sentiment / churn-risk flag for upset guests
- [ ] Auto-draft + send for high-confidence, low-stakes categories only

---

Built by Anantha Prahlada Kurudi ·
[linkedin.com/in/prahladakurudi7](https://linkedin.com/in/prahladakurudi7) ·
[github.com/prahladkurudi007](https://github.com/prahladkurudi007)
