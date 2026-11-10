"""Qualitative hypothesis tree built only after evidence verification."""


class TreeBuilder:
    def build(self, hypotheses):
        nodes = [
            {
                "id": "patient-root",
                "type": "patientNode",
                "data": {"label": "Synthetic case"},
                "position": {"x": 0, "y": 0},
            }
        ]
        edges = []
        colors = {
            "documented": "#34d399",
            "indirect": "#fbbf24",
            "insufficient_support": "#94a3b8",
            "unverified": "#fb7185",
        }
        for index, hypothesis in enumerate(hypotheses):
            x = (index - (len(hypotheses) - 1) / 2) * 300
            nodes.append(
                {
                    "id": hypothesis.id,
                    "type": "hypothesisNode",
                    "data": {
                        "label": hypothesis.description,
                        "support": hypothesis.support,
                        "color": colors[hypothesis.support],
                        "status": hypothesis.support,
                    },
                    "position": {"x": x, "y": 160},
                }
            )
            edges.append(
                {
                    "id": f"root-{hypothesis.id}",
                    "source": "patient-root",
                    "target": hypothesis.id,
                }
            )
            for step, claim in enumerate(hypothesis.claims):
                nodes.append(
                    {
                        "id": claim.id,
                        "type": "mechanismNode",
                        "data": {
                            "label": claim.text,
                            "support": claim.support,
                            "evidence_ids": claim.evidence_ids,
                            "color": colors[claim.support],
                        },
                        "position": {"x": x, "y": 420 + step * 260},
                    }
                )
                edges.append(
                    {
                        "id": f"edge-{claim.id}",
                        "source": hypothesis.id
                        if step == 0
                        else hypothesis.claims[step - 1].id,
                        "target": claim.id,
                    }
                )
        return {"nodes": nodes if hypotheses else [], "edges": edges}


tree_builder = TreeBuilder()
