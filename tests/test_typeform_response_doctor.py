"""Tests for typeform_response_doctor."""

import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import typeform_response_doctor as doctor

AS_OF = datetime(2026, 12, 24, tzinfo=timezone.utc)
EXAMPLES = os.path.join(os.path.dirname(__file__), "..", "examples")

HEADER = ["#", "Start Date (UTC)", "Submit Date (UTC)",
          "Network ID", "Response Type", "What's your name?",
          "What's your email?",
          "How likely are you to recommend us? (0-10)",
          "Rate speed (1-5)", "Rate quality (1-5)",
          "Rate support (1-5)", "Rate value (1-5)",
          "Which features do you use? - Reports",
          "Which features do you use? - Alerts",
          "Which features do you use? - Exports",
          "Any other feedback?", "score", "utm_source",
          "utm_medium", "Ending"]
HEADER_LINE = ",".join(
    '"%s"' % name if "," in name else name for name in HEADER)
KEYS = ["token", "start", "submit", "network", "type", "name",
        "email", "recommend", "speed", "quality", "support",
        "value", "reports", "alerts", "exports", "feedback",
        "score", "utm_source", "utm_medium", "ending"]
NAMES = ["Sara Kim", "Ana Ruiz", "Tom Reed", "Maya Chen",
         "Jonas Weber", "Priya Nair", "Lucas Silva",
         "Emma Wilson", "Noah Brown", "Lena Fischer",
         "Omar Haddad", "Grace Lee"]


def csv_line(cells):
    out = []
    for value in cells:
        value = str(value)
        if "," in value or '"' in value:
            value = '"%s"' % value.replace('"', '""')
        out.append(value)
    return ",".join(out)


def base_row(i=0):
    start = datetime(2026, 12, 1) + timedelta(days=i % 20,
                                              hours=i % 12)
    submit = start + timedelta(seconds=240)
    return {
        "token": "t%03d" % (i + 1),
        "start": start.strftime("%Y-%m-%d %H:%M:%S"),
        "submit": submit.strftime("%Y-%m-%d %H:%M:%S"),
        "network": "net-%d" % (100 + i),
        "type": "Completed",
        "name": NAMES[i % len(NAMES)],
        "email": "person%d@gmail.com" % i,
        "recommend": [9, 8, 10, 7, 6][i % 5],
        "speed": [5, 4, 3, 4, 5][i % 5],
        "quality": [4, 5, 4, 3, 4][i % 5],
        "support": [5, 4, 5, 4, 3][i % 5],
        "value": [4, 3, 5, 4, 4][i % 5],
        "reports": [1, 1, 0, 1, 0][i % 5],
        "alerts": [0, 1, 1, 0, 1][i % 5],
        "exports": [1, 0, 1, 0, 0][i % 5],
        "feedback": "Feedback %d about the product and "
                    "the support team." % i,
        "score": 50 + i,
        "utm_source": "newsletter",
        "utm_medium": "email",
        "ending": "Thank you",
    }


def make_row(i=0, **overrides):
    row = base_row(i)
    row.update(overrides)
    return csv_line([row[key] for key in KEYS])


def make_rows(count, mods=None):
    mods = mods or {}
    return [make_row(i, **mods.get(i, {}))
            for i in range(count)]


def audit_text(text, **opt_overrides):
    opts = doctor.default_opts()
    opts.update(opt_overrides)
    responses, findings = doctor.parse_csv_text(text, AS_OF)
    findings.extend(doctor.audit(responses, AS_OF, opts))
    return responses, findings


def audit_rows(rows, **opt_overrides):
    return audit_text(HEADER_LINE + "\n" + "\n".join(rows) + "\n",
                      **opt_overrides)


def codes(findings):
    return [item.code for item in findings]


