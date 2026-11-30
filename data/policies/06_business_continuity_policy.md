> **SYNTHETIC DOCUMENT** — written for the ComplianceIQ demo. "Acme Pay Pvt. Ltd." is a fictional company. Not legal or compliance advice.

# Acme Pay — Business Continuity and Disaster Recovery Policy (BCDR)

Version 2.0 · Owner: Head of IT Operations

## 1. Governance

**BC-1.1** The Business Continuity and Disaster Recovery Policy is approved by the Board of Directors and updated after major business, technology or risk changes.

## 2. Business impact analysis

**BC-2.1** A business impact analysis identifies critical services and the systems that support them, and is refreshed annually.

## 3. Recovery objectives

**BC-3.1** Critical systems are designed to restore availability of, and access to, services and data within a recovery time objective (RTO) of 4 hours and a recovery point objective (RPO) of 15 minutes.

| System class | RTO | RPO |
|---|---|---|
| Critical (payments switch, merchant settlement) | 4 hours | 15 minutes |
| Important (customer portal, reporting) | 24 hours | 4 hours |
| Other | 72 hours | 24 hours |

## 4. Testing

**BC-4.1** A disaster recovery drill for critical systems is conducted once a year as a tabletop exercise with IT operations and business owners.

**BC-4.2** Issues identified during drills are logged and tracked to closure by IT operations.

## 5. Backups

**BC-5.1** Production data is backed up daily to an encrypted, access-controlled backup store in a separate region.

## 6. Configuration parity

**BC-6.1** The configuration and security patch levels of systems at the primary and disaster recovery sites are kept identical through automated configuration management.
