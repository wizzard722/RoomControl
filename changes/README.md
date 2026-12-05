# Release note fragments

Every pull request adds **its own file** here instead of editing the
`## Unreleased` section of `RELEASE_NOTES.md`. Pull requests then never touch
the same lines, so they don't conflict with each other.

- Name: `changes/<short-topic>.md`, e.g. `changes/energy-costs-tab.md`
  (lowercase, hyphens). Prefix a number (`10-…`) only to force the order.
- Content: in **English**, the same text as before in the Unreleased section,
  starting with a `### ` heading:

  ```markdown
  ### Energy: Costs tab (the bill is back)

  - New tab **Costs** on the Energy page …
  ```

- A follow-up PR on the same topic edits that topic's fragment.

See the unreleased notes together: `python tools/release_notes.py`.

At a release: `python tools/release_notes.py 4.0.9 "Short name"` turns
`## Unreleased` plus all fragments into `## 4.0.9 – Short name` at the top
of `RELEASE_NOTES.md` and removes the fragments. Commit that together with
the version bump.
