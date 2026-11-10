"""Rebuild the source-audited 2026-11-10 corpus from the retained original snapshot.

Relation passages below are concise source summaries, not verbatim quotations.
All statements concern drug relations; none establishes a patient's diagnosis.
"""

import json
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "app/data"
VERSION = "2026-11-10.1"
CHECKED = "2026-11-10"

# id, title, DailyMed set ID, observed label update date, relevant sections, source summary
SOURCES = [
    (
        "SRC-WARFARIN-PI",
        "COUMADIN (warfarin sodium) prescribing information",
        "91fa852c-b43d-4a55-983b-74aa6827125d",
        "2012-11-15",
        "7.1 Tables 2; 7.2 Table 3",
        "Source summary: amiodarone and cotrimoxazole inhibit warfarin metabolism; aspirin, ibuprofen and sertraline can add bleeding risk.",
    ),
    (
        "SRC-APIXABAN-PI",
        "ELIQUIS (apixaban) prescribing information",
        "7be1f4c1-bb2f-4ded-ae9a-515d2a22f93e",
        "2026-09-11",
        "7.1; 7.2",
        "Source summary: combined strong CYP3A4/P-gp inhibitors raise apixaban exposure; rifampin and St John's wort reduce exposure. Label advice depends on dose and population.",
    ),
    (
        "SRC-RIVAROXABAN-PI",
        "XARELTO (rivaroxaban) prescribing information",
        "d0e105f6-28f3-45ee-83bd-7d458835242b",
        "2026-08-12",
        "7.1; 7.2; 7.3",
        "Source summary: ketoconazole can raise rivaroxaban exposure; rifampin and St John's wort can reduce exposure. These combinations have label avoidance language.",
    ),
    (
        "SRC-SIMVASTATIN-PI",
        "Simvastatin prescribing information",
        "d053fee4-b797-4a82-8865-0b4d08b14990",
        "2026-08-19",
        "7.1 Table 2; 12.3",
        "Source summary: clarithromycin increases simvastatin exposure and muscle-toxicity risk; amiodarone and verapamil also increase myopathy risk, with dose-dependent label restrictions.",
    ),
    (
        "SRC-SERTRALINE-PI",
        "Sertraline HCl prescribing information",
        "a6d0f35c-f4f4-456d-b8d9-d56297261ad6",
        "2026-10-30",
        "4; 5.2; 7.1 Table 4",
        "Source summary: linezolid and sertraline have a contraindicated serotonergic interaction; St John's wort also adds serotonergic toxicity risk.",
    ),
    (
        "SRC-SPIRONOLACTONE-PI",
        "ALDACTONE (spironolactone) prescribing information",
        "0fed2822-3a03-4b64-9857-c682fcd462bc",
        "version-25",
        "5.1; 7.1; 7.2",
        "Source summary: ACE inhibitors, trimethoprim and potassium supplements can add severe hyperkalaemia risk; spironolactone can reduce lithium clearance.",
    ),
    (
        "SRC-TACROLIMUS-PI",
        "Tacrolimus capsules prescribing information",
        "651bd506-96b0-43e5-a4dd-db03bf9154c9",
        "version-2",
        "7.2 Table 15; 7.3",
        "Source summary: rifampin lowers tacrolimus concentrations; clarithromycin, cannabidiol and grapefruit can increase exposure. Formulation, concentration and timing matter.",
    ),
    (
        "SRC-LITHIUM-PI",
        "Lithium carbonate prescribing information",
        "2b81eabc-5c5a-4b63-88d4-3f13b45a683e",
        "accessed-2026-11-10",
        "7.1 Table 4",
        "Source summary: ibuprofen can reduce lithium renal clearance; lisinopril can increase steady-state lithium concentrations. Measurements and renal context are needed.",
    ),
    (
        "SRC-SILDENAFIL-PI",
        "VIAGRA (sildenafil) prescribing information",
        "d905dc8d-917f-4ea3-a4ee-a1ecf6967d4e",
        "accessed-2026-11-10",
        "4.1; 7.1; 12.2",
        "Source summary: sildenafil potentiates nitrate-related hypotension; concomitant organic nitrate exposure is contraindicated.",
    ),
    (
        "SRC-DIGOXIN-PI",
        "Digoxin tablets prescribing information",
        "e104c3c5-e4b8-7dbd-e053-2995a90ae339",
        "accessed-2026-11-10",
        "7.1; 7.2",
        "Source summary: digoxin is a P-gp substrate; amiodarone and verapamil can increase digoxin concentrations. Drug levels and clinical context require assessment.",
    ),
]

