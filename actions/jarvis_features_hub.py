import importlib

FEATURE_MAP = {
    "cricket": "features.live_cricket_scores",
    "crypto": "features.crypto_live_price",
    "stocks": "features.check_current_stock_prices",
    "market": "features.market_analysis",
    "speed_test": "features.internet_speed_test",
    "flowstate": "features.flowstate",
    "iss": "features.tracks_international_space_station",
}

def run_feature(feature: str = "", **kwargs):
    key = (feature or "").strip().lower()
    mod_name = FEATURE_MAP.get(key)
    if not mod_name:
        return f"Unknown feature: {feature}. Available: {list(FEATURE_MAP.keys())}"
    mod = importlib.import_module(mod_name)
    return mod.execute(**kwargs)

TOOL = {
    "name": "jarvis_features_hub",
    "description": "Run Jarvis utility features: cricket, crypto, stocks, market, speed_test, flowstate, iss.",
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "feature": {"type": "STRING", "description": "cricket, crypto, stocks, market, speed_test, flowstate, or iss"},
            "query": {"type": "STRING", "description": "Optional symbol, team, or mode"},
        },
    },

}


def control_feature(parameters, player=None):
    p = dict(parameters)
    feature = p.pop("feature", "")
    query = p.pop("query", "")
    field = {"crypto":"coin_id", "stocks":"symbol", "market":"query", "cricket":"query"}.get(feature, "query")
    if query: p.setdefault(field, query)
    result = run_feature(feature, **p)
    if player and isinstance(result, dict):
        player.show_content(str(result.get("title") or feature), str(result.get("summary") or result.get("error") or result))
    return result

TOOL["handler"] = control_feature
