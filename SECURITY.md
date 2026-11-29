# Security reporting

Report a suspected vulnerability through [GitHub private vulnerability reporting](https://github.com/jmeinke/mdto-messages/security/advisories/new). Include the affected revision, expected behavior and a minimal synthetic example. Keep private conversations, credentials and recipient details out of reports.

The library converts untrusted Markdown locally. Its [threat model](docs/security/threat-model.md) documents escaping, URL checks, resource limits and the boundary between rendering and sending.
