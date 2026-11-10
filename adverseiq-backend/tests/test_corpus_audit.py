import pytest

from app.schemas.analysis import ModelDraft
from app.services.corpus import corpus
from app.services.verification import verify


@pytest.mark.parametrize("relation_id", sorted(corpus.relations))
def test_each_curated_relation_is_traceable_and_verifies_only_its_own_pair(relation_id):
    relation = corpus.relations[relation_id]
    assert relation["audit_status"] == "primary_source_checked"
    assert relation["knowledge_type"] == "curated_relation"
    assert relation["relation_version"] == corpus.version
    assert (
        relation["source_locator"]
        and relation["supporting_passage"]
        and relation["severity_context"]
    )
    assert len(set(relation["drugs"])) == 2
    assert set(relation["drugs"]) <= corpus.names
    assert relation_id in {
        r["id"] for r in corpus.lookup(list(reversed(relation["drugs"])))
    }
    assert set(relation["evidence_ids"]) <= corpus.sources.keys()
    audits = {r["source_id"]: r for r in corpus.data["source_audits"]}
    for source_id in relation["evidence_ids"]:
        source = corpus.sources[source_id]
        assert source.url.startswith("https://") and source.passage and source.version
        assert audits[source_id]["citation"] and audits[source_id]["checked_on"]
    draft = ModelDraft.model_validate(
        dict(
            hypotheses=[
                dict(
                    id="H1",
                    description="Possible medication contribution",
                    claims=[
                        dict(
                            text="Generated paraphrase",
                            relation_id=relation_id,
                            drugs=relation["drugs"],
                            evidence_ids=relation["evidence_ids"],
                        )
                    ],
                    supporting_evidence=[],
                    conflicting_evidence=[],
                )
            ],
            missing_information=[],
            assessment="insufficient_evidence",
            supplementary_concerns=[],
        )
    )
    verified, _ = verify(draft, relation["drugs"], set(relation["evidence_ids"]))
    assert verified[0].claims[0].support == "documented"
    assert verified[0].claims[0].text == relation["text"]
    draft.hypotheses[0].claims[0].drugs = [
        relation["drugs"][0],
        "unrelated experimental ingredient",
    ]
    wrong, _ = verify(draft, relation["drugs"], set(relation["evidence_ids"]))
    assert wrong[0].claims[0].support == "unverified"


def test_expanded_corpus_has_no_duplicate_pairs_or_unreviewed_promotions():
    assert 30 <= len(corpus.relations) <= 50
    pairs = [frozenset(r["drugs"]) for r in corpus.relations.values()]
    assert len(pairs) == len(set(pairs))
    assert corpus.data["literature_policy"]["documented_eligible"] is False
    assert corpus.data["coverage_limitations"]
    assert not corpus.lookup(["metformin", "st. john's wort"])
    assert corpus.normalize_local("cotrimoxazole") == (
        "trimethoprim-sulfamethoxazole",
        True,
    )