# pair, source, pathway, canonical relation, severity context, source locator, support summary, topic
ADDITIONS = [
    (
        ["warfarin", "amiodarone"],
        "SRC-WARFARIN-PI",
        "CYP2C9 inhibition",
        "Amiodarone can inhibit warfarin metabolism and increase anticoagulant effect and bleeding risk.",
        "Potential major bleeding; INR and exposure timing matter.",
        "7.1 Table 2, CYP2C9 inhibitors",
        "Amiodarone is listed as a CYP2C9 inhibitor.",
        "anticoagulants",
    ),
    (
        ["warfarin", "trimethoprim-sulfamethoxazole"],
        "SRC-WARFARIN-PI",
        "CYP2C9 inhibition",
        "Cotrimoxazole can inhibit warfarin metabolism and increase anticoagulant effect and bleeding risk.",
        "Potential major bleeding; measured INR is required.",
        "7.1 Table 2, CYP2C9 inhibitors",
        "Cotrimoxazole is listed among CYP2C9 inhibitors.",
        "anticoagulants",
    ),
    (
        ["warfarin", "aspirin"],
        "SRC-WARFARIN-PI",
        "additive impairment of haemostasis",
        "Aspirin with warfarin can increase bleeding risk through combined effects on haemostasis.",
        "Bleeding risk varies with indication and exposure.",
        "7.2 Table 3, antiplatelet agents",
        "Aspirin is listed among bleeding-risk combinations.",
        "anticoagulants",
    ),
    (
        ["warfarin", "ibuprofen"],
        "SRC-WARFARIN-PI",
        "NSAID-associated additive bleeding risk",
        "Ibuprofen with warfarin can increase bleeding risk; symptoms do not establish an INR.",
        "Potential gastrointestinal and other bleeding.",
        "7.2 Table 3, NSAIDs",
        "Ibuprofen is listed among bleeding-risk combinations.",
        "anticoagulants",
    ),
    (
        ["warfarin", "sertraline"],
        "SRC-WARFARIN-PI",
        "additive impairment of haemostasis",
        "Sertraline with warfarin can increase bleeding risk; the interaction does not establish a measured INR change.",
        "Bleeding risk requires professional assessment.",
        "7.2 Table 3, serotonin reuptake inhibitors",
        "Sertraline is listed among bleeding-risk combinations.",
        "anticoagulants",
    ),
    (
        ["apixaban", "ketoconazole"],
        "SRC-APIXABAN-PI",
        "combined CYP3A4 and P-gp inhibition",
        "Ketoconazole can increase apixaban exposure through combined CYP3A4 and P-gp inhibition, increasing bleeding risk.",
        "Dose- and population-dependent label restrictions; no automatic dose advice.",
        "7.1",
        "Ketoconazole is a named combined strong inhibitor.",
        "anticoagulants",
    ),
    (
        ["apixaban", "rifampin"],
        "SRC-APIXABAN-PI",
        "combined CYP3A4 and P-gp induction",
        "Rifampin can reduce apixaban exposure, potentially reducing anticoagulant protection.",
        "Label avoidance language; possible thromboembolic risk.",
        "7.2",
        "Rifampin is a named combined strong inducer.",
        "anticoagulants",
    ),
    (
        ["apixaban", "st. john's wort"],
        "SRC-APIXABAN-PI",
        "combined CYP3A4 and P-gp induction",
        "St John's wort can reduce apixaban exposure, potentially reducing anticoagulant protection.",
        "Label avoidance language; supplement formulations vary.",
        "7.2",
        "St John's wort is a named inducer.",
        "supplements",
    ),
    (
        ["rivaroxaban", "ketoconazole"],
        "SRC-RIVAROXABAN-PI",
        "combined CYP3A and P-gp inhibition",
        "Ketoconazole can increase rivaroxaban exposure and bleeding risk through combined CYP3A and P-gp inhibition.",
        "Label avoidance language for this combination.",
        "7.1; 7.2",
        "Ketoconazole is a named combined strong inhibitor.",
        "anticoagulants",
    ),
    (
        ["rivaroxaban", "rifampin"],
        "SRC-RIVAROXABAN-PI",
        "combined CYP3A and P-gp induction",
        "Rifampin can reduce rivaroxaban exposure and increase risk of reduced anticoagulant protection.",
        "Label avoidance language; thromboembolic risk.",
        "7.1; 7.3",
        "Rifampin is a named combined strong inducer.",
        "anticoagulants",
    ),
    (
        ["rivaroxaban", "st. john's wort"],
        "SRC-RIVAROXABAN-PI",
        "combined CYP3A and P-gp induction",
        "St John's wort can reduce rivaroxaban exposure and anticoagulant protection.",
        "Label avoidance language; variable supplement exposure.",
        "7.1; 7.3",
        "St John's wort is a named strong inducer.",
        "supplements",
    ),
    (
        ["simvastatin", "clarithromycin"],
        "SRC-SIMVASTATIN-PI",
        "CYP3A4 inhibition",
        "Clarithromycin can increase simvastatin exposure and the risk of myopathy and rhabdomyolysis.",
        "Concomitant use is contraindicated in the label.",
        "7.1 Table 2, strong CYP3A4 inhibitors",
        "Clarithromycin is a named macrolide inhibitor.",
        "cardiovascular",
    ),
    (
        ["simvastatin", "amiodarone"],
        "SRC-SIMVASTATIN-PI",
        "increased statin exposure and muscle-toxicity risk",
        "Amiodarone with simvastatin increases myopathy risk; simvastatin dose and patient context matter.",
        "Label imposes a simvastatin dose restriction.",
        "7.1 Table 2; 12.3",
        "Amiodarone is listed among myopathy-risk combinations.",
        "cardiovascular",
    ),
    (
        ["simvastatin", "verapamil"],
        "SRC-SIMVASTATIN-PI",
        "increased statin exposure and muscle-toxicity risk",
        "Verapamil with simvastatin increases myopathy risk; simvastatin dose and patient context matter.",
        "Label imposes a simvastatin dose restriction.",
        "7.1 Table 2; 12.3",
        "Verapamil is listed among myopathy-risk combinations.",
        "cardiovascular",
    ),
    (
        ["sertraline", "linezolid"],
        "SRC-SERTRALINE-PI",
        "SSRI plus monoamine oxidase inhibition",
        "Linezolid with sertraline increases serotonin-toxicity risk through a serotonergic pharmacodynamic interaction.",
        "Concomitant use is contraindicated in the label.",
        "4; 5.2; 7.1 Table 4",
        "Linezolid is a named MAOI interaction.",
        "serotonergic",
    ),
    (
        ["sertraline", "st. john's wort"],
        "SRC-SERTRALINE-PI",
        "additive serotonergic effects",
        "St John's wort with sertraline increases serotonin-toxicity risk; the pair alone is not diagnostic.",
        "Risk depends on exposure and recorded findings.",
        "7.1 Table 4, other serotonergic drugs",
        "St John's wort is a named serotonergic exposure.",
        "supplements",
    ),
    (
        ["spironolactone", "lisinopril"],
        "SRC-SPIRONOLACTONE-PI",
        "additive potassium retention",
        "Spironolactone with lisinopril can increase hyperkalaemia risk through combined potassium-retaining effects.",
        "Potential severe hyperkalaemia; renal function and potassium matter.",
        "5.1; 7.1, ACE inhibitors",
        "ACE inhibitors are listed as potassium-increasing medicines.",
        "cardiovascular",
    ),
    (
        ["spironolactone", "trimethoprim-sulfamethoxazole"],
        "SRC-SPIRONOLACTONE-PI",
        "additive potassium retention",
        "The trimethoprim component of cotrimoxazole can add to spironolactone-associated hyperkalaemia risk.",
        "Potential severe hyperkalaemia; measured potassium is needed.",
        "7.1, trimethoprim",
        "Trimethoprim is listed as a potassium-increasing medicine.",
        "cardiovascular",
    ),
    (
        ["spironolactone", "potassium chloride"],
        "SRC-SPIRONOLACTONE-PI",
        "potassium supplementation with potassium retention",
        "Potassium supplementation with spironolactone can increase hyperkalaemia risk.",
        "Potential severe hyperkalaemia; formulation and dose matter.",
        "5.1; 7.1, potassium supplementation",
        "Potassium supplements add to hyperkalaemia risk.",
        "supplements",
    ),
    (
        ["spironolactone", "lithium"],
        "SRC-SPIRONOLACTONE-PI",
        "reduced lithium renal clearance",
        "Spironolactone can reduce lithium renal clearance and increase lithium-toxicity risk.",
        "Lithium concentrations and renal context require assessment.",
        "7.2",
        "The label describes reduced lithium renal clearance.",
        "cardiovascular",
    ),
    (
        ["tacrolimus", "clarithromycin"],
        "SRC-TACROLIMUS-PI",
        "CYP3A inhibition",
        "Clarithromycin can increase tacrolimus concentrations and toxicity risk through CYP3A inhibition.",
        "Rapid concentration increases can occur; formulation matters.",
        "7.2 Table 15, strong inhibitors",
        "Clarithromycin is a named CYP3A inhibitor.",
        "immunosuppressants",
    ),
    (
        ["tacrolimus", "rifampin"],
        "SRC-TACROLIMUS-PI",
        "CYP3A induction",
        "Rifampin can reduce tacrolimus concentrations and increase risk of loss of immunosuppression.",
        "Possible transplant rejection; levels require measurement.",
        "7.2 Table 15, strong inducers",
        "Rifampin is a named CYP3A inducer.",
        "immunosuppressants",
    ),
    (
        ["tacrolimus", "cannabidiol"],
        "SRC-TACROLIMUS-PI",
        "reported increase in tacrolimus exposure",
        "Cannabidiol can increase tacrolimus blood levels; the clinical mechanism is not specified here.",
        "Potential toxicity; cannabidiol dose and formulation matter.",
        "7.3",
        "The label reports increased tacrolimus blood levels.",
        "supplements",
    ),
    (
        ["tacrolimus", "grapefruit juice"],
        "SRC-TACROLIMUS-PI",
        "CYP3A inhibition",
        "Grapefruit juice can increase tacrolimus concentrations and toxicity risk through CYP3A inhibition.",
        "Effect depends on juice concentration and amount.",
        "7.2 Table 15, grapefruit",
        "Juice strength affects the inhibitor classification.",
        "immunosuppressants",
    ),
    (
        ["lithium", "ibuprofen"],
        "SRC-LITHIUM-PI",
        "reduced renal blood flow and lithium clearance",
        "Ibuprofen can reduce lithium renal clearance and increase serum lithium concentrations.",
        "Potential lithium toxicity; levels and renal status matter.",
        "7.1 Table 4, NSAIDs",
        "Ibuprofen is a named NSAID example.",
        "cardiovascular",
    ),
    (
        ["lithium", "lisinopril"],
        "SRC-LITHIUM-PI",
        "increased steady-state lithium concentration",
        "Lisinopril can increase steady-state lithium concentrations and toxicity risk.",
        "Lithium levels and renal context require assessment.",
        "7.1 Table 4, renin-angiotensin antagonists",
        "Lisinopril is a named interacting medicine.",
        "cardiovascular",
    ),
    (
        ["sildenafil", "nitroglycerin"],
        "SRC-SILDENAFIL-PI",
        "potentiation of nitrate-related cGMP vasodilation",
        "Sildenafil can potentiate nitroglycerin-related hypotension through the nitric oxide/cGMP pathway.",
        "Concomitant nitrate exposure is contraindicated in the label.",
        "4.1; 7.1; 12.2",
        "The label identifies potentiation of nitrate hypotension.",
        "cardiovascular",
    ),
    (
        ["digoxin", "amiodarone"],
        "SRC-DIGOXIN-PI",
        "P-gp-related pharmacokinetic interaction",
        "Amiodarone can increase digoxin concentrations and digoxin-toxicity risk.",
        "Narrow therapeutic index; exposure requires measurement.",
        "7.1; 7.2, amiodarone row",
        "The table reports increased digoxin concentration.",
        "cardiovascular",
    ),
    (
        ["digoxin", "verapamil"],
        "SRC-DIGOXIN-PI",
        "P-gp-related pharmacokinetic interaction",
        "Verapamil can increase digoxin concentrations and digoxin-toxicity risk.",
        "Narrow therapeutic index; exposure requires measurement.",
        "7.1; 7.2, verapamil row",
        "The table reports increased digoxin concentration.",
        "cardiovascular",
    ),
]