class TestParsingHelpers(unittest.TestCase):
    def test_parse_timestamp_iso_z(self):
        parsed = doctor.parse_timestamp("2026-12-12T09:30:00Z")
        self.assertEqual(parsed.hour, 9)
        self.assertEqual(parsed.tzinfo, timezone.utc)

    def test_parse_timestamp_iso_offset(self):
        parsed = doctor.parse_timestamp(
            "2026-12-12T09:30:00+02:00")
        self.assertEqual(parsed.utcoffset().total_seconds(),
                         7200)

    def test_parse_timestamp_space_form(self):
        parsed = doctor.parse_timestamp("2026-12-12 09:30:15")
        self.assertEqual((parsed.day, parsed.second), (12, 15))

    def test_parse_timestamp_date_only(self):
        parsed = doctor.parse_timestamp("2026-12-12")
        self.assertEqual(parsed.hour, 0)

    def test_parse_timestamp_us_long_form(self):
        parsed = doctor.parse_timestamp("Dec 24, 2026")
        self.assertEqual((parsed.month, parsed.day), (12, 24))

    def test_parse_timestamp_slash_day_first(self):
        parsed = doctor.parse_timestamp("24/12/2026")
        self.assertEqual((parsed.month, parsed.day), (12, 24))

    def test_parse_timestamp_invalid(self):
        self.assertIsNone(doctor.parse_timestamp("not-a-date"))
        self.assertIsNone(doctor.parse_timestamp(""))
        self.assertIsNone(doctor.parse_timestamp(None))

    def test_normalize_header(self):
        self.assertEqual(
            doctor.normalize_header("Start Date (UTC)"),
            "start date utc")
        self.assertEqual(
            doctor.normalize_header("submit_date_utc"),
            "submit date utc")
        self.assertEqual(doctor.normalize_header("#"), "#")
        self.assertEqual(
            doctor.normalize_header("What's your email?"),
            "what's your email")

    def test_email_is_valid(self):
        self.assertTrue(
            doctor.email_is_valid("sara.kim@gmail.com"))
        self.assertTrue(
            doctor.email_is_valid("sara+survey@acme.co.uk"))

    def test_email_is_valid_rejects_no_dot_domain(self):
        self.assertFalse(doctor.email_is_valid("a@a"))
        self.assertFalse(doctor.email_is_valid("not-an-email"))

    def test_email_is_valid_rejects_double_dot(self):
        self.assertFalse(
            doctor.email_is_valid("sara..kim@gmail.com"))

    def test_email_is_valid_rejects_leading_dot(self):
        self.assertFalse(
            doctor.email_is_valid(".sara@gmail.com"))

    def test_email_is_valid_rejects_short_tld(self):
        self.assertFalse(doctor.email_is_valid("sara@gmail.c"))

    def test_email_is_valid_rejects_empty(self):
        self.assertFalse(doctor.email_is_valid(""))
        self.assertFalse(doctor.email_is_valid(None))

    def test_normalize_email_plus_tag_and_case(self):
        self.assertEqual(
            doctor.normalize_email("Sara+Survey@Gmail.com"),
            "sara@gmail.com")

    def test_normalize_email_no_at(self):
        self.assertEqual(doctor.normalize_email("Sara"),
                         "sara")
        self.assertEqual(doctor.normalize_email(None), "")

    def test_classify_email_clean(self):
        self.assertEqual(
            doctor.classify_email("sara.kim@gmail.com"), [])

    def test_classify_email_disposable(self):
        found = doctor.classify_email("lena@mailinator.com")
        self.assertEqual([code for code, _ in found],
                         ["disposable-email"])

    def test_classify_email_role(self):
        found = doctor.classify_email("info@acmecorp.com")
        self.assertEqual([code for code, _ in found],
                         ["role-email"])

    def test_classify_email_typo_domain(self):
        found = doctor.classify_email("omar@gmial.com")
        self.assertEqual([code for code, _ in found],
                         ["typo-domain-email"])
        self.assertIn("gmail.com", found[0][1])

    def test_classify_email_fake(self):
        for value in ("test@test.com", "a@a.com",
                      "someone@example.com", "asdf@acme.com"):
            found = doctor.classify_email(value)
            self.assertIn("fake-email",
                          [code for code, _ in found], value)

    def test_classify_email_role_and_disposable(self):
        found = doctor.classify_email("info@mailinator.com")
        self.assertEqual(
            sorted(code for code, _ in found),
            ["disposable-email", "role-email"])

    def test_classify_email_invalid_is_empty(self):
        self.assertEqual(doctor.classify_email("nope"), [])

    def test_is_hidden_field(self):
        self.assertTrue(doctor.is_hidden_field("utm_source"))
        self.assertTrue(doctor.is_hidden_field("gclid"))
        self.assertTrue(doctor.is_hidden_field("hidden_ref"))
        self.assertFalse(
            doctor.is_hidden_field("What's your name?"))

    def test_is_score_column(self):
        self.assertTrue(doctor.is_score_column("score"))
        self.assertTrue(doctor.is_score_column("Total score"))
        self.assertFalse(doctor.is_score_column("Scorer name"))

    def test_parse_score(self):
        self.assertEqual(doctor.parse_score("85"), 85.0)
        self.assertEqual(doctor.parse_score("85%"), 85.0)
        self.assertEqual(doctor.parse_score("-5"), -5.0)
        self.assertIsNone(doctor.parse_score(""))
        self.assertIsNone(doctor.parse_score("high"))
        self.assertIsNone(doctor.parse_score(None))

    def test_classify_response_type(self):
        self.assertEqual(
            doctor.classify_response_type("Partial"),
            "partial")
        self.assertEqual(
            doctor.classify_response_type("Completed"),
            "completed")
        self.assertEqual(
            doctor.classify_response_type(""), "unknown")
        self.assertEqual(
            doctor.classify_response_type(None), "unknown")

    def test_gibberish_reason_keyboard_mash(self):
        self.assertEqual(
            doctor.gibberish_reason("asdf asdf asdf"),
            "keyboard mashing")

    def test_gibberish_reason_repeated_character(self):
        self.assertIsNotNone(
            doctor.gibberish_reason("aaaaaaaaaa"))

    def test_gibberish_reason_no_vowels(self):
        self.assertIsNotNone(
            doctor.gibberish_reason("bcdfghjklm"))

    def test_gibberish_reason_same_word(self):
        self.assertIsNotNone(
            doctor.gibberish_reason("great great great"))

    def test_gibberish_reason_clean_text(self):
        self.assertIsNone(doctor.gibberish_reason(
            "The weekly report saves our team an hour."))
        self.assertIsNone(doctor.gibberish_reason("Bob"))
        self.assertIsNone(doctor.gibberish_reason(None))

    def test_is_all_caps(self):
        self.assertTrue(doctor.is_all_caps(
            "THIS FORM TOOK FAR TOO LONG TODAY"))
        self.assertFalse(doctor.is_all_caps(
            "This form took far too long today"))
        self.assertFalse(doctor.is_all_caps("OK"))

    def test_is_test_answer(self):
        self.assertTrue(doctor.is_test_answer("test"))
        self.assertTrue(doctor.is_test_answer("Lorem ipsum"))
        self.assertFalse(
            doctor.is_test_answer("Testing went well"))

    def test_risk_level(self):
        self.assertEqual(doctor.risk_level(20), "HIGH")
        self.assertEqual(doctor.risk_level(19), "MEDIUM")
        self.assertEqual(doctor.risk_level(6), "MEDIUM")
        self.assertEqual(doctor.risk_level(5), "LOW")


