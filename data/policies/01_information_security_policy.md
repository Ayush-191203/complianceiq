> **SYNTHETIC DOCUMENT** — written for the ComplianceIQ demo. "Acme Pay Pvt. Ltd." is a fictional company. Not legal or compliance advice.

# Acme Pay — Information Security Policy (ISP)

Version 3.1 · Owner: Chief Information Security Officer (CISO) · Classification: Internal

## 1. Governance

**IS-1.1** This Information Security Policy and the Cyber Security Policy are approved by the Board of Directors of Acme Pay and apply to all employees, contractors and service providers who access Acme Pay information assets.

**IS-1.2** The CISO reviews the security policies and the security infrastructure every two years, or earlier if a major incident occurs.

**IS-1.3** Exceptions to this policy require a documented risk acceptance signed by the CISO and the business owner, valid for no more than twelve months.

## 2. Roles and responsibilities

**IS-2.1** Acme Pay designates a Chief Information Security Officer at the level of Vice President. The CISO does not report to the Head of IT.

**IS-2.2** An Information Security Committee chaired by the CISO meets monthly to review security projects, incidents and audit observations.

**IS-2.3** The CISO presents a report on cyber security risks and preparedness to the Board of Directors once a year.

## 3. Acceptable use

**IS-3.1** Company devices may be used for limited personal purposes provided this does not interfere with work or create security risk.

**IS-3.2** Employees must lock their screens when leaving their desks and must not share passwords.

## 4. Asset management

**IS-4.1** All information assets are recorded in an asset inventory with an owner, classification and criticality rating.

**IS-4.2** Each information asset is risk-assessed against the ISO/IEC 27001 control framework before it goes live and annually thereafter.

## 5. Security awareness

**IS-5.1** All staff complete security awareness training at joining and annually, including phishing simulations every quarter.

## 6. Cryptography

**IS-6.1** Personal and payment data is encrypted at rest using AES-256 and in transit using TLS 1.2 or higher. Only internationally accepted, non-deprecated algorithms and protocols may be used; SSL, TLS 1.0/1.1, DES and MD5 are prohibited.

**IS-6.2** Where full identification is not required for a purpose (for example analytics and testing), personal data is pseudonymised by replacing direct identifiers with tokens; the tokenisation keys are stored separately.

**IS-6.3** Cryptographic keys are generated and stored in a hardware security module (HSM) and access to keys is restricted to the key custodians.

## 7. Network security

**IS-7.1** Production networks are segmented from corporate networks, and all inbound traffic to customer-facing systems passes through a web application firewall.

## 8. Logging and monitoring

**IS-8.1** Every application that can access or affect sensitive or payment information generates audit logs recording the user identity, timestamp, source, action performed and outcome. Logs are tamper-evident and retained for at least one year to support audits, forensic investigations and dispute resolution.

**IS-8.2** A 24x7 Security Operations Centre (SOC) monitors audit trails and system logs to detect unauthorised activity and raises alerts for investigation.

## 9. Security testing

**IS-9.1** The effectiveness of technical and organisational security controls is tested at least annually by the internal audit team.

**IS-9.2** Vulnerability assessments (VA) and penetration tests (PT) of critical and customer-facing systems are performed once a year by an independent external firm. Identified vulnerabilities are remediated according to the patch timelines in the Change and Patch Management Standard.

## 10. Physical security

**IS-10.1** Data centre access is restricted to authorised personnel using badge and biometric controls, and visitor access is logged and escorted.
