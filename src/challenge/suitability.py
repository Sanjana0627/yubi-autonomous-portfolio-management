"""Client-specific asset eligibility; sales may unwind restricted holdings."""
from .models import Asset, ClientPolicy


def suitability_errors(policy: ClientPolicy, asset: Asset, quantity: int) -> tuple[str, ...]:
    if quantity <= 0:
        return ()
    errors = []
    if asset.symbol not in policy.allowed_assets:
        errors.append('restricted_asset')
    if asset.risk > policy.max_asset_risk:
        errors.append('unsuitable_risk')
    return tuple(errors)
