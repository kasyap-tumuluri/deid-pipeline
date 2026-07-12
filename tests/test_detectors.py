"""Unit tests for the v2 direct-detector regex coverage (Pile A gaps).

Layer 1 external validation named four domain-independent regex holes: ID (41/50%),
ADDRESS (47/64%), DATE (63/74%), PHONE (75/86%). v2 adds SHAPE-based coverage for the
identifier forms that exist in the world — not the specific missed values in the Layer 1
sample (that would be tuning to the test set). These tests assert the new shapes fire and
that previously-covered shapes still fire (no regression). The recall/precision effect is
measured separately by re-running Layer 1 against v2 (the before/after).
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from detectors import (  # noqa: E402
    ADDRESS_RES,
    DATE_RE,
    ID_RES,
    PHONE_RES,
)


def _fires(regexes, text):
    return any(r.search(text) for r in regexes)


# --- ID: space/dot separated and alphanumeric shapes (was hyphen-only) --------
def test_space_separated_ssn_shape_is_matched():
    assert _fires(ID_RES, "my social was 385 91 7062 back then")


def test_dot_separated_numeric_id_shape_is_matched():
    assert _fires(ID_RES, "the file number 756.4395.8065 on the form")


def test_alphanumeric_id_shape_is_matched():
    assert _fires(ID_RES, "plan id A12457698 and record FL123456789")


def test_alpha_prefixed_hyphenated_id_with_trailing_letter():
    assert _fires(ID_RES, "case PT-112324-B was assigned")


def test_existing_hyphenated_id_shape_still_matched():
    assert _fires(ID_RES, "reference 2018-04471 in the docket")


# --- PHONE: international formats (was US-only) --------------------------------
def test_international_plus_prefixed_phone_is_matched():
    assert _fires(PHONE_RES, "call me on +44 20 7946 0018 any time")


def test_leading_zero_grouped_phone_is_matched():
    assert _fires(PHONE_RES, "the office line is 020 6807026")


def test_existing_us_phone_still_matched():
    assert _fires(PHONE_RES, "reach me at (415) 555-2671")


# --- DATE: numeric slash and ISO dates (spaCy missed these) -------------------
def test_numeric_slash_date_is_matched():
    assert DATE_RE.search("it happened on 01/06/2023 that year")


def test_iso_date_is_matched():
    assert DATE_RE.search("dated 2023-01-06 in the record")


# --- ADDRESS: street lines and secondary units (was spaCy FAC only) -----------
def test_street_address_is_matched():
    assert _fires(ADDRESS_RES, "I lived at 74 Elm Street for years")


def test_secondary_unit_is_matched():
    assert _fires(ADDRESS_RES, "it was Apt. 748 on the third floor")
