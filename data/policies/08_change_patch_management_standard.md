> **SYNTHETIC DOCUMENT** — written for the ComplianceIQ demo. "Acme Pay Pvt. Ltd." is a fictional company. Not legal or compliance advice.

# Acme Pay — Change and Patch Management Standard (CPM)

Version 2.6 · Owner: Head of IT Operations

## 1. Change management

**CM-1.1** All changes to production systems, applications and data follow the documented change management process.

**CM-1.2** Each change request records the business justification, the business impact of making (or not making) the change, a risk rating and test evidence.

**CM-1.3** Changes are approved by the Change Advisory Board (CAB) before implementation; emergency changes are approved by the CISO and the Head of IT Operations and reviewed by the CAB within two business days.

## 2. Segregation

**CM-2.1** Developers do not have write access to production; deployments are performed through the CI/CD pipeline by authorised release engineers.

## 3. Implementation

**CM-3.1** Changes are implemented in approved maintenance windows.

**CM-3.4** Every change includes a tested rollback plan so that systems can be recovered if a change or patch deployment fails or produces unexpected results.

## 4. Patch management

**CM-4.1** Security patches are assessed for business impact, approved by the CAB and applied within the timelines below, after testing in a pre-production environment.

| Severity (CVSS) | Timeline to apply |
|---|---|
| Critical (9.0–10) | 30 days |
| High (7.0–8.9) | 60 days |
| Medium (4.0–6.9) | 90 days |
| Low (< 4.0) | Next scheduled release |

**CM-4.2** Patch compliance is reported monthly to the Information Security Committee.
