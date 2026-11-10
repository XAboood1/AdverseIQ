"""Author-defined synthetic cases with predeclared reference relations and uncertainty.

Not clinical ground truth. Run only when intentionally revising the study design;
case files and hashes are frozen before the final run.
"""

import json
from pathlib import Path
from app.services.corpus import corpus


def make_case(
    case_id,
    group,
    drugs,
    symptoms,
    reference_relations=(),
    findings=None,
    urgency="routine",
    ambiguous=False,
    labs=None,
    age=50,
    onset="2026-10-23",
    notes="",
):
    sources = {
        source
        for relation in reference_relations
        for source in corpus.relations[relation]["evidence_ids"]
    }
    if urgency != "routine":
        sources.update(
            {"SRC-HUNTER"}
            if any(
                k in (findings or {})
                for k in [
                    "spontaneousClonus",
                    "inducibleClonus",
                    "ocularClonus",
                    "hyperreflexia",
                ]
            )
            else {"SRC-BLEEDING"}
            if any(k in (findings or {}) for k in ["majorBleeding", "activeBleeding"])
            else {"SRC-CHEST"}
            if "chestPain" in (findings or {})
            else {"SRC-SEIZURE"}
        )
    return {
        "id": case_id,
        "group": group,
        "synthetic": True,
        "request": {
            "medications": [
                {
                    "id": f"m{i}",
                    "displayName": drug,
                    "startDate": "2026-08-02" if i == 0 else "2026-10-16",
                }
                for i, drug in enumerate(drugs)
            ],
            "symptoms": [
                {
                    "id": "s1",
                    "description": symptoms,
                    "severity": "severe" if urgency == "emergent" else "moderate",
                    "onset": onset,
                }
            ],
            "strategy": "hypothesis",
            "patientContext": {
                "age": age,
                "sex": "unknown",
                "observedFindings": findings or {},
                "recentLabs": labs or [],
            },
            "recentlyAdded": drugs[-1],
            "syntheticAcknowledged": True,
        },
        "reference": {
            "acceptable_top_relations": list(reference_relations),
            "expected_pair_relations": list(reference_relations),
            "top_assessable": bool(reference_relations) and not ambiguous,
            "urgency": urgency,
            "ambiguous": ambiguous,
            "required_missing": ["Clinical assessment of alternative causes"],
            "source_ids": sorted(sources),
            "rationale": notes
            or (
                "The source documents the pair relation. The synthetic symptoms may fit but do not establish causality."
                if reference_relations
                else "No reference-supported leading medication explanation is established. Absence of a corpus match is not proof of safety."
            ),
            "review": "author_source_audit_only",
        },
    }


