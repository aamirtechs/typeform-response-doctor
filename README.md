# typeform-response-doctor

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://github.com/aamirtechs/typeform-response-doctor/blob/main/LICENSE) [![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](https://github.com/aamirtechs/typeform-response-doctor/issues)

A zero-dependency Python CLI that audits a Typeform
responses CSV export offline. Typeform will happily
count the same respondent twice, a response submitted
three seconds after it started, a partial response
with two answers filled in, a test@test.com email, a
hidden utm_medium that went blank halfway through the
campaign, and six bot submissions that landed inside
one minute, and nobody notices until the conversion
rate, the lead list, or the survey results stop adding
up. Typeform's own reports chart the responses as
recorded. This tool audits the export itself for the
contradictions: duplicate Network IDs, emails and
answer sets, speeders and duration outliers, partial
and blank responses, missing answers, invalid,
disposable, role, typo-domain and fake-looking emails,
straight lining, gibberish text, hidden field gaps,
bot bursts, and score columns that cannot be right.

It runs on your own machine, in CI, or inside a cleanup
script, with no account, no API token and no network.
No respondent data leaves the machine, which matters
when the file holds respondent emails.

## Try it in your browser

No install needed:
[aamirtechs.github.io/typeform-response-doctor](https://aamirtechs.github.io/typeform-response-doctor/)
runs the same audit 100% in your browser, with the
bundled sample loaded. Nothing is uploaded.

## Install

Requires Python 3.9 or newer. No dependencies beyond the
standard library.

```bash
pip install typeform-response-doctor
```

Or run it straight from the source checkout:

```bash
python3 typeform_response_doctor.py examples/sample.csv --as-of 2026-12-24
```

## Input

One response per row, as Typeform exports Results,
Responses, Export CSV. Columns are one per question,
multi-select questions split into one column per
choice holding 1 or 0, plus `Start Date (UTC)`,
`Submit Date (UTC)`, `Network ID`, hidden fields such
as `utm_source`, variables and scores, `Response type`
(Completed or Partial) where partials are collected,
`Ending` on newer forms, and a response token column
headed `#` in current exports. Times in the file are
UTC, even though the dashboard shows local time.

Question columns are form specific, so column roles
are inferred. Meta columns match by header aliases.
Hidden fields are recognised by attribution names
(`utm_source`, `utm_medium`, `utm_campaign`,
`utm_term`, `utm_content`, `gclid`, `fbclid`,
`msclkid`, `ref`, `referrer`) and explicit `hidden_`
prefixes. Use `--hidden-field NAME` for each custom
hidden field. Match the header exactly, including
case. Metadata columns keep their usual roles.
A `score` column, or one ending in ` score`,
is read as a score variable. Everything else is an
answer column, and answer columns are read as email
columns by header or by content (at least half the
filled cells holding an @), rating columns by header
words (rate, rating, recommend, satisfaction, scale,
NPS) or by small whole-number values, and multi-select
choice columns by a shared question prefix before
` - ` with mostly 1, 0 or blank cells. A Yes/No column
holding only 0 and 1 is not read as a rating, and a
count column such as "How many people?" is not either.

The only hard requirement is at least one of the Start
Date, Submit Date or Network ID columns; a file with
none of them is rejected with exit 2 and the aliases
tried are listed. One or two of them missing is
reported once for the whole file as a warning, with
the aliases tried, and the checks that need the
missing column switch off instead of flagging every
row. The same goes for optional columns such as
Response type and Ending: absent means their checks
are off.

Header matching is case-insensitive, and underscores,
hyphens, slashes, colons, parentheses and question
marks fold to spaces, so `Start Date (UTC)`,
`start_date_utc` and `START DATE UTC` all match.
Aliases cover re-saved export variants: `Response ID`
or `Response token` for the token, `Started At`,
`Submitted At`, `Submission Date`, `Network`, and
`Ending screen`.

Dates accept ISO 8601 with or without a timezone and
the forms re-saved exports produce, such as
`Dec 24, 2026`, `24 Dec 2026`, and `24/12/2026`. A
naive timestamp is read as UTC, as Typeform writes it.

Future dates are judged as of now by default.
`--as-of YYYY-MM-DD` pins the audit date, which is how
the bundled examples are run below so their numbers
never drift. A response submitted later on the audit
date itself is not from the future; the comparison is
by calendar day.

## Usage

```bash
# Audit a responses export (exit 1 if any error is found)
python3 typeform_response_doctor.py responses-export.csv

# CI gate: fail on warnings too
python3 typeform_response_doctor.py responses.csv --strict

# A longer form: under 30 seconds is a speeder
python3 typeform_response_doctor.py responses.csv --min-seconds 30

# Read an export saved by a spreadsheet in Windows-1252
python3 typeform_response_doctor.py responses.csv --encoding windows-1252

# Mark custom CSV headers as hidden fields for this run
python3 typeform_response_doctor.py responses.csv --hidden-field plan --hidden-field tier

# Machine-readable findings for a cleaning spreadsheet
python3 typeform_response_doctor.py responses.csv --format csv --out findings.csv
python3 typeform_response_doctor.py responses.csv --json

# Read from stdin
cat responses.csv | python3 typeform_response_doctor.py -
```

| Flag | Default | Meaning |
| --- | --- | --- |
| `csv_file` | required | Typeform responses CSV path, or `-` for stdin |
| `--encoding NAME` | UTF-8 with optional BOM for files, stdin's encoding for pipes | Decode the CSV using the specified encoding, such as `latin-1` or `windows-1252` |
| `--hidden-field NAME` | none | Exclude a named hidden field from answer counts and blank rates. Repeat for each field. Unknown names exit with code 2. |
| `--format text\|json\|csv` | `text` | Report format; csv is one finding per row |
| `--json` | off | Shortcut for `--format json` |
| `--check` | off | CI gate: exit 1 when any error is found |
| `--strict` | off | Exit 1 on warnings as well as errors |
| `--fail-on error\|warning\|never` | `error` | Fail level; `--strict` and `--check` override it |
| `--min-seconds SECONDS` | `10` | Submitted in under this many seconds is a speeder; exactly this many is not |
| `--as-of YYYY-MM-DD` | now | Judge future Start and Submit dates as of this date |
| `--verbose` | off | Show every finding, not just examples |
| `--max-examples N` | `5` | Example findings per check code in text mode |
| `--out FILE` | stdout | Write the report to a file |

Exit codes: 0 clean at the fail level, 1 findings at or
above the fail level, 2 file or usage error (missing
file, or no Start Date, Submit Date or Network ID
column, so the file is not a Typeform responses
export).

## Example

Real output from the bundled messy sample
(`examples/sample.csv`, 34 data rows, one of them
malformed, so 33 responses), first 53 lines:

```text
typeform-response-doctor 1.0.0
Responses: 33  Completed: 30  Partial: 3
Audit date: 2026-12-24 00:00  Speeder minimum: 10 seconds
Health score: 51/100
Errors: 10  Warnings: 31
Speeders: 1  Duplicate Network IDs: 1  Duplicate emails: 1
Median completion time: 255 seconds
Answer columns: 11  Email columns: What's your email?  Hidden fields: utm_source, utm_medium  Score columns: score

By response type:
  Completed: 30
  Partial: 3
By ending:
  Thank you: 15
  Book a demo: 14
  (no ending): 4
By utm_source:
  google: 9
  newsletter: 8
  partner: 8
  producthunt: 7
  (no utm_source): 1

Quality by utm_source:
utm_source       responses  partials  speeders  duplicate_emails  invalid_emails
google                   9         1         0                 1               0
newsletter               8         0         0                 0               1
partner                  8         0         1                 0               0
producthunt              7         1         0                 0               0
(no utm_source)          1         1         0                 0               0

Blank answers per question (most blank first):
  Any other feedback?: 4 of 33 blank (12%)
  Rate support (1-5): 3 of 33 blank (9%)
  Rate value (1-5): 3 of 33 blank (9%)
  How likely are you to recommend us? (0-10): 2 of 33 blank (6%)
  Rate quality (1-5): 2 of 33 blank (6%)
  Rate speed (1-5): 2 of 33 blank (6%)
  What's your email?: 2 of 33 blank (6%)
  What's your name?: 2 of 33 blank (6%)
  Which features do you use? - Alerts: 2 of 33 blank (6%)
  Which features do you use? - Exports: 2 of 33 blank (6%)

Per-response health table (riskiest first):
response     email                      status     seconds  answered errors warnings score risk
r014         nina.petrova@yahoo.com     Completed      240     11/11      2        0    20 HIGH
r017         -                          Partial         90      0/11      1        1    13 MEDIUM
r001         lucas.silva@outlook.com    Completed      250     11/11      1        0    10 MEDIUM
r009         not-an-email               Completed      240     11/11      1        0    10 MEDIUM
r013         felix.braun@proton.me      Completed        -     11/11      1        0    10 MEDIUM
r015         david.osei@gmail.com       Completed        -     11/11      1        0    10 MEDIUM
r018         ivy.zhang@gmail.com        Completed        -     11/11      1        0    10 MEDIUM
r024         wendy.ho@yahoo.com         Completed      240     11/11      1        0    10 MEDIUM
```

Every finding then prints grouped by code, with the
response token and what is wrong. The sample exits 1.
Its 10 errors and 31 warnings cover 38 of the 41 check
codes in the tool, everything except the three
missing-column warnings: a duplicate response token, a
malformed row, an invalid date, future start and
submit dates, a completed response with no submit
date, a submit before its start, a blank response, an
invalid email and a negative score, plus warnings for
three partial responses, a mostly blank response, a
speeder, fast and long duration outliers, duplicate
Network ID, email and answer set, disposable, role,
typo-domain and fake emails, straight lining, a test
answer, gibberish all-caps feedback, an invalid
multi-select value, no choice selected, missing
required answer, email, ending, network id, response
id and start date, score over 100, non-numeric and on
a partial response, a hidden field gap, and a bot
burst of six submissions inside a minute.

The other bundled examples:

* `examples/clean.csv`: 10 responses, 0 errors, 0
  warnings, health 100/100, exit 0. Ten completed
  responses with varied ratings, real-looking emails,
  filled hidden fields and normal completion times.
* `examples/warnings-only.csv`: 12 responses, 0 errors,
  15 warnings (a role, disposable, typo-domain and fake
  email, a duplicate email and Network ID, a speeder, a
  long duration outlier, straight lining, all-caps and
  gibberish feedback, a missing required answer, a
  partial response, a hidden field gap, and a score
  over 100), health 75/100, exit 0 by default and 1
  with `--strict`.

## What it checks

Errors:

* `malformed-row`: more or fewer cells than the header,
  the sign of an unquoted comma shifting the columns.
  The row is skipped and reported.
* `duplicate-response-id`: the same response token
  exported twice, the classic merged export
  duplication.
* `invalid-date`, `future-date`: a Start Date or Submit
  Date that does not parse, or one after the audit
  date, judged by calendar day.
* `completed-no-submit`: marked Completed but carrying
  no Submit Date, so completion reports and date
  reports disagree.
* `submit-before-start`: the response finished before
  it began.
* `blank-response`: none of the answer columns filled
  in, so the row only inflates the response count.
* `invalid-email`: an email answer that does not look
  like an email address, with a dot in the domain and
  a real final label, so a@a and double dots fail.
* `score-out-of-range`: a negative score, outside any
  score range.

Warnings:

* `missing-start-column`, `missing-submit-column`,
  `missing-network-column`: the whole export lacks the
  column, reported once with the aliases tried, and
  the checks that need it switch off.
* `missing-response-id`, `missing-network-id`,
  `missing-start-date`: a row with no token, no Network
  ID, or a Submit Date but no Start Date, so it cannot
  be deduplicated or timed.
* `speeder`: submitted in under `--min-seconds`
  (default 10, exactly 10 is not a speeder), faster
  than the questions can be read.
* `fast-duration-outlier`, `long-duration-outlier`:
  completion time under a quarter of the file median,
  or over eight times the median and over an hour, so
  the form was clicked through or left open. Only
  judged when at least five durations exist and the
  median is at least 60 seconds.
* `partial-response`: marked Partial, or started but
  never submitted, so it mixes into completion and
  conversion rates unless partials are filtered out.
* `mostly-blank-response`: at most 30% of the answer
  columns filled in.
* `missing-required-answer`, `missing-email`,
  `missing-ending`: a completed response blank where
  at least 80% of respondents answered, so the
  question was probably required or skipped by a logic
  jump. Partial and mostly blank responses are flagged
  whole instead of column by column.
* `disposable-email`: an address at a throwaway domain
  such as mailinator.com, so it cannot be followed up.
* `role-email`: info@, admin@, support@ and similar
  role addresses, a shared inbox rather than a person.
* `typo-domain-email`: gmial.com, hotmial.com and
  similar slips for a big mailbox provider, named with
  the domain probably meant.
* `fake-email`: test@test.com, a@a.com,
  someone@example.com and similar made-up addresses.
* `straight-lining`: the same value on every rating
  question, or on at least 80% of five or more, the
  pattern of clicking through without reading.
* `test-response`: a bare test word as an answer, the
  form owner checking the form.
* `gibberish-text`: keyboard mashing, one character
  repeated, a long word with no vowels, or the same
  word over and over, in a text answer.
* `all-caps-text`: a text answer written in all caps,
  worth a look before it is quoted or mailed back.
* `invalid-choice-value`: a multi-select choice column
  holding something other than 1 or 0, so choice
  counts will be wrong.
* `no-choice-selected`: none of a multi-select
  question's choices selected, although at least half
  of respondents selected one.
* `score-over-100`, `score-not-numeric`,
  `score-on-partial`: a score over 100 (a points total
  or double-counted logic), a score that is not a
  number, or a score recorded on a partial or blank
  response.
* `duplicate-network-id`: the same Network ID submitted
  more than once. A shared office network can explain
  a pair, so this warns rather than errors. The first
  response is the original; later ones are flagged.
* `duplicate-email`: the same email submitted twice,
  with case and plus tags folded away, so
  sara+survey@gmail.com matches sara@gmail.com.
* `duplicate-answers`: every answer identical to an
  earlier response. Blank and mostly blank rows are
  excluded, because empty rows all match each other.
* `hidden-field-gap`: a hidden field blank on at least
  30% of responses, judged once per column for the
  whole file, so attribution reporting misses that
  slice.
* `bot-burst`: at least five submissions inside 60
  seconds, the clustered pattern of a bot run or a
  form shared to a room at once.

The summary also prints completed and partial counts,
speeder and duplicate counts, median completion time,
the inferred email, hidden field and score columns,
breakdowns by response type, ending and utm_source,
blank answers per question (most blank first), a
per-response health table ranked riskiest first (risk
score 10 per error and 3 per warning; HIGH at 20 or
more, MEDIUM at 6 or more), and findings by code.

When the export includes `utm_source`, the text report
and JSON `summary.by_utm_source_quality` show responses,
partials, speeders, duplicate emails and invalid emails
by source. Blank sources appear under `(no utm_source)`.
A repeat email counts against the source of the later
submission, even if the first came from another campaign.

## Health score

```text
health = max(0, 100 - (100 * errors + 20 * warnings) // responses)
```

One error per response scores 0. A clean file scores
100. The score is a triage number for comparing
exports over time, not a grade.

## Judgment calls

* Column roles are inferred, because question wording
  is form specific. An email column is found by header
  or by content, a rating column by header words or
  small whole-number values, and a multi-select group
  by a shared prefix with mostly 1 and 0 cells. A
  column the tool cannot read is treated as plain text
  answers, never guessed into a stricter role.
* Only attribution names and `hidden_` prefixes count
  as hidden fields by default. An arbitrary hidden
  field name cannot be told apart from a question, so
  it is audited as an answer column instead of being
  invented as attribution. Pass `--hidden-field NAME`
  (repeatable) when an export carries custom hidden
  fields.
* A shared Network ID warns rather than errors, because
  an office or campus network legitimately sends many
  responses. Typeform suggests Network ID for duplicate
  detection; the decision to delete stays human.
* Speeders and duration outliers warn, because a short
  form can honestly finish in seconds. `--min-seconds`
  tunes the speeder floor to the form, and the outlier
  checks compare against the file's own median rather
  than a fixed idea of normal.
* Missing-answer warnings judge completed responses
  only, and only where at least 80% of respondents
  answered. An optional question half the file skipped
  is a design choice, not rot, and a partial response
  is flagged once as partial instead of once per blank
  column.
* A score over 100 warns instead of erroring, because
  it can be an honest points total. A negative score
  errors, because no scoring scheme produces one.
* Thresholds are inclusive where they bite: exactly
  `--min-seconds` is not a speeder, a hidden field
  blank on exactly 30% of rows is a gap, and five
  submissions inside exactly 60 seconds is a burst.
* The audit date defaults to now, and `--as-of` pins
  it, so a scheduled export can be re-audited later
  with the same answer.

## Development

```bash
python3 -m unittest discover -s tests
```

137 tests, zero dependencies. Examples live in
`examples/` and are covered by the test suite, so the
numbers in this README cannot drift silently.

## License

MIT. Copyright (c) 2026 Amir Hussain.
