# Changelog

## 1.0.0 - 2026-12-24

Initial release.

* Offline audit of one Typeform responses CSV export,
  one response per row: one column per question,
  multi-select questions split into one column per
  choice holding 1 or 0, Yes/No as 1 and 0, plus Start
  Date and Submit Date in UTC, Network ID, hidden
  fields such as utm_source, variables and scores,
  Response type where partials are collected, Ending
  on newer forms, and a response token column headed
  # in current exports. At least one of the Start
  Date, Submit Date or Network ID columns is required;
  a file with none is rejected with exit 2 and the
  aliases tried are listed. Header matching is
  case-insensitive and folds underscores, hyphens,
  slashes, colons, parentheses and question marks to
  spaces, so Start Date (UTC) and start_date_utc
  match. One or two meta columns missing is reported
  once for the whole file and their checks switch off.
* Column roles are inferred because question wording
  is form specific: hidden fields by attribution names
  (utm_source, utm_medium, utm_campaign, utm_term,
  utm_content, gclid, fbclid, msclkid, ref, referrer)
  and hidden_ prefixes, score variables by name, email
  columns by header or by content, rating columns by
  header words or small whole-number values (Yes/No
  0 and 1 columns and count columns are not ratings),
  and multi-select choice columns by a shared question
  prefix with mostly 1, 0 or blank cells.
* Errors: malformed rows, duplicate response tokens,
  invalid dates, future Start or Submit dates (judged
  by calendar day against the audit date), completed
  responses with no Submit Date, submit before start,
  blank responses, invalid emails, negative scores.
* Warnings: missing Start Date, Submit Date or Network
  ID columns (once per file, aliases listed), missing
  response id, Network ID or Start Date on a row,
  speeders under `--min-seconds` (default 10, exactly
  10 is not a speeder), fast and long duration
  outliers against the file median, partial responses
  (marked Partial, or started but never submitted),
  mostly blank responses, missing required answers,
  emails and endings where at least 80% of respondents
  answered, disposable, role, typo-domain and
  fake-looking emails, straight lining across rating
  questions, test answers, gibberish and all-caps text,
  invalid multi-select choice values, no choice
  selected, scores over 100, non-numeric or recorded
  on a partial response, duplicate Network IDs,
  duplicate emails (case and plus tags folded),
  identical answer sets, hidden field gaps (blank on
  at least 30% of rows, once per column), and bot
  bursts of at least five submissions inside 60
  seconds. 41 check codes in total.
* Dates accept ISO 8601 with or without a timezone and
  the forms re-saved exports produce, such as
  Dec 24, 2026 and 24/12/2026. A naive timestamp is
  read as UTC, as Typeform writes it.
* Report: responses, completed and partial counts,
  health score (100 minus (100 times errors plus 20
  times warnings) divided by responses, floored at 0),
  audit date and speeder minimum, speeder and duplicate
  counts, median completion time, inferred email,
  hidden field and score columns, breakdowns by
  response type, ending and utm_source, blank answers
  per question, per-response health table ranked
  riskiest first, findings by code, findings grouped
  by code.
* Flags: `--format text|json|csv`, `--json`,
  `--check`, `--strict`, `--fail-on error|warning|never`,
  `--min-seconds`, `--as-of`, `--verbose`,
  `--max-examples`, `--out`. Exit codes 0 clean at the
  fail level, 1 findings at or above it, 2 file or
  usage error.
* Examples: `examples/clean.csv` (10 responses, health
  100, exit 0), `examples/warnings-only.csv` (12
  responses, 0 errors, 15 warnings, health 75, exit 0
  by default and 1 with `--strict`),
  `examples/sample.csv` (34 data rows, one malformed,
  33 responses, 10 errors, 31 warnings, health 51,
  exit 1), all run with `--as-of 2026-12-24`.
* Judgment calls: column roles inferred, never guessed
  into a stricter role than the evidence supports;
  only attribution names count as hidden fields,
  because an arbitrary hidden field cannot be told
  apart from a question; a shared Network ID warns
  rather than errors, because an office network
  legitimately sends many responses; speeders warn
  with a tunable floor, and duration outliers compare
  against the file median; missing-answer warnings
  judge completed responses only and only where at
  least 80% answered, with partials flagged once
  whole; a score over 100 warns because it can be a
  points total, a negative score errors; future dates
  judged by calendar day so a submission later on the
  audit date is not from the future.
* Browser demo at
  https://aamirtechs.github.io/typeform-response-doctor/
  with the sample preloaded, running fully in the browser
  with a report matching the CLI.
* Zero dependencies, Python 3.9 or newer. 131 tests.