class TestParsingAndColumns(unittest.TestCase):
    def test_clean_rows_have_no_findings(self):
        responses, findings = audit_rows(make_rows(6))
        self.assertEqual(len(responses), 6)
        self.assertEqual(findings, [])

    def test_header_aliases(self):
        header = ["Response ID", "Started At", "Submitted At",
                  "Network", "Your name", "Your email"]
        rows = [csv_line(["x1", "2026-12-20 10:00:00",
                          "2026-12-20 10:04:00", "net-1",
                          "Sara Kim", "sara@gmail.com"])]
        responses, findings = audit_text(
            ",".join(header) + "\n" + rows[0] + "\n")
        self.assertEqual(len(responses), 1)
        self.assertEqual(findings, [])

    def test_missing_start_column_warns_with_aliases(self):
        header = ["#", "Submit Date (UTC)", "Network ID",
                  "What's your email?"]
        row = csv_line(["x1", "2026-12-20 10:04:00", "net-1",
                        "sara@gmail.com"])
        _, findings = audit_text(
            ",".join(header) + "\n" + row + "\n")
        self.assertIn("missing-start-column", codes(findings))
        message = [item.message for item in findings
                   if item.code == "missing-start-column"][0]
        self.assertIn("start date utc", message)

    def test_missing_submit_column_warns(self):
        header = ["#", "Start Date (UTC)", "Network ID",
                  "What's your email?"]
        row = csv_line(["x1", "2026-12-20 10:00:00", "net-1",
                        "sara@gmail.com"])
        _, findings = audit_text(
            ",".join(header) + "\n" + row + "\n")
        self.assertIn("missing-submit-column",
                      codes(findings))

    def test_missing_network_column_warns(self):
        header = ["#", "Start Date (UTC)", "Submit Date (UTC)",
                  "What's your email?"]
        row = csv_line(["x1", "2026-12-20 10:00:00",
                        "2026-12-20 10:04:00",
                        "sara@gmail.com"])
        _, findings = audit_text(
            ",".join(header) + "\n" + row + "\n")
        self.assertIn("missing-network-column",
                      codes(findings))

    def test_no_meta_columns_rejected(self):
        with self.assertRaises(ValueError):
            audit_text("Name,Email\nSara,sara@gmail.com\n")

    def test_empty_file_rejected(self):
        with self.assertRaises(ValueError):
            audit_text("")

    def test_malformed_row_reported_and_skipped(self):
        rows = make_rows(2) + ["t999,only-two"]
        responses, findings = audit_rows(rows)
        self.assertEqual(len(responses), 2)
        self.assertIn("malformed-row", codes(findings))

    def test_duplicate_response_id(self):
        rows = make_rows(3, {2: {"token": "t001"}})
        _, findings = audit_rows(rows)
        self.assertIn("duplicate-response-id",
                      codes(findings))

    def test_missing_response_id(self):
        rows = make_rows(3, {1: {"token": ""}})
        _, findings = audit_rows(rows)
        self.assertIn("missing-response-id", codes(findings))

    def test_invalid_date(self):
        rows = make_rows(3, {1: {"submit": "not-a-date"}})
        _, findings = audit_rows(rows)
        self.assertIn("invalid-date", codes(findings))

    def test_future_submit_date(self):
        rows = make_rows(3, {1: {
            "start": "2027-01-05 10:00:00",
            "submit": "2027-01-05 10:04:00"}})
        _, findings = audit_rows(rows)
        self.assertEqual(codes(findings).count("future-date"),
                         2)

    def test_submit_on_as_of_day_is_not_future(self):
        rows = make_rows(3, {1: {
            "start": "2026-12-24 09:00:00",
            "submit": "2026-12-24 09:04:00"}})
        _, findings = audit_rows(rows)
        self.assertNotIn("future-date", codes(findings))

    def test_bom_header(self):
        text = "\ufeff" + HEADER_LINE + "\n" + \
            "\n".join(make_rows(3)) + "\n"
        responses, findings = audit_text(text)
        self.assertEqual(len(responses), 3)
        self.assertEqual(findings, [])

    def test_quoted_commas_in_feedback(self):
        rows = make_rows(3, {1: {
            "feedback": "Fast, accurate, and easy to use."}})
        responses, findings = audit_rows(rows)
        self.assertEqual(findings, [])
        self.assertIn("Fast, accurate",
                      responses[1]["answers"]
                      ["Any other feedback?"])

    def test_email_column_detected_by_content(self):
        header = ["#", "Start Date (UTC)", "Submit Date (UTC)",
                  "Network ID", "Contact"]
        rows = [csv_line(["x%d" % i,
                          "2026-12-2%d 10:00:00" % i,
                          "2026-12-2%d 10:04:00" % i,
                          "net-%d" % i,
                          "person%d@gmail.com" % i])
                for i in range(3)]
        responses, _ = audit_text(
            ",".join(header) + "\n" + "\n".join(rows) + "\n")
        meta = responses[0]["meta"]
        self.assertEqual(
            [meta["header"][i]
             for i in meta["email_columns"]], ["Contact"])

    def test_hidden_and_score_columns_not_answers(self):
        responses, _ = audit_rows(make_rows(3))
        meta = responses[0]["meta"]
        answer_names = [meta["header"][i]
                        for i in meta["answer_columns"]]
        self.assertNotIn("utm_source", answer_names)
        self.assertNotIn("score", answer_names)
        self.assertEqual(len(answer_names), 11)

    def test_rating_columns_detected(self):
        responses, _ = audit_rows(make_rows(6))
        meta = responses[0]["meta"]
        rating_names = [meta["header"][i]
                        for i in meta["rating_columns"]]
        self.assertEqual(len(rating_names), 5)

    def test_yes_no_column_is_not_a_rating(self):
        header = ["#", "Start Date (UTC)", "Submit Date (UTC)",
                  "Network ID", "Do you agree?"]
        rows = [csv_line(["x%d" % i,
                          "2026-12-2%d 10:00:00" % i,
                          "2026-12-2%d 10:04:00" % i,
                          "net-%d" % i, i % 2])
                for i in range(4)]
        responses, _ = audit_text(
            ",".join(header) + "\n" + "\n".join(rows) + "\n")
        self.assertEqual(
            responses[0]["meta"]["rating_columns"], [])

    def test_count_column_is_not_a_rating(self):
        header = ["#", "Start Date (UTC)", "Submit Date (UTC)",
                  "Network ID", "How many people?"]
        rows = [csv_line(["x%d" % i,
                          "2026-12-2%d 10:00:00" % i,
                          "2026-12-2%d 10:04:00" % i,
                          "net-%d" % i, 2 + i])
                for i in range(4)]
        responses, _ = audit_text(
            ",".join(header) + "\n" + "\n".join(rows) + "\n")
        self.assertEqual(
            responses[0]["meta"]["rating_columns"], [])

    def test_multi_select_group_detected(self):
        responses, _ = audit_rows(make_rows(6))
        groups = responses[0]["meta"]["multi_groups"]
        self.assertEqual(len(groups), 1)
        self.assertEqual(len(groups[0][1]), 3)


