# Security policy

## Supported versions

Security fixes go into the latest release. Antecedent is at 0.x, so please upgrade to the newest
version before you report.

## Reporting a vulnerability

**Please do not open a public issue.** Report it privately through GitHub's private vulnerability
reporting:

1. Open the repository's **Security** tab.
2. Choose **Report a vulnerability**.
3. Describe the problem, the version you used and how to reproduce it.

Only the maintainers see the report. We will reply within 7 days and keep you informed until it is
fixed. When we publish the fix and an advisory, we will credit you unless you prefer otherwise.

**Do not include unfiled patent text in a report**, even to show the problem. Reproduce it with a
made-up example instead.

## What counts

These are especially important:

- **Anything that could send application text to an outside service.** The search guard
  (`antecedent search run`) should refuse text copied from an application, and searches should
  wait for the filing. A way around either is a security issue.
- Any path where a workspace, a manifest or a recorded answer makes Antecedent:
  - write outside the workspace's folders;
  - run unexpected commands;
  - load remote resources during XML processing (for example external entities).
- Problems in how `scripts/install-tools.sh` and `scripts/fetch-schemas.sh` check what they
  download.

Bugs in the filing rules, such as a wrong fee or a missed margin, are not security issues.
Please open a normal issue for them.