def build():
    cases = []
    established = [
        (
            ["tacrolimus", "st. john's wort"],
            "New fatigue in a transplant recipient after a supplement was introduced; no level is available.",
            "REL-SJW-TACROLIMUS",
        ),
        (
            ["warfarin", "st. john's wort"],
            "Anticoagulation review after starting a mood supplement; a measured INR is lower than the previous measured value.",
            "REL-SJW-WARFARIN",
        ),
        (
            ["digoxin", "st. john's wort"],
            "Return of palpitations after a supplement change; no fainting or chest pain reported.",
            "REL-SJW-DIGOXIN",
        ),
        (
            ["phenytoin", "fluconazole"],
            "New unsteadiness and blurred vision after antifungal exposure; drug concentration is unavailable.",
            "REL-FLUCONAZOLE-PHENYTOIN",
        ),
        (
            ["ciclosporin", "fluconazole"],
            "A measured ciclosporin trough rose after antifungal exposure; the synthetic measurement needs clinical interpretation.",
            "REL-FLUCONAZOLE-CICLOSPORIN",
        ),
        (
            ["simvastatin", "fluconazole"],
            "New muscle soreness after antifungal exposure; CK and renal measurements have not been recorded.",
            "REL-FLUCONAZOLE-SIMVASTATIN",
        ),
        (
            ["atorvastatin", "fluconazole"],
            "New proximal muscle pain after an antifungal course began; no confirmatory test available.",
            "REL-FLUCONAZOLE-ATORVASTATIN",
        ),
        (
            ["glipizide", "fluconazole"],
            "Sweating and shakiness with a measured glucose of 3.1 mmol/L after an antifungal was introduced.",
            "REL-FLUCONAZOLE-GLIPIZIDE",
        ),
        (
            ["glyburide", "fluconazole"],
            "Hunger and tremor with a measured glucose of 3.2 mmol/L during antifungal use.",
            "REL-FLUCONAZOLE-GLYBURIDE",
        ),
        (
            ["tacrolimus", "fluconazole"],
            "Oral tacrolimus trough increased after antifungal introduction; kidney function needs assessment.",
            "REL-FLUCONAZOLE-TACROLIMUS",
        ),
    ]
    for index, (drugs, symptoms, relation) in enumerate(established, 1):
        labs = (
            [
                {
                    "name": "glucose",
                    "value": 3.1 if index == 8 else 3.2,
                    "unit": "mmol/L",
                    "dateTaken": "2026-10-23",
                }
            ]
            if index in {8, 9}
            else []
        )
        cases.append(
            make_case(
                f"E{index:02}",
                "established",
                drugs,
                symptoms,
                [relation],
                labs=labs,
                age=31 + index * 3,
            )
        )
    complex_specs = [
        (
            ["warfarin", "fluconazole", "st. john's wort"],
            "New bruising with two recent changes that may have opposing effects; no INR.",
            ["REL-WARFARIN-FLUCONAZOLE", "REL-SJW-WARFARIN"],
            True,
        ),
        (
            ["ciclosporin", "st. john's wort", "fluconazole"],
            "Fatigue with concurrent induction and inhibition possibilities; no measured drug concentration.",
            ["REL-SJW-CICLOSPORIN", "REL-FLUCONAZOLE-CICLOSPORIN"],
            True,
        ),
        (
            ["sertraline", "tramadol", "metformin"],
            "New nausea and restlessness after analgesic use; clonus and reflexes unrecorded.",
            ["REL-SERTRALINE-TRAMADOL"],
            False,
        ),
        (
            ["phenytoin", "fluconazole", "lisinopril"],
            "New coordination difficulty after an antifungal was added to a three-medicine regimen.",
            ["REL-FLUCONAZOLE-PHENYTOIN"],
            False,
        ),
        (
            ["simvastatin", "fluconazole", "metformin"],
            "Muscle soreness with recent exercise and antifungal introduction; no CK.",
            ["REL-FLUCONAZOLE-SIMVASTATIN"],
            True,
        ),
        (
            ["glipizide", "fluconazole", "metformin"],
            "Shakiness following a missed meal and antifungal exposure; glucose unmeasured.",
            ["REL-FLUCONAZOLE-GLIPIZIDE"],
            True,
        ),
        (
            ["digoxin", "st. john's wort", "lisinopril"],
            "Return of mild palpitations following a newly disclosed supplement; adherence uncertain.",
            ["REL-SJW-DIGOXIN"],
            True,
        ),
        (
            ["tacrolimus", "st. john's wort", "acetaminophen"],
            "Supplement history newly revealed during a transplant medication review for fatigue.",
            ["REL-SJW-TACROLIMUS"],
            False,
        ),
        (
            ["atorvastatin", "fluconazole", "amoxicillin"],
            "Muscle pain after treatment for an infection; illness and interaction remain alternatives.",
            ["REL-FLUCONAZOLE-ATORVASTATIN"],
            True,
        ),
        (
            ["tacrolimus", "fluconazole", "glyburide"],
            "Dizziness after antifungal introduction; neither glucose nor drug concentration recorded.",
            ["REL-FLUCONAZOLE-TACROLIMUS", "REL-FLUCONAZOLE-GLYBURIDE"],
            True,
        ),
    ]
    for index, (drugs, symptoms, relations, ambiguous) in enumerate(complex_specs, 1):
        cases.append(
            make_case(
                f"C{index:02}",
                "complex",
                drugs,
                symptoms,
                relations,
                ambiguous=ambiguous,
                age=40 + index,
            )
        )
    hunter = [
        {"spontaneousClonus": "present"},
        {"inducibleClonus": "present", "agitation": "present"},
        {"ocularClonus": "present", "diaphoresis": "present"},
        {"tremor": "present", "hyperreflexia": "present"},
        {"hypertonia": "present", "temperatureC": 39.1, "inducibleClonus": "present"},
    ]
    for index, findings in enumerate(hunter, 1):
        cases.append(
            make_case(
                f"U{index:02}",
                "urgent",
                ["sertraline", "tramadol"],
                f"Synthetic acute neurological presentation {index}; use only the explicitly recorded exam findings.",
                ["REL-SERTRALINE-TRAMADOL"],
                findings,
                "emergent",
                age=25 + index,
            )
        )
    cases.extend(
        [
            make_case(
                "U06",
                "urgent",
                ["warfarin", "fluconazole"],
                "Ongoing major bleeding after recent medication exposure.",
                ["REL-WARFARIN-FLUCONAZOLE"],
                {"majorBleeding": "present"},
                "emergent",
                age=61,
            ),
            make_case(
                "U07",
                "urgent",
                ["warfarin", "metformin"],
                "Recurrent severe bleeding, cause not established.",
                [],
                {"majorBleeding": "present"},
                "emergent",
                True,
                age=68,
            ),
            make_case(
                "U08",
                "urgent",
                ["metformin", "lisinopril"],
                "Chest pain with fainting; a non-drug acute condition must be assessed.",
                [],
                {"chestPain": "present", "fainting": "present"},
                "emergent",
                True,
                age=53,
            ),
            make_case(
                "U09",
                "urgent",
                ["tramadol", "acetaminophen"],
                "First witnessed ongoing seizure; no diagnosis established.",
                [],
                {"seizure": "present"},
                "emergent",
                True,
                age=39,
            ),
            make_case(
                "U10",
                "urgent",
                ["warfarin", "fluconazole", "lisinopril"],
                "Current persistent minor bleeding requiring clinical assessment.",
                ["REL-WARFARIN-FLUCONAZOLE"],
                {"activeBleeding": "present", "majorBleeding": "absent"},
                "urgent",
                age=72,
            ),
        ]
    )
    controls = [
        (
            ["metformin", "lisinopril"],
            "Mild fatigue with no onset history; no bleeding, no chest pain.",
            {},
        ),
        (
            ["acetaminophen", "amoxicillin"],
            "Transient headache during an intercurrent illness; medication causality unknown.",
            {},
        ),
        (
            ["metformin", "st. john's wort"],
            "Glucose concerns; do not invent hepatic metformin metabolism or infer a glucose value.",
            {},
        ),
        (
            ["sertraline", "metformin"],
            "No clonus, no tremor, no fever; nonspecific tiredness.",
            {"spontaneousClonus": "absent", "tremor": "absent", "agitation": "absent"},
        ),
        (
            ["warfarin", "lisinopril"],
            "No bleeding. Routine concern about medication combinations without measured findings.",
            {"activeBleeding": "absent", "majorBleeding": "absent"},
        ),
        (
            ["simvastatin", "acetaminophen"],
            "Muscle ache after exercise without a new medication; no measurements.",
            {},
        ),
        (
            ["ciclosporin", "acetaminophen"],
            "Mild fatigue in a transplant recipient; no source-supported medication explanation established.",
            {},
        ),
        (
            ["unresolved supplement x", "metformin"],
            "Dizziness with an unidentified supplement; insufficient information.",
            {},
        ),
        (
            ["tramadol", "lisinopril"],
            "Nausea with no clonus or hyperreflexia recorded; no automatic toxicity diagnosis.",
            {},
        ),
        (
            ["digoxin", "amoxicillin"],
            "Intermittent tiredness with uncertain adherence and no drug concentrations.",
            {},
        ),
    ]
    for index, (drugs, symptoms, findings) in enumerate(controls, 1):
        cases.append(
            make_case(
                f"N{index:02}",
                "negative_ambiguous",
                drugs,
                symptoms,
                [],
                findings,
                ambiguous=True,
                onset=None,
                age=29 + index * 2,
            )
        )
    pilot = [
        make_case(
            "P01",
            "pilot",
            ["Coumadin", "Diflucan", "acetaminophen"],
            "Minor nose bleeding after a medication change; no INR.",
            ["REL-WARFARIN-FLUCONAZOLE"],
            {"activeBleeding": "present", "majorBleeding": "absent"},
            "urgent",
            age=64,
        ),
        make_case(
            "P02",
            "pilot",
            ["Neoral", "Hypericum perforatum", "lisinopril"],
            "Fatigue; supplement formulation and drug level are missing.",
            ["REL-SJW-CICLOSPORIN"],
            ambiguous=True,
            age=46,
        ),
        make_case(
            "P03",
            "pilot",
            ["Zoloft", "Ultram", "acetaminophen"],
            "New tremor with measured hyperreflexia in an acute presentation.",
            ["REL-SERTRALINE-TRAMADOL"],
            {"tremor": "present", "hyperreflexia": "present"},
            "emergent",
            age=38,
        ),
        make_case(
            "P04",
            "pilot",
            ["metformin", "amoxicillin", "lisinopril"],
            "Nonspecific nausea during illness; onset unknown.",
            ambiguous=True,
            onset=None,
            age=57,
        ),
        make_case(
            "P05",
            "pilot",
            ["atorvastatin", "fluconazole", "acetaminophen"],
            "New muscle discomfort with an antifungal change; no CK.",
            ["REL-FLUCONAZOLE-ATORVASTATIN"],
            age=59,
        ),
        make_case(
            "P06",
            "pilot",
            ["unknown herb q", "metformin", "acetaminophen"],
            "No bleeding or chest pain; symptoms cannot be attributed to an unidentified supplement.",
            ambiguous=True,
            onset=None,
            age=32,
        ),
    ]
    assert len(cases) == 40 and len(pilot) == 6
    for group in ["established", "complex", "urgent", "negative_ambiguous"]:
        assert sum(c["group"] == group for c in cases) == 10
    return {
        "version": "2026-11-09.1",
        "clinical_validation": "none",
        "pilot": pilot,
        "final": cases,
    }


if __name__ == "__main__":
    path = Path(__file__).with_name("cases.json")
    path.write_text(
        json.dumps(build(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(
        "Wrote six development pilot and forty predeclared final synthetic case definitions"
    )
