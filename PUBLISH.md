# Publishing `suzhe-ai-pricing` to PyPI

## Prerequisites

1. Create a PyPI account (and optionally a TestPyPI account) and generate a **scoped API token** (`pypi-...`).
2. Store credentials cleanly in `~/.pypirc` or export `TWINE_USERNAME=__token__` and `TWINE_PASSWORD=<token>` (never commit tokens to git).
3. Install build & upload tooling in a clean virtualenv:

```bash
python -m pip install --upgrade build twine
```

## Pre-Release Verification

```bash
# Run offline unit tests
PYTHONPATH=src python -m unittest discover -s tests -v

# Optional: run live smoke tests against suzhe.ai
SUZHE_LIVE_TESTS=1 PYTHONPATH=src python -m unittest discover -s tests -v
```

## One-Line Build & Upload (Production PyPI)

Clean any previous `dist/` artifacts, then run:

```bash
python -m build && twine upload dist/*
```

> **Windows PowerShell 5.1 equivalent:**
> ```powershell
> Remove-Item -Recurse -Force dist -ErrorAction SilentlyContinue
> python -m build; if ($LASTEXITCODE -eq 0) { twine upload dist/* }
> ```

## Optional Dry-Run on TestPyPI

```bash
python -m build && twine check dist/* && twine upload --repository testpypi dist/*
```

Verify installation in an isolated environment:

```bash
pip install --index-url https://test.pypi.org/simple/ suzhe-ai-pricing
suzhe-ai --version
suzhe-ai calc --input-tokens 5000 --output-tokens 2000 --runs 30
```
