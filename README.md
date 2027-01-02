# CLUTCH-StarAudit

A local, read-only analytics dashboard for repository maintainers to examine aggregate GitHub star activity. Star concentration and profile characteristics are signals, not proof of manipulation. The application never generates stars, follows users or creates accounts.

> **Windows dependency audit pending.** The existing v1.1.1 binary is an experimental preview; its dependency review and authenticated acceptance are not complete. A replacement requires an official corrective Pillow version and successful strict audit. For synthetic/demo or public-total testing only, the core may be run from source without installing optional PDF support. See [release history](https://github.com/0xCLUTCH404/CLUTCH-StarAudit/releases) and [dependency advisory](https://github.com/advisories/GHSA-rr9w-vmjp-9cg9).

## Quick start (Windows)

1. Install Python 3.11+ for direct PDF support (Python 3.10 can run the standard-library core without PDF support). Add Python to PATH.
2. Double-click `scripts/Launch-Windows.cmd`. The app opens in your browser on a random loopback port.
3. Click **Demo** for synthetic data, or enter a real GitHub repository URL and click **Run audit**. Public star totals require no token.
4. On Python 3.11+, for direct PDF generation, optionally run `scripts/Install-PDF-Support.cmd` (uses the same Python interpreter). Browser Print → Save as PDF is also available.

## Authorized live analysis

GitHub announced restrictions on stargazer listings for administrators and collaborators in July 2026. A public repository total is fetched without authentication. For dated stars and profile analysis, use only a repository you administer or collaborate on and an authorized fine-grained GitHub token with **Metadata: Read-only**.

1. Click **Create read-only token** in the application (opens GitHub settings).
2. Select your account and the repository you want to analyze. Choose the minimal permissions, Metadata read-only.
3. Paste the token directly into the masked field in StarAudit, then click **Run audit**.

The token travels only over the local loopback connection and to api.github.com over HTTPS. It is not saved by the application, logged, or included in reports. An optional STARAUDIT_GITHUB_TOKEN environment variable is still supported. If details are restricted, the public total is shown separately with unavailable metrics marked as such. A token rejected by GitHub is reported as an error. The application does not follow redirects or try to bypass GitHub access restrictions. Bounded samples of 100, 200 or 500 returned stargazers and 0, 10 or 25 profile reads are supported.

## Features

- UTC daily timeline and concentration of observed stars
- Account age at star time and current public repository count, aggregated only
- Explainable heuristic points and available evidence weight
- JSON aggregate report, CSV timeline, PDF report, print view
- Offline synthetic dataset
- Local HTTP server bound to 127.0.0.1; per-session secret, origin/host checks and CSP

The live data sample is not random or necessarily complete. Never interpret a score as a probability of fraud. See [methodology](docs/METHODOLOGY.md).

## Dependency security

Direct PDF requires the stable Pillow version pinned in `requirements.txt`. Do not bypass installation or vulnerability-audit failures. The old v1.1.1 binary was packaged with Pillow 13.0.0 (GHSA-rr9w-vmjp-9cg9); its historical dependency inventory is retained in `requirements-windows-audit.txt`. New Windows builds audit their actual isolated environment before packaging, and must pass the demo/JSON/CSV/PDF smoke test before publication.

## Development

```sh
python -m unittest discover -s tests -v
python src/app.py --no-browser
```

No service or third-party dependency is needed for the core, demo, JSON or CSV. ReportLab and its pinned Pillow dependency are optional for direct PDF generation; the direct PDF requirements need Python 3.11+. No external UI assets or CDNs are used.
