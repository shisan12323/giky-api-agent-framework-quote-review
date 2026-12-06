# Review saved Giky API catalog rates in Microsoft Agent Framework

This model-free workflow helps a media producer record a deliberate base-rate decision before handing work to a separate generation system. It takes an existing public [Giky API](https://gikyapi.com/) catalog snapshot and an exact model, operation, resolution, duration and condition. It also needs an output count to calculate the billed units for the selected base rate.

The native workflow calculates the base amount using exact decimal arithmetic. It presents the input-image fee schedule separately. The quote digest identifies the presented rate and units. The framework pauses at `request_info` until a human returns a decision for that quote. The caller's application remains responsible for authenticating the reviewer.

## Verify without a model

Use Python 3.11 or later. In a virtual environment, install the pinned package and run:

    python -m pip install -r requirements.txt
    python verify.py

The test fixture offers two variants with the same resolution and duration, and different audio settings. The specified variant quotes a synthetic 0.120001 USD per second and 10 billed units, for a base amount of 1.200010 USD. The test verifies that no final quote is emitted while the review is pending, then makes separate approve, decline and stale-decision runs.

## Use in an application

Build `review_saved_quote` for each review. Run it with the saved catalog and rate selection as `ReviewInput`. Display the pending event's quote in a private review interface and bind your authorized decision to its quote ID. Resume with `run(responses={request.request_id: Decision(...)})`. The example emits an approval for planning only.

The workflow uses no Giky API key or provider and sends no API requests. The estimate covers the selected base rate. See [Giky API documentation](https://gikyapi.com/docs/) for current catalog access, authenticated operations and pricing applicable to actual media requests.
