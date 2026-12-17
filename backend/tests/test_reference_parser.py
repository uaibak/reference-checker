from app.services.reference_parser import (
    normalize_doi,
    normalize_text,
    parse_author_list,
    parse_bibliography,
    parse_reference,
    split_references,
)


def test_split_numbered_and_author_year_references():
    text = (
        "1. Smith, J. (2020). Spider diversity in canopy. Web Journal 1: 1-10.\n"
        "2. Jones, A. & Lee, B. (2021). Spider phylogenomics. Evolution 2(3): 20-35.\n"
        "Brown, C. (2019). Arachnid protocols. Methods 4: 5-9."
    )
    blocks = split_references(text)
    assert len(blocks) == 3
    assert blocks[0].startswith("1. Smith")
    assert blocks[2].startswith("Brown, C.")


def test_parse_numbered_reference_with_accents_and_doi():
    text = (
        "3. Mello-Leitão, A. F. & García, R. (1943). Aranhas do Rio Grande do Sul. "
        "Revista Brasileira de Biologia 3(2): 111-125. doi: 10.1234/rbb.1943.3.2.111"
    )
    parsed = parse_reference(text)
    assert parsed.reference_number == "3"
    assert parsed.first_author == "Mello-Leitão"
    assert parsed.year == "1943"
    assert parsed.title == "Aranhas do Rio Grande do Sul"
    assert parsed.journal == "Revista Brasileira de Biologia"
    assert parsed.volume == "3"
    assert parsed.issue == "2"
    assert parsed.pages == "111-125"
    assert parsed.doi == "10.1234/rbb.1943.3.2.111"
    assert parsed.needs_review is False


def test_multiline_reference_preserves_original():
    text = (
        "4. White, H. (2021). Lab protocol for DNA extraction\n"
        "   from spider legs, with notes on preservation. Protocols Exchange 7(1): 1-9."
    )
    parsed = parse_reference(text)
    assert "\n" in parsed.original_citation
    assert "from spider legs" in parsed.title
    assert parsed.original_citation.startswith("4. White")


def test_incomplete_reference_is_flagged_without_inventing_fields():
    parsed = parse_reference("5. Author, A. (2020). An unfinished citation")
    assert parsed.needs_review is True
    assert parsed.journal is None
    assert parsed.doi is None
    assert "Missing journal" in parsed.parse_notes


def test_author_list_handles_initials_and_hyphens():
    authors = parse_author_list("Smith, J. A., Jones, B. & Mello-Leitão, C. D.")
    assert authors == ["Smith, J. A.", "Jones, B.", "Mello-Leitão, C. D."]


def test_normalization_helpers():
    assert normalize_text("Araneae: Tetragnathidae!") == "araneae tetragnathidae"
    assert normalize_doi("https://doi.org/10.1234/ABC.2020") == "10.1234/abc.2020"


def test_gbt_7714_journal_style_extracts_exact_title():
    text = (
        "[1] Silva-Moreira T, Kulkarni S, Hormiga G. A total evidence phylogenetic "
        "analysis of the spider family Linyphiidae (Araneae, Araneoidea)[J]. "
        "Zootaxa, 2025, 5685(1): 1-78."
    )
    parsed = parse_reference(text)
    assert parsed.reference_number == "1"
    assert parsed.first_author == "Silva-Moreira"
    assert parsed.year == "2025"
    assert parsed.title == (
        "A total evidence phylogenetic analysis of the spider family Linyphiidae "
        "(Araneae, Araneoidea)"
    )
    assert parsed.journal == "Zootaxa"
    assert (parsed.volume, parsed.issue, parsed.pages) == ("5685", "1", "1-78")
    assert parsed.publication_type == "Article"
    assert parsed.needs_review is False


def test_gbt_7714_article_id_and_report_marker():
    journal_ref = parse_reference(
        "[17] Li Z, Zhang C, Zhang F. Advancing the systematics of Araneae: ultraconserved "
        "elements phylogenomics demonstrates the non-monophyly of Miturgidae[J]. "
        "Insect Systematics and Diversity, 2026, 10: ixag022."
    )
    assert journal_ref.volume == "10"
    assert journal_ref.pages == "ixag022"

    report_ref = parse_reference(
        "[23] Vazyme Biotech Co., Ltd. VAHTS Universal V10 RNA-seq Library Prep Kit "
        "(Premixed Version), NR616, instruction for use, version 24.1[Z]. "
        "Vazyme Biotech Co., Ltd., 2024."
    )
    assert report_ref.publication_type == "Report"
    assert report_ref.year == "2024"
    assert report_ref.title.startswith("VAHTS Universal V10 RNA-seq Library Prep Kit")
    assert report_ref.title.endswith("version 24.1")


