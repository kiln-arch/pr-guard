# Security Policy

## Reporting a vulnerability

Please report security issues privately via GitHub Security Advisories on this repository (do not open a public issue). Include a minimal reproducer diff. We aim to respond within 72 hours.

## Secrets handling

pr-guard is designed to detect hardcoded credentials in diffs. **Detected credential values are redacted before appearing in reports, PR comments, or JSON output.** Do not intentionally paste live secrets into public fixtures or issues.

## Action permissions

The example workflow uses `pull_request` with `contents: read` and `pull-requests: write`. Do not run pr-guard with `pull_request_target` against untrusted fork code unless the check is isolated in an unprivileged job. Pin `actions/checkout` and `actions/setup-python` to full commit SHAs in production.
