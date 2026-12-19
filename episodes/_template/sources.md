# Sources

Every factual claim in script.md is marked with a footnote, and each marker needs
an entry here with a URL a reader can open. scripts/check_sources.py fails the
render and the upload when one is missing, so an unsourced claim cannot ship.

The shape of an entry:

```
### name-of-the-claim

Claim: one sentence saying what the script asserts.

Source: who says it, for example the author and title of the page or paper.

URL: https://example.com/the-page-that-proves-it
```

The name has to match the marker in script.md exactly: `[^name-of-the-claim]`
here is `### name-of-the-claim`.

Prefer the primary record: the observatory's own page, the paper, the dataset,
the filing. A news article that repeats a primary source is a weaker citation
than the source itself. Say what the source does not support, too, when the
script leans on a paper's caveats.

---

Nothing yet. Claims go below this line, one entry each.
