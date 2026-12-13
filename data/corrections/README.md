# Correction Dictionaries

`src/make_corrected.py` applies no dictionary by default. Pass `--dict <name>`
to load `data/corrections/<name>.json`, or `--dict <path>` for any JSON file.
The option can be repeated; later dictionaries override earlier ones.

Each file maps a group name to its terms:

```json
{
  "Lecture or source of these terms": {
    "misheard text": "correct text"
  }
}
```

Group names record where terms came from and are not used for matching.
Dictionary data keeps its original language. Replacement is a single pass with
the longest key first, so one rule's output is never rewritten by another. A
key that starts or ends with a Latin letter or digit needs a word boundary on
that side: `SERT` does not match inside `INSERT`, but `GBT` still matches in
`用GBT写`.

Before adding a key, search the transcripts it will apply to for every
occurrence. Keep dictionaries specific to one course or subject. A common word
that one recording happened to mishear belongs in a longer, context-bearing key.

## gse-course

Terms collected from Generative Software Engineering lecture recordings. It
holds lecture-specific fixes such as `外部` to `外包` and `价格` to `架构`, so it
corrupts ordinary text in any other subject. Use it only for that course.

An earlier `构图` to `goto` rule rewrote `架构图` as `架goto`. That rule was
disabled and `架goto` to `架构图` remains to repair the known damage. Fix `goto`
with a longer key such as `不需要go to`.
