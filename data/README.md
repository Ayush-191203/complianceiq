# Demo corpus

## Regulations (public sources, unmodified wording)

| File | Source | Scope |
|---|---|---|
| `regulations/gdpr.md` | Regulation (EU) 2016/679 — [EUR-Lex official text](https://eur-lex.europa.eu/eli/reg/2016/679/oj) (© European Union, reuse authorised) | 16 articles relevant to a payments company: 5, 6, 7, 12, 13, 15, 17, 25, 28, 30, 32, 33, 34, 35, 37, 44 |
| `regulations/rbi_itgov_2023.md` | Reserve Bank of India (IT Governance, Risk, Controls and Assurance Practices) Directions, 2023 — [RBI notification](https://www.rbi.org.in/scripts/NotificationUser.aspx?Id=12562&Mode=0) | Sections 10, 13, 15, 16, 19, 24–29 |

Only formatting was changed (HTML → Markdown, footnote markers removed).

## Policies — SYNTHETIC

Everything in `policies/` is **synthetic**, written for this demo for a fictional payments company,
"Acme Pay Pvt. Ltd.". Each file starts with a SYNTHETIC banner. No real company, internal document or
proprietary data was used. The policies deliberately contain realistic gaps, partial coverage and
conflicts so that the analysis has something to find.

## Gold set — `gold.json`

- **39 obligation → clause mappings** (21 covered, 6 partial, 5 gap, 7 conflict). Each records the
  regulation reference, a verbatim regulation quote, the expected policy clause(s), the expected status
  and a one-line rationale.
- **6 fabricated obligations** ("abstain" set): plausible-sounding requirements that do *not* exist in
  the regulation text (e.g. "notify within 24 hours" for GDPR). The system must abstain on these
  because the cited regulation text cannot be verified.

`scripts/validate_gold.py` checks that every regulation quote appears verbatim in the source, every
expected clause exists, and no fabricated quote exists.

**Caveat:** the policies and the labels were written by the same author, so labels reflect the planted
intent. Treat the eval as a regression benchmark for the pipeline, not as a measure of legal accuracy.
