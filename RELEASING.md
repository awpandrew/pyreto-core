# Releasing Pyreto

## Current PyPI access

The original PyPI API token is lost. There are two recovery paths:

1. **Regain the PyPI account login.** Try signing in at <https://pypi.org/account/login/>. Use the password reset if needed. If two-factor authentication is lost, use a saved recovery code or contact PyPI support. Once signed in, open Account settings, then API tokens, and create a project-scoped token for `pyreto`. Store it in a password manager and use it only locally or as a repository secret.
2. **Use Trusted Publishing.** In the PyPI project settings, add a publisher for GitHub repository `awpandrew/pyreto-core`, workflow `publish.yml`, environment `pypi`. Then publishing a GitHub Release runs `.github/workflows/publish.yml` and uploads with OIDC. No long-lived API token is needed.

If neither the account nor the project can be recovered, PyPI support is the only route to regain control of the project name. Do not publish under a new project name.

## Local token release

```bash
python -m pip install build twine
python -m build
python -m twine upload dist/*
```

Use `__token__` as the username and the new project-scoped token as the password.

## Checklist

- Update `version` in `pyproject.toml` and `pyreto.__version__` together.
- Run `pytest`.
- Build and inspect `dist/`.
- Commit, tag, push, then upload or publish the GitHub Release.