class TestChecks(unittest.TestCase):
    def test_missing_network_id(self):
        _, findings = audit_rows(
            make_rows(3, {1: {"network": ""}}))
        self.assertIn("missing-network-id", codes(findings))

    def test_missing_start_date(self):
        _, findings = audit_rows(
            make_rows(3, {1: {"start": ""}}))
        self.assertIn("missing-start-date", codes(findings))

    def test_completed_no_submit(self):
        _, findings = audit_rows(
            make_rows(3, {1: {"submit": ""}}))
        self.assertIn("completed-no-submit", codes(findings))

    def test_submit_before_start(self):
        _, findings = audit_rows(make_rows(3, {1: {
            "start": "2026-12-20 10:10:00",
            "submit": "2026-12-20 10:00:00"}}))
        self.assertIn("submit-before-start", codes(findings))
        self.assertNotIn("speeder", codes(findings))

    def test_speeder(self):
        _, findings = audit_rows(make_rows(3, {1: {
            "start": "2026-12-20 10:00:00",
            "submit": "2026-12-20 10:00:03"}}))
        self.assertIn("speeder", codes(findings))

    def test_exactly_min_seconds_is_not_a_speeder(self):
        _, findings = audit_rows(make_rows(3, {1: {
            "start": "2026-12-20 10:00:00",
            "submit": "2026-12-20 10:00:10"}}))
        self.assertNotIn("speeder", codes(findings))

    def test_min_seconds_option(self):
        rows = make_rows(3, {1: {
            "start": "2026-12-20 10:00:00",
            "submit": "2026-12-20 10:00:20"}})
        _, findings = audit_rows(rows, min_seconds=30)
        self.assertIn("speeder", codes(findings))

    def test_fast_duration_outlier(self):
        rows = make_rows(6, {1: {
            "start": "2026-12-20 10:00:00",
            "submit": "2026-12-20 10:00:30"}})
        _, findings = audit_rows(rows)
        self.assertIn("fast-duration-outlier",
                      codes(findings))
        self.assertNotIn("speeder", codes(findings))

    def test_long_duration_outlier(self):
        rows = make_rows(6, {1: {
            "start": "2026-12-20 10:00:00",
            "submit": "2026-12-20 13:00:00"}})
        _, findings = audit_rows(rows)
        self.assertIn("long-duration-outlier",
                      codes(findings))

    def test_partial_by_response_type(self):
        _, findings = audit_rows(
            make_rows(3, {1: {"type": "Partial"}}))
        self.assertIn("partial-response", codes(findings))

    def test_partial_inferred_from_missing_submit(self):
        _, findings = audit_rows(make_rows(3, {1: {
            "type": "", "submit": ""}}))
        self.assertIn("partial-response", codes(findings))
        self.assertNotIn("completed-no-submit",
                         codes(findings))

    def test_blank_response(self):
        blank = {key: "" for key in KEYS[5:16]}
        blank["score"] = ""
        _, findings = audit_rows(
            make_rows(3, {1: dict(blank, type="Partial")}))
        self.assertIn("blank-response", codes(findings))

    def test_mostly_blank_response(self):
        mods = {key: "" for key in KEYS[7:16]}
        mods["score"] = ""
        _, findings = audit_rows(
            make_rows(3, {1: dict(mods, type="Partial")}))
        self.assertIn("mostly-blank-response",
                      codes(findings))

    def test_two_blank_rows_are_not_duplicate_answers(self):
        blank = {key: "" for key in KEYS[5:16]}
        blank["score"] = ""
        rows = make_rows(4, {
            1: dict(blank, type="Partial"),
            2: dict(blank, type="Partial",
                    email="other@gmail.com")})
        _, findings = audit_rows(rows)
        self.assertNotIn("duplicate-answers", codes(findings))

    def test_missing_required_answer(self):
        _, findings = audit_rows(
            make_rows(10, {3: {"name": ""}}))
        self.assertIn("missing-required-answer",
                      codes(findings))

    def test_partial_skips_missing_required(self):
        _, findings = audit_rows(make_rows(10, {3: {
            "name": "", "type": "Partial"}}))
        self.assertNotIn("missing-required-answer",
                         codes(findings))

    def test_missing_email(self):
        _, findings = audit_rows(
            make_rows(10, {3: {"email": ""}}))
        self.assertIn("missing-email", codes(findings))

    def test_missing_ending(self):
        _, findings = audit_rows(
            make_rows(10, {3: {"ending": ""}}))
        self.assertIn("missing-ending", codes(findings))

    def test_invalid_email(self):
        _, findings = audit_rows(make_rows(
            3, {1: {"email": "not-an-email"}}))
        self.assertIn("invalid-email", codes(findings))
        self.assertNotIn("fake-email", codes(findings))

    def test_disposable_email(self):
        _, findings = audit_rows(make_rows(
            3, {1: {"email": "lena@mailinator.com"}}))
        self.assertIn("disposable-email", codes(findings))

    def test_role_email(self):
        _, findings = audit_rows(make_rows(
            3, {1: {"email": "support@acmecorp.com"}}))
        self.assertIn("role-email", codes(findings))

    def test_typo_domain_email(self):
        _, findings = audit_rows(make_rows(
            3, {1: {"email": "omar@hotmial.com"}}))
        self.assertIn("typo-domain-email", codes(findings))

    def test_fake_email(self):
        _, findings = audit_rows(make_rows(
            3, {1: {"email": "test@test.com"}}))
        self.assertIn("fake-email", codes(findings))

    def test_straight_lining(self):
        mods = {"recommend": 4, "speed": 4, "quality": 4,
                "support": 4, "value": 4}
        _, findings = audit_rows(make_rows(6, {2: mods}))
        self.assertIn("straight-lining", codes(findings))

    def test_straight_lining_four_of_five(self):
        mods = {"recommend": 4, "speed": 4, "quality": 4,
                "support": 4, "value": 5}
        _, findings = audit_rows(make_rows(6, {2: mods}))
        self.assertIn("straight-lining", codes(findings))

    def test_varied_ratings_do_not_straight_line(self):
        _, findings = audit_rows(make_rows(6))
        self.assertNotIn("straight-lining", codes(findings))

    def test_test_response(self):
        _, findings = audit_rows(
            make_rows(3, {1: {"feedback": "test"}}))
        self.assertIn("test-response", codes(findings))

    def test_gibberish_text(self):
        _, findings = audit_rows(make_rows(
            3, {1: {"feedback": "asdf asdf asdf"}}))
        self.assertIn("gibberish-text", codes(findings))

    def test_all_caps_text(self):
        _, findings = audit_rows(make_rows(3, {1: {
            "feedback": "THIS FORM TOOK FAR TOO LONG TODAY"}}))
        self.assertIn("all-caps-text", codes(findings))

    def test_invalid_choice_value(self):
        _, findings = audit_rows(
            make_rows(6, {1: {"reports": "yes"}}))
        self.assertIn("invalid-choice-value", codes(findings))

    def test_no_choice_selected(self):
        mods = {"reports": 0, "alerts": 0, "exports": 0}
        _, findings = audit_rows(make_rows(6, {1: mods}))
        self.assertIn("no-choice-selected", codes(findings))

    def test_score_out_of_range(self):
        _, findings = audit_rows(
            make_rows(3, {1: {"score": -5}}))
        self.assertIn("score-out-of-range", codes(findings))

    def test_score_over_100(self):
        _, findings = audit_rows(
            make_rows(3, {1: {"score": 150}}))
        self.assertIn("score-over-100", codes(findings))

    def test_score_not_numeric(self):
        _, findings = audit_rows(
            make_rows(3, {1: {"score": "high"}}))
        self.assertIn("score-not-numeric", codes(findings))

    def test_score_on_partial(self):
        _, findings = audit_rows(make_rows(3, {1: {
            "type": "Partial", "score": 55}}))
        self.assertIn("score-on-partial", codes(findings))

    def test_duplicate_network_id(self):
        _, findings = audit_rows(make_rows(
            4, {2: {"network": "net-100"}}))
        self.assertIn("duplicate-network-id", codes(findings))
        self.assertEqual(
            codes(findings).count("duplicate-network-id"), 1)

    def test_duplicate_email_plus_tag(self):
        _, findings = audit_rows(make_rows(4, {2: {
            "email": "person0+survey@gmail.com"}}))
        self.assertIn("duplicate-email", codes(findings))

    def test_duplicate_answers(self):
        rows = make_rows(4)
        duplicate = base_row(1)
        duplicate.update({"token": "t999",
                          "network": "net-999",
                          "start": "2026-12-21 10:00:00",
                          "submit": "2026-12-21 10:04:00"})
        rows.append(csv_line([duplicate[key] for key in KEYS]))
        _, findings = audit_rows(rows)
        self.assertIn("duplicate-answers", codes(findings))

    def test_hidden_field_gap(self):
        mods = {i: {"utm_medium": ""} for i in range(4)}
        _, findings = audit_rows(make_rows(10, mods))
        self.assertIn("hidden-field-gap", codes(findings))

    def test_hidden_field_filled_no_gap(self):
        _, findings = audit_rows(make_rows(10))
        self.assertNotIn("hidden-field-gap", codes(findings))

    def test_bot_burst(self):
        mods = {}
        for i in range(5):
            mods[i] = {
                "start": "2026-12-22 08:56:0%d" % i,
                "submit": "2026-12-22 09:00:%02d" % (10 * i)}
        _, findings = audit_rows(make_rows(8, mods))
        self.assertIn("bot-burst", codes(findings))

    def test_four_close_submits_are_not_a_burst(self):
        mods = {}
        for i in range(4):
            mods[i] = {
                "start": "2026-12-22 08:56:0%d" % i,
                "submit": "2026-12-22 09:00:%02d" % (10 * i)}
        _, findings = audit_rows(make_rows(8, mods))
        self.assertNotIn("bot-burst", codes(findings))


