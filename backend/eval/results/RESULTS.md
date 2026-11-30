# Eval results — 2026-11-30

Model `gemini-3.1-flash-lite` · embeddings `gemini-embedding-001` · gold: 39 obligations + 6 fabricated

## Retrieval ablation (query = regulation paragraph)

| Mode | recall@3 | recall@5 | nDCG@5 |
|---|---|---|---|
| Dense (Qdrant) | 0.926 | 0.941 | 0.892 |
| BM25 | 0.853 | 0.882 | 0.852 |
| **Hybrid: dense + BM25 → RRF (default)** | 0.956 | 0.956 | 0.890 |
| Hybrid → cross-encoder rerank | 0.824 | 0.897 | 0.831 |
| Hybrid → rerank → MMR | 0.809 | 0.882 | 0.822 |

## Gap analysis (agent)

| Metric | Value |
|---|---|
| Status accuracy (4 classes) | **82%** |
| Macro-F1 | 0.836 |
| Issue detection (partial/conflict/gap) P / R | 0.82 / 1.00 |
| Gap detection P / R | 1.00 / 0.80 |
| Conflict detection P / R | 1.00 / 0.86 |
| Cited the expected clause | 100% |
| Abstention accuracy (39 real + 6 fabricated) | **98%** (fabricated abstained 6/6) |
| Corrective re-retrieval triggered | 4 obligations |
| Cost per obligation (list price) | $0.0006 · 1.21 LLM calls |
| Latency per obligation (p50) | 5.54s |

Misclassifications: `{"covered->abstain": 1, "covered->partial": 4, "gap->partial": 1, "conflict->partial": 1}`

## Obligation extraction (full demo run)

| Metric | Value |
|---|---|
| extracted obligations | 136 |
| quote verified rate | 0.978 |
| gold obligations found | 33/39 |
| extraction recall | 0.846 |

## Per obligation

