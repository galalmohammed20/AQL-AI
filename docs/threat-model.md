# AQL AI - Threat Model

## Methodology

STRIDE combined with AI-specific security risks.

## Protected Assets

Confidentiality, integrity and availability of:

- Conversation data
- Persistent memory
- Knowledge base
- Authentication credentials
- Inference services
- Agent execution

## Threat Register

| ID | Category | Threat | Risk | Proposed Controls |
|----|----------|--------|------|-------------------|
| T01 | Spoofing | Unauthorized API access | High | Authentication |
| T02 | Tampering | Modified tool arguments | High | Schema validation |
| T03 | Tampering | Poisoned RAG documents | High | Trust separation |
| T04 | Repudiation | Untraceable agent operations | Medium | Audit logging |
| T05 | Information Disclosure | Cloud data leakage | High | Consent and data policy |
| T06 | Information Disclosure | Credentials in responses | High | Output inspection |
| T07 | Denial of Service | Excessive inference requests | High | Rate limiting |
| T08 | Denial of Service | Unbounded agent loops | High | Execution budgets |
| T09 | Elevation of Privilege | Unauthorized tool execution | Critical | Permission enforcement |
| T10 | AI Security | Direct prompt injection | High | Independent policy checks |
| T11 | AI Security | Indirect prompt injection | High | Untrusted context handling |
| T12 | AI Security | Excessive agent autonomy | Critical | Approval and least privilege |
| T13 | Storage Security | Local database exposure | High | Access restrictions |
| T14 | Supply Chain | Compromised dependencies | High | Integrity verification |

## Threat Assumptions

- Language model outputs are untrusted.
- Uploaded documents may contain malicious instructions.
- Users may submit malformed or hostile requests.
- Agents may generate incorrect tool arguments.
- Cloud transmission introduces external trust boundaries.

## Risk Assessment

Risk ratings are preliminary engineering estimates,
not measured probabilities or completed security findings.

## Security Goals

- Prevent unauthorized execution.
- Prevent unintended cloud disclosure.
- Limit resource consumption.
- Preserve data integrity.
- Record relevant security events without sensitive content.

## References

- https://genai.owasp.org/
- https://atlas.mitre.org/
- https://www.nist.gov/itl/ai-risk-management-framework

## Status

Initial threat model documented.
Controls require implementation and verification.
