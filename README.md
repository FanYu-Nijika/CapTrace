# CapTrace — Which month's credit did a partial return restore?

An original, synthetic purchase-credit example under two caps and partial returns, targeting Knolo Open-Source Challenge Lane 3. The four local Knolo policy receipts are separate from the deterministic amount computation. No actual customer or bank records, and no financial advice.

## Reproduce
- `python -m captrace.explain RETURN-1` — a partial return and the actual rule citations.
- `python -m captrace.contrast` — independent arithmetic baseline and three deliberate wrong interpretations.
- `python -m unittest discover -s tests -v` — software tests.
- [Pack reproduction, official receipt verification and citations](captrace_demo/README.md).

## Authors and disclosure
An OpenAI coding agent drafted and locally tested the original prototype, with a separate collaborating AI agent checking synthetic calculations. Human participant @FanYu-Nijika directed the work and authorized this Apache-2.0 release and challenge submission. Source prompts, knowledge cards and events are original and synthetic, not private memory, real consumer records or transcripts. No prize is claimed by this repository.

Licensed under Apache License 2.0; see LICENSE. Dependencies have their own terms.
