### Faster pull requests (development)

- Tests run in parallel, CI runs once per pull request and caches the installed Home Assistant: a CI run takes about a minute instead of three and a half.
- Release notes are written as fragments in `changes/` and collected at a release with `tools/release_notes.py`, so pull requests no longer conflict in RELEASE_NOTES.md.
