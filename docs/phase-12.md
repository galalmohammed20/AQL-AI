# Phase 12 - AI Security & Safety Engineering

## Objective

Strengthen the security architecture of AQL AI across
API requests, local inference, hybrid routing, sensitive
data handling and agent execution.

## Implemented Components

- Security architecture
- STRIDE threat model
- Security policy engine
- Input validation
- Prompt injection indicator screening
- Jailbreak indicator screening
- Sensitive data detection
- Runtime secret management
- Output validation
- Data leakage prevention
- Cloud egress inspection
- Agent security hardening
- Bubblewrap sandbox profile
- Worker resource limits
- Single-use approval controls
- Approval revocation
- API security middleware
- Sliding window rate limiting
- Concurrent request limits
- Request body size limits
- Request body read timeout
- Security audit logging
- Request correlation identifiers
- Buffered secure chat streaming
- Synthetic security baseline evaluation

## Automated Verification

| Metric | Result |
|--------|--------|
| Automated tests | 1001 |
| Failed tests | 0 |
| Test duration | 15.053 seconds |
| Code coverage | 87 percent |
| Security baseline | 16/16 |
| Real agent evaluation | 4/4 |
| Agent security checks | 5/5 |

## Sandbox Verification

Verified using Bubblewrap on the development environment:

- Calculator execution: PASSED
- Network calculation: PASSED
- Synthetic host file isolation: PASSED
- Network namespace separation: PASSED
- External network interface isolation: PASSED
- Read-only runtime filesystem: PASSED

The network tool performs offline network calculations.
It does not scan or connect to external hosts.

## Real Local Inference

Runtime: llama.cpp

Model: Qwen2.5-0.5B-Instruct

Agent isolation: Bubblewrap

Results:

- Calculator required-tool case: PASSED
- Network required-tool case: PASSED
- Memory-assisted inference: PASSED
- RAG-assisted inference: PASSED

## Default API Resource Policies

- Request limit: 120 per 60 seconds
- Maximum concurrent API requests: 8
- Maximum request body: 1 MiB
- Request body read timeout: 10 seconds

Limits are shared within a single application process.

## Security Limitations

- Prompt injection and jailbreak screening is heuristic.
- The evaluation corpus is small and synthetic.
- A benign educational quotation was blocked.
- Autonomous agent tool selection is not fully validated.
- Real adversarial model evaluation remains incomplete.
- Bubblewrap tests cover specific isolation properties,
  not proof of containment against all possible attacks.
- Process isolation remains available as a weaker profile.
- SQLite data is not encrypted at rest.
- Registered secret detection is based on exact matching.
- Full registration and protection of every provider
  credential requires further development.
- Approval management is not yet a complete authenticated
  multi-user approval workflow.
- Audit records are not tamper-proof persistent logs.
- Buffered chat streaming delays the first text chunk
  until full response validation is complete.
- Middleware errors may not be fully represented in OpenAPI.
- Production security certification has not been performed.

## References

- https://genai.owasp.org/
- https://atlas.mitre.org/
- https://www.nist.gov/itl/ai-risk-management-framework
- https://owasp.org/www-project-api-security/
- https://github.com/containers/bubblewrap

## Status

Phase 12 verification completed for the current
development scope.

Remaining security limitations are documented.
