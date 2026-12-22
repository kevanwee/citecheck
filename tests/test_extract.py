from citecheck import CitationKind, extract_citations, unrecognised


def keys(text):
    return [c.key for c in extract_citations(text)]


def test_sg_neutral_with_pinpoint():
    cs = extract_citations("See Sembcorp [2013] SGCA 43 at [101].")
    assert len(cs) == 1
    c = cs[0]
    assert c.key == "[2013] SGCA 43"
    assert c.kind is CitationKind.CASE_NEUTRAL
    assert c.jurisdiction == "SG"
    assert c.pinpoint == "101"
    assert c.url_hint == "https://www.elitigation.sg/gd/s/2013_SGCA_43"


def test_sg_court_variants():
    assert keys("[2024] SGHC(A) 5; [2023] SGHC(I) 2; [2022] SGHCR 9; [2021] SGDC 100") == [
        "[2024] SGHC(A) 5", "[2023] SGHC(I) 2", "[2022] SGHCR 9", "[2021] SGDC 100"]


def test_slr_report():
    cs = extract_citations("[2013] 4 SLR 193 and [2009] 3 SLR(R) 883")
    assert [c.key for c in cs] == ["[2013] 4 SLR 193", "[2009] 3 SLR(R) 883"]
    assert cs[0].kind is CitationKind.CASE_REPORT
    assert cs[0].volume == "4"


def test_uk_neutral_and_report():
    cs = extract_citations(
        "[2015] UKSC 72, [2016] AC 742; [2020] EWHC 123 (Comm); [2019] EWCA Civ 7")
    assert [c.key for c in cs] == ["[2015] UKSC 72", "[2016] AC 742", "[2020] EWHC 123",
                                   "[2019] EWCA Civ 7"]
    assert cs[2].division == "Comm"
    assert cs[2].url_hint == "https://caselaw.nationalarchives.gov.uk/ewhc/comm/2020/123"


def test_au_neutral_and_report():
    assert keys("[2012] HCA 4 and (1992) 175 CLR 1") == ["[2012] HCA 4", "(1992) 175 CLR 1"]


def test_statute_forms():
    text = ("under s 18(2) of the Supreme Court of Judicature Act 1969, section 2 of the "
            "Interpretation Act 1965, and ss 6(1) and 24A of the Limitation Act 1959")
    cs = [c for c in extract_citations(text) if c.kind is CitationKind.STATUTE]
    assert [c.key for c in cs] == [
        "Supreme Court of Judicature Act 1969 s 18(2)",
        "Interpretation Act 1965 s 2",
        "Limitation Act 1959 s 6(1) and 24A",
    ]


def test_dedupe_counts_occurrences_and_keeps_first_position():
    cs = extract_citations("A [2013] SGCA 43 at [101]. B. C [2013] SGCA 43 again.")
    assert len(cs) == 1
    assert cs[0].occurrences == 2
    assert cs[0].pinpoint == "101"


def test_context_is_the_containing_sentence():
    text = "First sentence. The test is in [2013] SGCA 43 at [101]. Third sentence."
    c = extract_citations(text)[0]
    assert c.context == "The test is in [2013] SGCA 43 at [101]."


def test_negatives():
    assert keys("Section 12 of the report. In 2013 the SGCA decided 43 cases. [2013] 43") == []
    assert keys("The figure was [2019] million.") == []


def test_order_is_by_position_across_kinds():
    text = "s 2 of the Interpretation Act 1965 then [2013] SGCA 43 then [2015] UKSC 72"
    assert keys(text) == ["Interpretation Act 1965 s 2", "[2013] SGCA 43", "[2015] UKSC 72"]


# -- rules of court, abbreviations, Acts without a year, and what was not recognised ------


def test_rules_of_court():
    text = ("Under O 6 r 7 of the Rules of Court 2021, and Order 9, Rule 16(1)(a) of the Rules "
            "of Court 2021; see also O. 22A r. 1 of the Rules of Court "
            "(Cap 322, R 5, 2014 Rev Ed).")
    cs = extract_citations(text)
    assert [c.key for c in cs] == ["Rules of Court 2021 O 6 r 7",
                                   "Rules of Court 2021 O 9 r 16(1)(a)",
                                   "Rules of Court 2014 O 22A r 1"]
    assert {c.kind for c in cs} == {CitationKind.RULE}


def test_rule_without_its_instrument_is_reported_not_guessed():
    # The 2014 and 2021 Rules number their Orders differently, so the year matters.
    assert keys("The defendant relied on O 14 r 1.") == []
    assert unrecognised("The defendant relied on O 14 r 1.") == ["O 14 r 1"]


def test_abbreviation_defined_in_the_draft():
    text = ('The Personal Data Protection Act 2012 ("PDPA") applies. Section 26D of the PDPA '
            "requires notice; see also s 24 PDPA.")
    assert keys(text) == ["Personal Data Protection Act 2012 s 26D",
                          "Personal Data Protection Act 2012 s 24"]


def test_common_singapore_abbreviations_without_a_definition():
    assert keys("s 26D of the PDPA; s 11 UCTA; s 18(2) of the SCJA 1969") == [
        "Personal Data Protection Act 2012 s 26D", "Unfair Contract Terms Act 1977 s 11",
        "Supreme Court of Judicature Act 1969 s 18(2)"]


def test_abbreviation_with_another_year_is_not_assumed_to_be_the_singapore_act():
    # The PDPA 2010 is Malaysia's.
    assert keys("s 5 of the PDPA 2010") == []
    assert unrecognised("s 5 of the PDPA 2010") == ["s 5 of the PDPA 2010"]


def test_act_without_a_year_uses_the_year_given_elsewhere():
    text = "The Companies Act 1967 applies. See section 157 of the Companies Act."
    assert keys(text) == ["Companies Act 1967 s 157"]
    alone = "See section 157 of the Companies Act."
    assert keys(alone) == []
    assert unrecognised(alone) == ["section 157 of the Companies Act"]


def test_unknown_reports_and_foreign_sections_are_listed():
    text = "See [2019] 2 MLJ 115, [2024] SGABC 5 and s 7 of the FSMA. Compare [2013] SGCA 43."
    assert unrecognised(text) == ["[2019] 2 MLJ 115", "[2024] SGABC 5", "s 7 of the FSMA"]


def test_ordinary_text_is_not_listed_as_unrecognised():
    text = ("Section 12 of the report. [2013] 43. The figure was [2019] million. Clause 5 of the "
            "Agreement. In order 6 rooms were booked. [2013] SGCA 43 at [101]. "
            "Section 4 of this Deed.")
    assert unrecognised(text) == []


def test_act_names_with_joining_words_and_digits_are_not_cut_short():
    text = ("Section 4 of the Protection from Harassment Act 2014 (the \"POHA\"), s 3 POHA, "
            "s 5 of the COVID-19 (Temporary Measures) Act 2020 and "
            "s 2 of the Carriage of Goods by Sea Act 1972.")
    assert [c.key for c in extract_citations(text)] == [
        "Protection from Harassment Act 2014 s 4", "Protection from Harassment Act 2014 s 3",
        "COVID-19 (Temporary Measures) Act 2020 s 5", "Carriage of Goods by Sea Act 1972 s 2"]


def test_two_letter_abbreviation_and_act_first_order_are_never_silent():
    cs = extract_citations('The Defamation Act 2014 ("DA") applies. See s 5 of the DA.')
    assert [c.key for c in cs] == ["Defamation Act 2014 s 5"]
    assert unrecognised("See s 5 of the DA; Companies Act 1967, s 157.") == [
        "s 5 of the DA", "Companies Act 1967, s 157"]
