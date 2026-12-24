# Good first issues

Seeded issues for new contributors. File each one on GitHub with
the `good first issue` and `help wanted` labels.

## 1. Read re-saved exports in other encodings

Title: Add an --encoding flag for latin-1 and windows-1252 exports

Description: The export is opened as UTF-8 only, so a
responses file re-saved by a spreadsheet in latin-1 or
windows-1252, which is how accented respondent names
often arrive from a European Excel, fails with a decode
error and cannot be audited at all. Add an
`--encoding NAME` flag that opens the CSV with the
named encoding instead, so those exports audit with
the names intact. UTF-8 with an optional byte order
mark stays the default.

Difficulty: Easy

Acceptance criteria: a latin-1 fixture with an
accented name audits cleanly with
`--encoding latin-1` and the name prints intact; the
same fixture without the flag still exits 2 with the
decode error; an unknown encoding name is a usage
error with exit 2; running without the flag on the
three bundled examples is byte-identical to today;
tests cover the latin-1, default and unknown cases.

## 2. Add a second-file diff mode

Title: Add a diff mode comparing two responses exports

Description: Add a `--diff OLD.csv` flag that compares
two exports by response token and reports responses
added, responses removed, and responses whose email,
response type or score changed since the old export. A
weekly campaign check then answers "which leads are
new, which partials completed, and did the cleanup
actually remove the duplicates" without a spreadsheet
VLOOKUP session. The normal audit of the new file
still runs.

Difficulty: Medium

Acceptance criteria: diffing the sample against the
clean file lists the added and removed response
tokens; an email or response type change on a shared
token is reported with old and new values; JSON gains
a `diff` block; running without `--diff` is
byte-identical to today; tests cover added, removed,
changed and unchanged.

## 3. Recognise arbitrary hidden fields by name list

Title: Let users name their hidden fields with a flag

Description: Hidden fields are recognised only by
attribution names such as utm_source and explicit
hidden_ prefixes, because an arbitrary hidden field
name cannot be told apart from a question. Real forms
carry hidden fields named things like `plan`,
`account_id` or `campaign_ref`, and those columns are
currently audited as answers, so their blanks never
draw a hidden-field-gap warning and they inflate the
answered counts. Add a repeatable `--hidden-field
NAME` flag that treats the named columns as hidden
fields for the run.

Difficulty: Easy

Acceptance criteria: a fixture with a `plan` column
blank on at least 30% of rows draws no gap warning
without the flag and exactly one with
`--hidden-field plan`; the column leaves the answer
counts and blank-rate table when named; an unknown
name is a usage error with exit 2; running without
the flag is byte-identical to today; tests cover the
named, unnamed and unknown cases.

## 4. Report answer quality by utm_source

Title: Break speeder, partial and duplicate counts down by utm_source

Description: The summary counts responses by
utm_source and counts speeders, partials and
duplicates overall, but not where they came from, so
one bad traffic source sending bot or partial
responses hides inside the total. Report per
utm_source: responses, partials, speeders, duplicate
emails and invalid emails, in the text and JSON
reports. That is the table that decides which
campaign to pause or which partner link to fix first.

Difficulty: Easy

Acceptance criteria: a fixture with two utm_source
values reports the exact per-source counts; files
without a utm_source column report exactly as before;
JSON gains a `by_utm_source_quality` block only when
the column exists; tests cover the two-source fixture
and the absent column.
