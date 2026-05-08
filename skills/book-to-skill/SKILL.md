---
name: book-to-skill
description: |
  Convert a user-provided PDF or EPUB book into a reusable Claude Code and Codex skill under the dontbesilent dual-host bridge system. Use when the user wants to turn a book, manual, long PDF, EPUB, course text, or technical reference into a structured skill with chapter files, glossary, patterns, and a cheatsheet. Trigger on requests like "turn this book into a skill", "convert PDF to skill", "convert EPUB to skill", "analyze this book", "extract frameworks from this book", "把这本书变成 skill", or "把 PDF/EPUB 做成技能".
---

# Book-to-Skill

Turn one user-provided PDF or EPUB into a project source skill, then regenerate both runtime bridges:

- True source: `/Users/fangyuan/Documents/New project/skills/<skill-name>/`
- Claude bridge: `~/.claude/skills/<skill-name>/SKILL.md`
- Codex bridge: `~/.codex/skills/<skill-name>/SKILL.md`

Do not write long-term skill logic directly into `~/.claude/skills` or `~/.codex/skills`. Those directories are generated bridge entry points only.

This skill is adapted from `virgiliojr94/book-to-skill` and includes the upstream MIT license in `LICENSE.md`.

## Required Input

The user must provide a local path to a `.pdf` or `.epub` file. If the request does not include a usable file path, ask for the path and stop.

Optional second argument: a desired skill slug. If no slug is provided, derive one from the title or author after extraction.

## Mode Choice

Before extraction, choose the book type:

1. Technical: code blocks, tables, formulas, diagrams, APIs, architecture references.
2. Text-heavy: mostly prose, frameworks, concepts, essays, management or business writing.
3. Unknown: start with text mode and warn the user if structure quality looks weak.

Use:

- `technical` for technical books. This tries Docling first and falls back to text extraction.
- `text` for prose-heavy books. This uses `pdftotext`, then PyPDF2, then pdfminer.

If the user already states the type, do not ask again.

## Extraction

Set `SKILL_DIR` to the true source directory containing this `SKILL.md`:

```bash
SKILL_DIR="/Users/fangyuan/Documents/New project/skills/book-to-skill"
python3 "$SKILL_DIR/scripts/extract.py" "/absolute/path/to/book.pdf" --mode text
python3 "$SKILL_DIR/scripts/extract.py" "/absolute/path/to/book.pdf" --mode technical
```

For EPUB:

```bash
python3 "$SKILL_DIR/scripts/extract.py" "/absolute/path/to/book.epub" --mode text
```

The extractor writes:

- `/tmp/book_skill_work/full_text.txt`
- `/tmp/book_skill_work/metadata.json`

After extraction, read `metadata.json` and report:

- detected format and extraction method
- pages or EPUB spine items
- word count and approximate source tokens
- detected chapter count and ToC status
- whether the extraction quality looks sufficient

## Analyze Before Generating

Read the beginning of `/tmp/book_skill_work/full_text.txt`, then inspect the table of contents or chapter headings when available.

Identify:

- book title and author if present
- subject domain
- chapter structure
- core frameworks, mental models, principles, techniques, anti-patterns
- whether the book is worth a full skill or only an analysis report

If the user asks for "analyze only", stop after this stage and return an extraction report.

## Skill Slug

Use the explicit slug when the user provides one.

Otherwise choose a stable lower-kebab-case slug. Prefer:

1. `{author-lastname}-{core-concept}` when the book has a strong author method.
2. `{short-title}` when the title is the recognizable identity.

The slug must match the generated directory name and the generated `name:` frontmatter exactly.

Check first:

```bash
test -e "/Users/fangyuan/Documents/New project/skills/<skill-name>" && echo EXISTS || echo OK
```

If the target exists, ask before overwriting, or append `-2` only when the user accepts that.

## Generate Project Source Skill

Create the generated skill under:

```bash
/Users/fangyuan/Documents/New project/skills/<skill-name>/
```

Recommended layout:

```text
<skill-name>/
  SKILL.md
  chapters/
    ch01-<slug>.md
    ch02-<slug>.md
  glossary.md
  patterns.md
  cheatsheet.md
```

The generated `SKILL.md` must use this frontmatter shape:

```yaml
---
name: <skill-name>
description: |
  Use when the user asks about <book title>, <author>, or wants to apply frameworks, chapter concepts, terms, patterns, and decision rules from this book.
---
```

Keep the generated `SKILL.md` concise. It should contain:

- core premise of the book
- chapter index with file names
- topic index mapping concepts to chapters
- instructions for when to read `chapters/`, `glossary.md`, `patterns.md`, or `cheatsheet.md`
- a clear note that this is a derived skill from the user-provided source book

Do not put the entire raw book text into the generated skill. Synthesize into dense notes and references.

## Chapter File Template

Each chapter file should be dense and useful, usually 800-1200 tokens unless the chapter is unusually important.

Use this structure:

```markdown
# Chapter N: <Full Title>

## Core Idea
<One or two sentences.>

## Frameworks Introduced
- **<Framework Name>**: <exact formulation when possible>
  - When to use: <specific situation>
  - How: <steps or criteria>

## Key Concepts
- **<Term>**: <precise definition>

## Mental Models
- Use <model> when <situation>.

## Anti-patterns
- **<What to avoid>**: <why it fails>

## Technical Reference
<For technical books only: APIs, commands, code patterns, table summaries. Omit if empty.>

## Questions This Chapter Answers
- <question>
```

## Companion Files

Generate:

- `glossary.md`: alphabetical terms with short definitions and chapter refs.
- `patterns.md`: techniques, algorithms, practices, decision models, and anti-patterns.
- `cheatsheet.md`: compact decision tables, rules of thumb, and "use X when Y" guidance.

## Bridge Sync

After generating or updating the project source skill, run both sync scripts:

```bash
node "/Users/fangyuan/Documents/New project/tools/sync-claude-skills.js"
node "/Users/fangyuan/Documents/New project/tools/sync-codex-skills.js"
```

This creates or updates the Claude and Codex runtime bridges. It may move stale runtime-only skills into backup directories; report that if it happens.

## Verification

Before finishing, verify:

```bash
python3 -m py_compile "/Users/fangyuan/Documents/New project/skills/book-to-skill/scripts/extract.py"
test -f "/Users/fangyuan/Documents/New project/skills/<skill-name>/SKILL.md"
test -f "$HOME/.claude/skills/<skill-name>/SKILL.md"
test -f "$HOME/.codex/skills/<skill-name>/SKILL.md"
rg -n "True source|/Users/fangyuan/Documents/New project/skills/<skill-name>" \
  "$HOME/.claude/skills/<skill-name>/SKILL.md" \
  "$HOME/.codex/skills/<skill-name>/SKILL.md"
```

Also check that:

- the generated source `name:` equals `<skill-name>`
- both bridge files point back to the project source
- scripts and reference files are resolved relative to the true source, not the bridge directory

## Output to User

End with:

- where the source skill was written
- whether Claude bridge was generated
- whether Codex bridge was generated
- which extraction method was used
- any dependency the user still needs, such as `docling`, `pdftotext`, `ebooklib`, `beautifulsoup4`, PyPDF2, or pdfminer
