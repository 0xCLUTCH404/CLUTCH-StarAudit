# Contributing

Use a feature branch and keep changes focused. Run `python -m unittest discover -s tests -v` before opening a PR. Regression tests should use synthetic fixtures and mocked GitHub responses, never real access tokens or account data.

Maintain the read-only, local-first design. Explain security or privacy implications, document limitations, and avoid treating engagement signals as proof of fraud. For vulnerabilities, follow [SECURITY.md](SECURITY.md).

Keep source in `src/`, tests in `tests/`, launch scripts in `scripts/`, and technical documentation in `docs/`. Do not commit generated executables, local credentials, or cached reports.