LEGACY_SUPPORT = {
    "REL-WARFARIN-FLUCONAZOLE": (
        "Drug interactions, coumarin anticoagulants",
        "Fluconazole can increase warfarin-associated anticoagulation and bleeding.",
    ),
    "REL-SJW-CICLOSPORIN": (
        "TGA interaction table, cyclosporin/tacrolimus; mechanism discussion",
        "St John's wort can lower ciclosporin exposure through induction.",
    ),
    "REL-SERTRALINE-TRAMADOL": (
        "Warnings and drug interactions, serotonergic medicines/SSRIs",
        "Tramadol with serotonergic medicines increases serotonin-toxicity risk.",
    ),
    "REL-SJW-TACROLIMUS": (
        "TGA interaction table, cyclosporin/tacrolimus",
        "St John's wort can reduce tacrolimus levels and immunosuppression.",
    ),
    "REL-SJW-WARFARIN": (
        "TGA interaction table, warfarin",
        "St John's wort may reduce warfarin anticoagulant effect.",
    ),
    "REL-SJW-DIGOXIN": (
        "TGA interaction table, digoxin",
        "St John's wort may reduce digoxin levels and effect.",
    ),
    "REL-FLUCONAZOLE-PHENYTOIN": (
        "Drug interactions, phenytoin",
        "Fluconazole increases phenytoin exposure.",
    ),
    "REL-FLUCONAZOLE-CICLOSPORIN": (
        "Drug interactions, cyclosporine",
        "Fluconazole increases ciclosporin exposure.",
    ),
    "REL-FLUCONAZOLE-SIMVASTATIN": (
        "Drug interactions, HMG-CoA reductase inhibitors",
        "Fluconazole with simvastatin increases muscle-toxicity risk.",
    ),
    "REL-FLUCONAZOLE-ATORVASTATIN": (
        "Drug interactions, HMG-CoA reductase inhibitors",
        "Fluconazole with atorvastatin increases muscle-toxicity risk.",
    ),
    "REL-FLUCONAZOLE-GLIPIZIDE": (
        "Drug interactions, sulfonylureas",
        "Fluconazole can increase glipizide exposure and hypoglycaemia risk.",
    ),
    "REL-FLUCONAZOLE-GLYBURIDE": (
        "Drug interactions, sulfonylureas",
        "Fluconazole can increase glyburide exposure and hypoglycaemia risk.",
    ),
    "REL-FLUCONAZOLE-TACROLIMUS": (
        "Drug interactions, tacrolimus",
        "Oral tacrolimus exposure increases; the label distinguishes intravenous use.",
    ),
}


