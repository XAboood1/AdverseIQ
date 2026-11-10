from datetime import datetime

import pytest

from app.core.groq_client import AnalysisUnavailable
from app.schemas.analysis import ModelDraft
from app.services.analysis import analysis_service
from app.services.illustrations import illustration


@pytest.mark.asyncio
@pytest.mark.parametrize("strategy", ["rapid", "mechanism", "hypothesis"])
async def test_live_events_follow_actual_work_and_preserve_the_single_generation(
    strategy,
):
    events = []

    async def on_event(kind, data):
        events.append((kind, data))

    class Provider:
        calls = 0

        async def generate(self, *args):
            self.calls += 1
            assert events[-1][1]["stage"] == "analyzing"
            assert events[-1][1]["status"] == "running"
            return ModelDraft(
                hypotheses=[],
                missing_information=[],
                assessment="insufficient_evidence",
                supplementary_concerns=[],
            ), 1

    provider = Provider()
    result = await analysis_service.run(
        illustration("warfarin", strategy).request,
        on_event=on_event,
        provider=provider,
        evidence_override=[],
    )
    stages = [data for kind, data in events if kind == "stage"]
    order = [
        "normalizing",
        "safety",
        "checking_pairs",
        "retrieving",
        "analyzing",
        "verifying",
        "reporting",
    ]
    assert [event["stage"] for event in stages if event["status"] == "running"] == order
    assert [
        event["stage"] for event in stages if event["status"] == "complete"
    ] == order
    times = [datetime.fromisoformat(event["timestamp"]) for event in stages]
    assert times == sorted(times)
    assert events[-1][0] == "result"
    assert result.status == "complete" and provider.calls == 1
    assert "Checked 1 pair" in next(
        event["message"]
        for event in stages
        if event["stage"] == "checking_pairs" and event["status"] == "complete"
    )
    assert all("reasoning" not in event and "thoughts" not in event for event in stages)


@pytest.mark.asyncio
async def test_provider_failure_is_interrupted_instead_of_marked_successful():
    events = []

    async def on_event(kind, data):
        events.append((kind, data))

    class Provider:
        async def generate(self, *args):
            raise AnalysisUnavailable("provider_rate_limited", 2)

    report = await analysis_service.run(
        illustration("warfarin").request,
        on_event=on_event,
        provider=Provider(),
        evidence_override=[],
    )
    stages = [data for kind, data in events if kind == "stage"]
    assert report.status == "unavailable" and report.safety.urgency == "urgent"
    assert any(
        event["stage"] == "analyzing" and event["status"] == "error" for event in stages
    )
    assert not any(
        event["stage"] == "analyzing" and event["status"] == "complete"
        for event in stages
    )
    assert not any(event["stage"] == "verifying" for event in stages)
    assert events[-1][0] == "result"
