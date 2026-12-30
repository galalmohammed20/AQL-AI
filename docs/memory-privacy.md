# AQL AI - Memory Privacy Policy

## Memory Storage

- Local SQLite storage.
- No automatic cloud synchronization.
- No automatic personal memory extraction.
- Explicit confirmation before saving long-term memories.

## User Controls

- Read stored memories.
- Correct stored information.
- Delete individual memories.
- Delete conversations and their associated records.

## Sensitive Information

API keys, passwords, credentials and private keys
must not be intentionally stored in conversational memory.

The current implementation does not provide a
comprehensive automatic secret detection mechanism.

## Current Limitations

- Local single-user development.
- No per-user database authorization yet.
- Database content is not encrypted at rest by this application.
- Confirmation flags are not an authentication mechanism.
- Deletion removes records from active database queries,
  but does not guarantee forensic erasure.
- Backups and previously exported data may retain information.

## Future Improvements

- Multi-user memory isolation.
- Encryption at rest.
- Retention policies.
- Memory export.
- Sensitive data detection.
- Auditable consent management.