class TestSummaryAndRender(unittest.TestCase):
    def summary_for(self, rows):
        responses, findings = audit_rows(rows)
        return doctor.summarize(responses, findings, AS_OF), \
            responses, findings

    def test_health_score_clean(self):
        summary, _, _ = self.summary_for(make_rows(6))
        self.assertEqual(summary["health_score"], 100)
        self.assertEqual(summary["errors"], 0)
        self.assertEqual(summary["warnings"], 0)

    def test_health_score_formula(self):
        rows = make_rows(10, {1: {"email": "not-an-email"}})
        summary, _, _ = self.summary_for(rows)
        self.assertEqual(summary["errors"], 1)
        self.assertEqual(summary["health_score"], 90)

    def test_completed_and_partial_counts(self):
        rows = make_rows(6, {1: {"type": "Partial"},
                             2: {"type": "Partial"}})
        summary, _, _ = self.summary_for(rows)
        self.assertEqual(summary["completed_responses"], 4)
        self.assertEqual(summary["partial_responses"], 2)

    def test_median_duration(self):
        summary, _, _ = self.summary_for(make_rows(6))
        self.assertEqual(summary["median_duration_seconds"],
                         240)

    def test_by_response_type_and_ending(self):
        summary, _, _ = self.summary_for(make_rows(6))
        self.assertEqual(summary["by_response_type"],
                         {"Completed": 6})
        self.assertEqual(summary["by_ending"],
                         {"Thank you": 6})

    def test_source_quality(self):
        # The duplicate belongs to the later row's source.
        rows = make_rows(6, {
            1: {"type": "Partial"},
            2: {"email": "not-an-email"},
            3: {"utm_source": "partner",
                "email": "person0+promo@gmail.com"},
            4: {"utm_source": "partner",
                "start": "2026-12-20 10:00:00",
                "submit": "2026-12-20 10:00:03"},
        })
        summary, _, findings = self.summary_for(rows)
        report = json.loads(
            doctor.render_json(summary, findings, AS_OF))
        self.assertEqual(report["summary"]["by_utm_source_quality"], {
            "newsletter": {"responses": 4, "partials": 1,
                           "speeders": 0, "duplicate_emails": 0,
                           "invalid_emails": 1},
            "partner": {"responses": 2, "partials": 0,
                        "speeders": 1, "duplicate_emails": 1,
                        "invalid_emails": 0},
        })
        text = doctor.render_text(summary, findings,
                                  doctor.default_opts(), AS_OF)
        lines = [line.split() for line in text.splitlines()]
        self.assertIn(["newsletter", "4", "1", "0", "0", "1"], lines)
        self.assertIn(["partner", "2", "0", "1", "1", "0"], lines)

    def test_no_quality_table_without_utm_source(self):
        text = HEADER_LINE.replace("utm_source", "utm_campaign")
        responses, findings = audit_text(text + "\n" + make_row())
        summary = doctor.summarize(responses, findings, AS_OF)
        self.assertNotIn("by_utm_source_quality", summary)
        text = doctor.render_text(summary, findings,
                                  doctor.default_opts(), AS_OF)
        self.assertNotIn("Quality by utm_source", text)

    def test_by_utm_source(self):
        rows = make_rows(6, {1: {"utm_source": "google"},
                             2: {"utm_source": ""}})
        summary, _, _ = self.summary_for(rows)
        self.assertEqual(summary["by_utm_source"]["google"], 1)
        self.assertEqual(
            summary["by_utm_source"]["(no utm_source)"], 1)
        quality = summary["by_utm_source_quality"]
        self.assertEqual(quality["(no utm_source)"]["responses"], 1)

    def test_blank_rates(self):
        rows = make_rows(10, {1: {"feedback": ""},
                              2: {"feedback": ""}})
        summary, _, _ = self.summary_for(rows)
        top = summary["blank_rates"][0]
        self.assertEqual(top["question"],
                         "Any other feedback?")
        self.assertEqual(top["blank"], 2)
        self.assertEqual(top["blank_percent"], 20)

    def test_per_response_sorted_riskiest_first(self):
        rows = make_rows(6, {3: {"email": "not-an-email"}})
        summary, _, _ = self.summary_for(rows)
        self.assertEqual(summary["per_response"][0]["response"],
                         "t004")
        self.assertEqual(summary["per_response"][0]["score"],
                         10)

    def test_findings_by_code(self):
        rows = make_rows(6, {1: {"network": ""},
                             2: {"network": ""}})
        summary, _, _ = self.summary_for(rows)
        self.assertEqual(
            summary["findings_by_code"]["missing-network-id"],
            2)

    def test_render_text_clean(self):
        summary, _, findings = self.summary_for(make_rows(6))
        text = doctor.render_text(summary, findings,
                                  doctor.default_opts(), AS_OF)
        self.assertIn("typeform-response-doctor 1.0.0", text)
        self.assertIn("No findings. This export is clean.",
                      text)

    def test_render_text_groups_findings(self):
        rows = make_rows(6, {1: {"network": ""}})
        summary, _, findings = self.summary_for(rows)
        text = doctor.render_text(summary, findings,
                                  doctor.default_opts(), AS_OF)
        self.assertIn("[WARNING] missing-network-id x1", text)
        self.assertIn("Health score:", text)

    def test_render_json(self):
        rows = make_rows(6, {1: {"network": ""}})
        summary, _, findings = self.summary_for(rows)
        report = json.loads(
            doctor.render_json(summary, findings, AS_OF))
        self.assertEqual(report["tool"],
                         "typeform-response-doctor")
        self.assertEqual(report["summary"]["responses"], 6)
        self.assertEqual(report["findings"][0]["code"],
                         "missing-network-id")

    def test_render_csv(self):
        rows = make_rows(6, {1: {"network": ""}})
        _, _, findings = self.summary_for(rows)
        text = doctor.render_csv(findings)
        lines = text.strip().split("\n")
        self.assertEqual(lines[0],
                         "response,code,severity,message")
        self.assertIn("missing-network-id", lines[1])

    def test_finding_str_and_dict(self):
        item = doctor.Finding("t001", "speeder", "warning",
                              "too fast")
        self.assertEqual(item.as_dict()["code"], "speeder")
        self.assertIn("WARNING [speeder] t001", str(item))


