# Security Policy

## Supported Versions

PassDesk receives active security updates and cryptographic audits for the latest release versions.

| Version | Supported          |
| ------- | ------------------ |
| 1.0.x   | :white_check_mark: |
| < 1.0   | :x:                |

---

## Reporting a Vulnerability

The PassDesk team and community take security vulnerabilities very seriously. 
If you discover a potential security vulnerability (especially related to cryptographic operations, KeePass KDBX structure, Argon2id hashing, or key envelope encryption), please follow these steps:

1. **Do not disclose the issue publicly** in a public GitHub issue, forum, or social media.
2. Please report the issue privately through [GitHub Private Vulnerability Reporting](https://github.com/taitrim/passdesk/security/advisories/new) or by reaching out to the maintainer via GitHub profile.
3. Include detailed information to help reproduce the issue:
   - Type of vulnerability (e.g. Memory leak, Cryptographic bypass, Envelope decryption issue)
   - Step-by-step instructions or Proof of Concept (PoC)
   - Affected PassDesk version and Windows OS environment
   - Any suggested mitigations or patches

### Response Timeline
- **Initial Acknowledgment**: Within 48 hours of receipt.
- **Vulnerability Assessment**: Within 5 business days.
- **Fix & Public Advisory**: Once a patch is developed, tested, and released as a hotfix release.

Thank you for helping keep PassDesk and its users safe!
