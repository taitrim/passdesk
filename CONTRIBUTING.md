# Contributing to PassDesk

Thank you for your interest in contributing to **PassDesk**! As an open-source project under the **GNU General Public License v3.0 (GPL-3.0)**, we welcome contributions from system administrators, DevOps engineers, security researchers, and developers worldwide.

---

## Code of Conduct

By participating in this project, you agree to abide by our [Code of Conduct](CODE_OF_CONDUCT.md). Please treat all contributors with respect, empathy, and professionalism.

---

## How Can You Contribute?

### 1. Reporting Bugs
- Search existing [Issues](https://github.com/taitrim/passdesk/issues) to ensure the bug hasn't already been reported.
- If it hasn't, open a new issue using our **Bug Report** template.
- Include OS version, Python version, steps to reproduce, and any relevant logs (`desktop_error.log` without sensitive data).

### 2. Suggesting Enhancements
- Feature requests and UI/UX improvements are welcome!
- Use the **Feature Request** template to outline the problem, your proposed solution, and alternative approaches.

### 3. Submitting Pull Requests (PRs)
1. **Fork** the repository and create your feature branch:
   ```bash
   git checkout -b feature/awesome-new-capability
   ```
2. **Set up environment**:
   ```bash
   pip install -r requirements.txt
   ```
3. **Commit your changes**:
   Follow [Conventional Commits](https://www.conventionalcommits.org/):
   - `feat: add automated backup retention policy`
   - `fix: resolve credential mask toggle delay`
   - `docs: update deployment guidelines for SMB shares`
4. **Test your code**:
   Ensure all Python modules load cleanly and that no hardcoded credentials or customer data are included:
   ```powershell
   python -c "import src.app, src.excel_manager; print('OK')"
   ```
5. **Push and submit PR**:
   Push to your fork and submit a Pull Request against the `main` branch.

---

## Coding Standards

- **Python**: Follow PEP 8 style guidelines. Ensure type hints and descriptive docstrings are provided.
- **Frontend**: Keep Alpine.js reactive state clean and modular. Style with Tailwind CSS utility classes and Liquid Glass design tokens in `glass.css`.
- **Security**: Never compromise cryptographic security. Any change touching KDBX operations, AES-GCM envelope, or Argon2id hashing must undergo rigorous review.

Thank you for helping make PassDesk the premier IT infrastructure and password management platform!