class TestCli(unittest.TestCase):
    def run_main(self, argv):
        stdout = io.StringIO()
        stderr = io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            code = doctor.main(argv)
        return code, stdout.getvalue(), stderr.getvalue()

    def write_csv(self, rows, encoding="utf-8",
                  header_line=HEADER_LINE):
        handle = tempfile.NamedTemporaryFile(
            "w", suffix=".csv", delete=False,
            encoding=encoding)
        handle.write(header_line + "\n" + "\n".join(rows)
                     + "\n")
        handle.close()
        self.addCleanup(os.unlink, handle.name)
        return handle.name

    def test_main_clean_exit_0(self):
        for encoding, name, flags in (
                ("utf-8", "Sara Kim", []),
                ("utf-8-sig", "Zoë", []),
                ("latin-1", "José", ["--encoding", "latin-1"]),
                ("cp1252", "O’Neil", ["--encoding", "windows-1252"])):
            with self.subTest(encoding=encoding):
                # The report shows the response ID, not the name answer.
                rows = make_rows(6, {0: {"token": name, "name": name}})
                path = self.write_csv(rows, encoding)
                code, out, _ = self.run_main(
                    [path, "--as-of", "2026-12-24"] + flags)
                self.assertEqual(code, 0)
                self.assertIn("Health score: 100/100", out)
                self.assertIn(name, out)
                parsed, _ = doctor.parse_csv(path, AS_OF, encoding)
                self.assertEqual(parsed[0]["answers"]["What's your name?"], name)

    def test_main_error_exit_1(self):
        path = self.write_csv(
            make_rows(6, {1: {"email": "not-an-email"}}))
        code, _, _ = self.run_main(
            [path, "--as-of", "2026-12-24"])
        self.assertEqual(code, 1)

    def test_main_warnings_exit_0_strict_exit_1(self):
        path = self.write_csv(
            make_rows(6, {1: {"network": ""}}))
        code, _, _ = self.run_main(
            [path, "--as-of", "2026-12-24"])
        self.assertEqual(code, 0)
        code, _, _ = self.run_main(
            [path, "--as-of", "2026-12-24", "--strict"])
        self.assertEqual(code, 1)

    def test_main_fail_on_never(self):
        path = self.write_csv(
            make_rows(6, {1: {"email": "not-an-email"}}))
        code, _, _ = self.run_main(
            [path, "--as-of", "2026-12-24",
             "--fail-on", "never"])
        self.assertEqual(code, 0)

    def test_main_fail_on_warning(self):
        path = self.write_csv(
            make_rows(6, {1: {"network": ""}}))
        code, _, _ = self.run_main(
            [path, "--as-of", "2026-12-24",
             "--fail-on", "warning"])
        self.assertEqual(code, 1)

    def test_main_check_flag(self):
        path = self.write_csv(
            make_rows(6, {1: {"email": "not-an-email"}}))
        code, _, _ = self.run_main(
            [path, "--as-of", "2026-12-24", "--check"])
        self.assertEqual(code, 1)

    def test_main_json_flag(self):
        path = self.write_csv(make_rows(6))
        code, out, _ = self.run_main(
            [path, "--as-of", "2026-12-24", "--json"])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["summary"]
                         ["responses"], 6)

    def test_main_format_csv(self):
        path = self.write_csv(
            make_rows(6, {1: {"network": ""}}))
        code, out, _ = self.run_main(
            [path, "--as-of", "2026-12-24",
             "--format", "csv"])
        self.assertEqual(code, 0)
        self.assertTrue(out.startswith(
            "response,code,severity,message"))

    def test_main_out_file(self):
        path = self.write_csv(make_rows(6))
        out_path = path + ".txt"
        self.addCleanup(
            lambda: os.path.exists(out_path)
            and os.unlink(out_path))
        code, out, _ = self.run_main(
            [path, "--as-of", "2026-12-24",
             "--out", out_path])
        self.assertEqual(code, 0)
        self.assertEqual(out, "")
        with open(out_path, encoding="utf-8") as handle:
            self.assertIn("Health score: 100/100",
                          handle.read())

    def test_main_stdin(self):
        text = HEADER_LINE + "\n" + "\n".join(make_rows(6)) \
            + "\n"
        old_stdin = sys.stdin
        sys.stdin = io.StringIO(text)
        try:
            code, out, _ = self.run_main(
                ["-", "--as-of", "2026-12-24"])
        finally:
            sys.stdin = old_stdin
        self.assertEqual(code, 0)
        self.assertIn("Responses: 6", out)

        rows = make_rows(6, {0: {"token": "José"}})
        with open(self.write_csv(rows, "latin-1"), encoding="utf-8") as stream:
            sys.stdin = stream
            try:
                code, out, _ = self.run_main(
                    ["-", "--encoding", "latin-1", "--as-of", "2026-12-24"])
                self.assertEqual(code, 0)
                self.assertIn("José", out)
                os.fstat(stream.fileno())
            finally:
                sys.stdin = old_stdin

    def test_main_input_errors_exit_2(self):
        code, _, err = self.run_main(
            ["/nonexistent/responses.csv"])
        self.assertEqual(code, 2)
        self.assertIn("error:", err)

        path = self.write_csv(make_rows(6, {0: {"name": "José"}}), "latin-1")
        code, _, err = self.run_main([path])
        self.assertEqual(code, 2)
        self.assertIn("decode", err)
        code, _, err = self.run_main([path, "--encoding", "unknown-codec"])
        self.assertEqual(code, 2)
        self.assertIn("--encoding", err)

    def test_main_bad_as_of_exit_2(self):
        path = self.write_csv(make_rows(3))
        code, _, err = self.run_main(
            [path, "--as-of", "not-a-date"])
        self.assertEqual(code, 2)
        self.assertIn("--as-of", err)

    def test_main_negative_min_seconds_exit_2(self):
        path = self.write_csv(make_rows(3))
        code, _, err = self.run_main(
            [path, "--min-seconds", "-1"])
        self.assertEqual(code, 2)
        self.assertIn("--min-seconds", err)

    def test_main_min_seconds_flag(self):
        path = self.write_csv(make_rows(6, {1: {
            "start": "2026-12-20 10:00:00",
            "submit": "2026-12-20 10:00:20"}}))
        code, out, _ = self.run_main(
            [path, "--as-of", "2026-12-24",
             "--min-seconds", "30"])
        self.assertEqual(code, 0)
        self.assertIn("speeder", out)

    def test_hidden_field_gap_and_answer_counts(self):
        rows = [row + ("," if i < 3 else ",pro")
                for i, row in enumerate(make_rows(10))]
        path = self.write_csv(rows, header_line=HEADER_LINE + ",plan")
        args = [path, "--as-of", "2026-12-24", "--json"]
        code, out, _ = self.run_main(args)
        self.assertEqual(code, 0)
        report = json.loads(out)
        self.assertEqual(report["findings"], [])
        summary = report["summary"]
        self.assertEqual(summary["answer_columns"], 12)
        self.assertIn("plan", [q["question"] for q in summary["blank_rates"]])

        code, out, _ = self.run_main(args + ["--hidden-field", "plan"])
        self.assertEqual(code, 0)
        report = json.loads(out)
        self.assertEqual([f["code"] for f in report["findings"]],
                         ["hidden-field-gap"])
        summary = report["summary"]
        self.assertEqual(summary["answer_columns"], 11)
        self.assertNotIn("plan", [q["question"] for q in summary["blank_rates"]])
        for row in summary["per_response"]:
            self.assertEqual((row["answered"], row["answer_total"]), (11, 11))

    def test_hidden_field_repeated_flags(self):
        path = self.write_csv(
            [row + ",pro,gold" for row in make_rows(5)],
            header_line=HEADER_LINE + ",plan,tier")
        code, out, _ = self.run_main([
            path, "--json", "--hidden-field", "plan",
            "--hidden-field", "tier", "--hidden-field", "plan"])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["summary"]["hidden_columns"],
                         ["utm_source", "utm_medium", "plan", "tier"])

    def test_hidden_field_matches_only_the_named_header(self):
        path = self.write_csv(
            [row + ",pro,yes" for row in make_rows(5)],
            header_line=HEADER_LINE + ",plan,Plan")
        code, out, _ = self.run_main([path, "--json", "--hidden-field", "plan"])
        self.assertEqual(code, 0)
        summary = json.loads(out)["summary"]
        self.assertIn("Plan", [q["question"] for q in summary["blank_rates"]])
        self.assertNotIn("Plan", summary["hidden_columns"])

    def test_unknown_hidden_field_exits_2(self):
        path = self.write_csv(make_rows(3))
        code, out, err = self.run_main([
            path, "--hidden-field", "utm_source", "--hidden-field", "missing"])
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertIn("--hidden-field", err)
        self.assertIn("missing", err)

    def test_version_flag(self):
        stdout = io.StringIO()
        with redirect_stdout(stdout):
            with self.assertRaises(SystemExit) as caught:
                doctor.main(["--version"])
        self.assertEqual(caught.exception.code, 0)
        self.assertIn("typeform-response-doctor 1.0.0",
                      stdout.getvalue())