def test_parse_bibliography_returns_one_item_per_reference():
    text = (
        "1. A, B. (2020). First title. Journal 1: 1-2.\n"
        "2. C, D. (2021). Second title. Journal 2: 3-4."
    )
    assert len(parse_bibliography(text)) == 2


def test_parse_apa_style_reference():
    parsed = parse_reference(
        "Smith, J., & Lee, B. (2020). Spider diversity in canopy. "
        "Web Ecology, 12(3), 1–10. https://doi.org/10.1234/web.2020"
    )
    assert parsed.first_author == "Smith"
    assert parsed.year == "2020"
    assert parsed.title == "Spider diversity in canopy"
    assert parsed.journal == "Web Ecology"
    assert (parsed.volume, parsed.issue, parsed.pages) == ("12", "3", "1–10")
    assert parsed.doi == "10.1234/web.2020"


def test_parse_mla_and_vancouver_style_references():
    mla = parse_reference(
        'Smith, John. "Spider diversity in canopy." Web Ecology, vol. 12, no. 3, 2020, pp. 1-10.'
    )
    assert mla.first_author == "Smith"
    assert mla.title == "Spider diversity in canopy"
    assert mla.journal == "Web Ecology"
    assert (mla.volume, mla.issue, mla.pages) == ("12", "3", "1-10")

    vancouver = parse_reference(
        "Smith J, Lee B. Spider diversity in canopy. J Web Ecol. 2020;12(3):1-10."
    )
    assert vancouver.first_author == "Smith"
    assert vancouver.journal == "J Web Ecol"
    assert (vancouver.volume, vancouver.issue, vancouver.pages) == ("12", "3", "1-10")


def test_parse_chicago_and_ieee_style_references():
    chicago = parse_reference(
        'John Smith. "Spider diversity in canopy." Web Ecology 12, no. 3 (2020): 1-10.'
    )
    assert chicago.first_author == "Smith"
    assert chicago.title == "Spider diversity in canopy"
    assert chicago.journal == "Web Ecology"
    assert (chicago.volume, chicago.issue, chicago.pages) == ("12", "3", "1-10")

    ieee = parse_reference(
        '[1] J. Smith and B. Lee, "Spider diversity in canopy," IEEE Trans. Web Ecol., '
        "vol. 12, no. 3, pp. 1-10, 2020."
    )
    assert ieee.reference_number == "1"
    assert ieee.first_author == "Smith"
    assert ieee.journal == "IEEE Trans. Web Ecol"
    assert (ieee.volume, ieee.issue, ieee.pages) == ("12", "3", "1-10")


def test_parse_bibtex_and_ris_entries():
    bibtex = parse_bibliography(
        "@article{smith2020, title={Spider diversity in canopy}, "
        "author={John Smith and Bob Lee}, journal={Web Ecology}, year={2020}, "
        "volume={12}, number={3}, pages={1--10}, doi={10.1234/web.2020}}"
    )
    assert len(bibtex) == 1
    assert bibtex[0].title == "Spider diversity in canopy"
    assert bibtex[0].authors == ["John Smith", "Bob Lee"]
    assert bibtex[0].pages == "1-10"
    assert bibtex[0].doi == "10.1234/web.2020"

    ris = parse_bibliography(
        "TY  - JOUR\nAU  - Smith, John\nAU  - Lee, Bob\nTI  - Spider diversity in canopy\n"
        "PY  - 2020\nJO  - Web Ecology\nVL  - 12\nIS  - 3\nSP  - 1\nEP  - 10\n"
        "DO  - 10.1234/web.2020\nER  -"
    )
    assert len(ris) == 1
    assert ris[0].first_author == "Smith"
    assert ris[0].journal == "Web Ecology"
    assert ris[0].pages == "1-10"
    assert ris[0].doi == "10.1234/web.2020"


def test_parse_arxiv_preprint_without_misreading_identifier_as_year():
    parsed = parse_reference(
        "Alice Author, Bob Writer. A preprint about spiders. arXiv:2101.01234, 2021."
    )
    assert parsed.year == "2021"
    assert parsed.title == "A preprint about spiders"
    assert parsed.doi is None
    assert parsed.publication_type == "Preprint"
    assert "arXiv identifier present; not stored as DOI" in parsed.parse_notes
