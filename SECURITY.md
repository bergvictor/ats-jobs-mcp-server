# Security Policy

## Supported Versions

| Version | Supported |
| ------- | --------- |
| 0.1.x   | Yes       |

## Reporting a Vulnerability

This server only performs read-only HTTP GET requests to official public Greenhouse, Lever, Ashby, SmartRecruiters, and Recruitee job-board endpoints and requires no authentication secrets or API keys. Company slugs are strictly validated against an allowlist pattern before constructing request URLs or Recruitee subdomains.

If you discover a security vulnerability, please email victor.berg@vimplement.com with reproduction details instead of opening a public issue. Reports are acknowledged within 48 hours.