class TestExamples(unittest.TestCase):
    def run_example(self, name, extra=None):
        argv = [os.path.join(EXAMPLES, name),
                "--as-of", "2026-12-24"] + (extra or [])
        stdout = io.StringIO()
        with redirect_stdout(stdout):
            code = doctor.main(argv)
        return code, stdout.getvalue()

    def test_clean_example(self):
        code, out = self.run_example("clean.csv")
        self.assertEqual(code, 0)
        self.assertIn("Responses: 10  Completed: 10  "
                      "Partial: 0", out)
        self.assertIn("Health score: 100/100", out)
        self.assertIn("Errors: 0  Warnings: 0", out)

    def test_warnings_only_example(self):
        code, out = self.run_example("warnings-only.csv")
        self.assertEqual(code, 0)
        self.assertIn("Responses: 12  Completed: 11  "
                      "Partial: 1", out)
        self.assertIn("Health score: 75/100", out)
        self.assertIn("Errors: 0  Warnings: 15", out)

    def test_warnings_only_example_strict(self):
        code, _ = self.run_example("warnings-only.csv",
                                   ["--strict"])
        self.assertEqual(code, 1)

    def test_sample_example(self):
        code, out = self.run_example("sample.csv")
        self.assertEqual(code, 1)
        self.assertIn("Responses: 33  Completed: 30  "
                      "Partial: 3", out)
        self.assertIn("Health score: 51/100", out)
        self.assertIn("Errors: 10  Warnings: 31", out)
        self.assertIn("Median completion time: 255 seconds",
                      out)


if __name__ == "__main__":
    unittest.main()
