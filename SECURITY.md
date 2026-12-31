# Security policy

CLUTCH-StarAudit is an experimental, read-only local analytics application. It must not be used to manipulate repository engagement or bypass GitHub access controls.

## Reporting vulnerabilities

Use GitHub's private vulnerability reporting if enabled; otherwise contact the repository maintainer privately. Do not include real tokens, private repository data, or personal account information in public reports. Provide a minimal synthetic reproducer, affected revision, expected behavior, and impact.

## Local deployment

Use the default loopback binding. Do not expose the HTTP server through a proxy or port forwarding. Keep the workstation trusted. The session token and origin checks are not a replacement for OS-level access controls. Verify downloaded executable checksums; unsigned development builds are not independently audited.

Use a minimally scoped read-only GitHub token only for repositories you administer or collaborate on. Never share credentials in issue reports or screenshots.

No score constitutes a fraud determination or security certification.
