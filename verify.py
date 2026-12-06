import asyncio
from importlib.metadata import version

from agent_framework import WorkflowRunState
from quote_review import Decision, ReviewInput, review_saved_quote


async def verify():
    selection = ReviewInput(
        catalog={"currency": "USD", "models": [{"slug": "synthetic-model", "prices": [
            {"operation": "text-to-video", "resolution": "720p", "duration": 5,
             "amount": "0.120001", "unit": "second", "when": {"generate_audio": False},
             "inputImageFee": {"amount": "0.01", "free": 1}},
            {"operation": "text-to-video", "resolution": "720p", "duration": 5,
             "amount": "0.200000", "unit": "second", "when": {"generate_audio": True}},
        ]}]},
        slug="synthetic-model", operation="text-to-video", resolution="720p",
        duration=5, output_count=2, when={"generate_audio": False},
    )
    for expected in ("approved_for_planning", "declined", "stale_decision"):
        workflow = review_saved_quote.build()
        pending = await workflow.run(selection)
        assert pending.get_final_state() == WorkflowRunState.IDLE_WITH_PENDING_REQUESTS
        assert pending.get_outputs() == []
        [request] = pending.get_request_info_events()
        quote = request.data
        assert quote["base_amount"] == "1.200010"
        assert quote["unit"] == "second" and quote["units"] == 10
        assert quote["input_image_fee_schedule"] == {"amount": "0.01", "free": 1}
        decision = Decision(
            quote_id=quote["quote_id"] if expected != "stale_decision" else "stale-synthetic-quote",
            decision="decline" if expected == "declined" else "approve",
        )
        completed = await workflow.run(responses={request.request_id: decision})
        [output] = completed.get_outputs()
        assert output["status"] == expected
        if expected == "approved_for_planning":
            assert output["quote"] == quote
        else:
            assert "quote" not in output
    print(f"Agent Framework {version('agent-framework-core')} proved pending review, approve, decline, and stale quote in isolation.")


if __name__ == "__main__":
    asyncio.run(verify())
