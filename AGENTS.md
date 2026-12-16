# OLIGOBOT maintenance

Before editing, run `python scripts/backup.py` and verify the new snapshot with
`sha256sum -c SHA256SUMS` from its directory. Keep the private archive outside
Git and Docker. It can include credentials, prompts, case records and images.
Keep a separate Git backup ref for major upgrades. Document changes, test results,
limitations and rollback steps in CHANGELOG.md. Use a feature branch and run
`python -m pytest Tests webapp/tests -q`. Use only train for cell experiments.

Track the agreed 15-stage plan in docs/OLIGOBOT-CHECKLIST.fa.md. Update the
status and remaining acceptance work when a stage changes.
