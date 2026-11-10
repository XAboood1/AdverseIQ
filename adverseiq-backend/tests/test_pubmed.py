from app.services.pubmed_client import make_query, parse_pubmed_xml


def test_xml_pmid_is_not_inferred_from_response_order():
    xml = '<PubmedArticleSet><PubmedArticle><MedlineCitation><PMID>222</PMID><Article><ArticleTitle>A <i>real</i> title</ArticleTitle><Journal><JournalIssue><PubDate><Year>2024</Year></PubDate></JournalIssue></Journal><Abstract><AbstractText Label="RESULTS">Second article evidence</AbstractText></Abstract></Article></MedlineCitation></PubmedArticle><PubmedArticle><MedlineCitation><PMID>111</PMID><Article><ArticleTitle>Other</ArticleTitle></Article></MedlineCitation></PubmedArticle></PubmedArticleSet>'
    result = parse_pubmed_xml(xml, "2026-11-09")
    assert result[0].id == "PMID:222"
    assert result[0].title == "A real title"
    assert result[0].passage == "RESULTS: Second article evidence"
    assert result[0].year == "2024"
    assert result[1].id == "PMID:111"
    assert result[1].passage == ""


def test_query_covers_entire_pair_and_removes_query_operators():
    assert make_query(["fluconazole", "warfarin"]) == make_query(
        ["warfarin", "fluconazole"]
    )
    assert make_query(["warfarin", "fluconazole"]) != make_query(
        ["warfarin", "sertraline"]
    )
    assert "[evil]" not in make_query(["warfarin[evil]", "fluconazole"])