def build():
    original = DATA / "corpus_versions/2026-11-09.1.json"
    if not original.exists():
        original.parent.mkdir(parents=True, exist_ok=True)
        current = json.loads((DATA / "curated_corpus.json").read_text(encoding="utf-8"))
        if current["version"] != "2026-11-09.1":
            raise ValueError("Original corpus snapshot is required")
        shutil.copyfile(DATA / "curated_corpus.json", original)
    data = json.loads(original.read_text(encoding="utf-8"))
    sources = {s["id"]: s for s in data["sources"]}
    audits = []
    for sid, title, setid, updated, sections, passage in SOURCES:
        url = f"https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid={setid}"
        if updated.startswith("version-"):
            url = f"https://dailymed.nlm.nih.gov/dailymed/lookup.cfm?setid={setid}&version={updated.split('-')[1]}"
        sources[sid] = dict(
            id=sid,
            title=title,
            year=updated[:4] if updated[:4].isdigit() else CHECKED[:4],
            url=url,
            source="label",
            passage=passage,
            retrieved_at=CHECKED,
            version=f"setid-{setid}:{updated}",
            identity_status="curated",
        )
        audits.append(
            dict(
                source_id=sid,
                set_id=setid,
                source_url=url,
                citation=f"{title}. DailyMed/NLM. Sections {sections}. Accessed {CHECKED}.",
                observed_label_version=updated,
                sections=sections,
                audit_status="primary_source_checked",
                checked_on=CHECKED,
                auditor="Codex-assisted primary-source audit; no independent clinical reviewer",
                passage_kind="paraphrased_source_summary",
            )
        )
    relations = data["relations"]
    for relation in relations:
        section, passage = LEGACY_SUPPORT[relation["id"]]
        relation.update(
            supporting_passage=passage,
            source_locator=section,
            severity_context="Potential clinically important interaction; actual severity depends on dose, route, findings and measurements.",
            category="supplements"
            if "st. john's wort" in relation["drugs"]
            else "immunosuppressants"
            if any(n in relation["drugs"] for n in ["tacrolimus", "ciclosporin"])
            else "serotonergic"
            if "sertraline" in relation["drugs"]
            else "anticoagulants"
            if "warfarin" in relation["drugs"]
            else "other_established",
        )
    for (
        drugs,
        sid,
        pathway,
        text,
        severity_context,
        section,
        passage,
        category,
    ) in ADDITIONS:
        rid = "REL-" + "-".join(
            n.upper().replace(". ", "").replace("'", "").replace(" ", "-")
            for n in drugs
        )
        relations.append(
            dict(
                id=rid,
                drugs=drugs,
                severity="major",
                pathway=pathway,
                text=text,
                evidence_ids=[sid],
                severity_context=severity_context,
                source_locator=section,
                supporting_passage=passage,
                category=category,
            )
        )
    for relation in relations:
        relation.update(
            knowledge_type="curated_relation",
            severity_basis="Prototype qualitative grouping from source warnings; not a validated commercial severity grade or patient triage score",
            audit_status="primary_source_checked",
            reviewed_on=CHECKED,
            auditor="Codex-assisted primary-source audit; not independent clinical validation",
            passage_kind="paraphrased_source_summary",
            relation_version=VERSION,
        )
    for source in sources.values():
        if not any(a["source_id"] == source["id"] for a in audits):
            audits.append(
                dict(
                    source_id=source["id"],
                    source_url=source["url"],
                    citation=f"{source['title']}. Accessed {CHECKED}.",
                    observed_label_version=source["version"],
                    sections="See each relation's source_locator; safety sources retain configured-rule scope",
                    audit_status="primary_source_checked",
                    checked_on=CHECKED,
                    auditor="Codex-assisted primary-source audit; no independent clinical reviewer",
                    passage_kind="paraphrased_source_summary",
                )
            )
    data.update(
        version=VERSION,
        review_status="AI-assisted primary-source audit; not independently clinically reviewed",
        sources=list(sources.values()),
        relations=relations,
        source_audits=audits,
        coverage_limitations=[
            "A deliberately selected interaction snapshot, not a comprehensive clinical drug database.",
            "Name recognition, absent relations and negative controls do not establish clinical safety.",
            "Dose, route, formulation, timing, renal function and measured concentrations can change clinical significance.",
            "Severity is a qualitative curation category, not a validated patient triage score.",
            "Retrieved literature and generated hypotheses are not promoted to curated relations automatically.",
            "Primary-source checking was AI-assisted; no independent clinician audit or clinical validation is claimed.",
        ],
        literature_policy=dict(
            knowledge_type="literature_derived_hypothesis",
            documented_eligible=False,
            notice="PubMed records establish source identity. Generated claims require a separate relation-level source audit before curation.",
        ),
    )
    data["known_names"] = sorted(
        set(data["known_names"]) | {drug for r in relations for drug in r["drugs"]}
    )
    data["aliases"].update(
        {
            "cotrimoxazole": "trimethoprim-sulfamethoxazole",
            "co-trimoxazole": "trimethoprim-sulfamethoxazole",
            "bactrim": "trimethoprim-sulfamethoxazole",
            "septra": "trimethoprim-sulfamethoxazole",
            "rifampicin": "rifampin",
            "eliquis": "apixaban",
            "xarelto": "rivaroxaban",
            "aldactone": "spironolactone",
            "viagra": "sildenafil",
            "cbd": "cannabidiol",
            "glyceryl trinitrate": "nitroglycerin",
        }
    )
    target = DATA / "curated_corpus.json"
    target.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (DATA / f"corpus_versions/{VERSION}.json").write_text(
        target.read_text(encoding="utf-8"), encoding="utf-8"
    )
    print(
        f"Built {VERSION}: {len(relations)} curated relations, {len(sources)} sources; literature is not eligible for documented labels"
    )


if __name__ == "__main__":
    build()