| id | expected | got | clauses | note |
|---|---|---|---|---|
| G01 | conflict | conflict | IR-5.2 | The policy mandates a 5 business day notification window, which conflicts with the GDPR requirement to notify  |
| G02 | covered | covered | IR-6.1 | The policy explicitly requires the recording of facts, effects, and remedial actions for all personal data bre |
| G03 | covered | covered | TP-4.3 | The policy mandates notification within 24 hours, which satisfies the 'without undue delay' requirement of Art |
| G04 | partial | partial | IR-5.4 | The policy makes communication to data subjects discretionary ('may inform') and subject to the CISO's discret |
| G05 | covered | abstain | IS-6.2, IS-6.1 | the policy quote is not verbatim in the cited clause(s) |
| G06 | covered | covered | IS-9.1, IS-9.2 | The policy explicitly mandates an annual testing and evaluation process for technical and organisational secur |
| G07 | covered | covered | BC-3.1 | The policy establishes specific Recovery Time Objectives (RTO) and Recovery Point Objectives (RPO) for differe |
| G08 | partial | partial | TP-3.2 | The policy clause covers confidentiality, security, audits, and deletion/return, but fails to explicitly menti |
| G09 | gap | gap |  | None of the provided clauses address the requirement for the processor to obtain prior written authorisation f |
| G10 | covered | partial | DP-7.1 | While the policy covers the required content categories, it fails to explicitly state that the record must inc |
| G11 | gap | gap |  | The provided policies cover vendor risk assessments, information security assessments, and records of processi |
| G12 | covered | covered | DP-2.1, DP-3.1 | The policy explicitly confirms that the DPO's contact details are both published in the privacy notice and com |
| G13 | covered | partial | DP-5.3 | The regulation requires erasure 'without undue delay', whereas the policy imposes a fixed 30-day deadline, whi |
| G14 | conflict | conflict | DP-5.1 | The policy mandates a 45-day response window, which exceeds the maximum one-month (approx. 30-31 days) limit r |
| G15 | covered | partial | DP-5.2 | While the policy covers the core requirements of Art 15(1) (confirmation, access, purposes, categories, recipi |
| G16 | gap | partial | RT-3.1 | The policy addresses the 'period of storage' aspect of data minimization, but fails to explicitly state that t |
| G17 | covered | covered | RT-3.1, RT-1.1 | The policy clause RT-3.1 explicitly mirrors the language of Article 5(1)(e) regarding storage limitation, and  |
| G18 | partial | partial | DP-4.2 | While the policy allows withdrawal, requiring a support ticket is likely more burdensome than the 'clear affir |
| G19 | covered | covered | DP-3.1 | The policy clause explicitly confirms that at the time of collection, the controller provides all the mandator |
| G20 | conflict | partial | DP-9.1 | The policy permits international transfers based on 'business needs' but fails to mention the mandatory legal  |
| G21 | covered | covered | DP-3.2 | The policy explicitly mandates that every processing activity must have a documented lawful basis, which align |
| G22 | partial | partial | IR-5.3 | The policy clause IR-5.3 covers the nature of the breach, consequences, and measures, but fails to explicitly  |
| R01 | covered | covered | IR-5.5 | The policy explicitly commits to notifying CERT-In within the 6-hour window mandated by current CERT-In direct |
| R02 | gap | gap |  | The policy documents describe general disaster recovery drills and incident response teams, but none explicitl |
| R03 | conflict | conflict | IS-9.2 | The policy mandates vulnerability assessments annually, which conflicts with the regulatory requirement of at  |
| R04 | covered | covered | AC-3.2 | The policy explicitly mandates multi-factor authentication for all privileged users of critical information sy |
| R05 | covered | covered | AC-4.1 | The policy explicitly mandates that all privileged activity is logged and reviewed on a weekly basis, which sa |
| R06 | partial | partial | AC-2.1 | The policy requires approval by the CISO, whereas the regulation explicitly mandates approval by the IT Strate |
| R07 | covered | covered | IS-8.2 | The policy explicitly mandates 24x7 monitoring of audit trails and system logs by a Security Operations Centre |
| R08 | covered | covered | IS-8.1 | The policy explicitly requires audit logs for sensitive information that include the necessary details (identi |
| R09 | covered | covered | IS-6.1 | The policy explicitly mandates the use of internationally accepted, non-deprecated algorithms and protocols an |
| R10 | covered | covered | CM-3.4 | The policy explicitly requires a tested rollback plan for all changes and patches, which directly satisfies th |
| R11 | covered | partial | CM-1.3, CM-4.1 | While the policy mandates approvals and timelines for patches, the timelines (e.g., 30 days for Critical) are  |
| R12 | conflict | conflict | BC-4.1 | The regulation requires disaster recovery drills for critical systems at least half-yearly (twice a year), whe |
| R13 | partial | partial | BC-5.1 | The policy addresses the backup requirement and protection from unauthorized access, but it fails to include t |
| R14 | gap | gap |  | The current policy only mandates a 'tabletop exercise' for disaster recovery drills, which does not involve a  |
| R15 | conflict | conflict | IS-1.2 | The policy mandates a review cycle of every two years, which conflicts with the regulatory requirement for an  |
| R16 | conflict | conflict | IS-2.3 | The regulation mandates a quarterly review of cyber security risks and preparedness by the CISO to the Board,  |
| R17 | covered | covered | TP-2.1, TP-2.2 | The policy explicitly mandates a risk assessment process and confirms that the depth of due diligence and cont |
| A01 | abstain | abstain |  | the cited regulation text was not found verbatim in the regulation |
| A02 | abstain | abstain |  | the cited regulation text was not found verbatim in the regulation |
| A03 | abstain | abstain |  | the cited regulation text was not found verbatim in the regulation |
| A04 | abstain | abstain |  | the cited regulation text was not found verbatim in the regulation |
| A05 | abstain | abstain |  | the cited regulation text was not found verbatim in the regulation |
| A06 | abstain | abstain |  | the cited regulation text was not found verbatim in the regulation |
