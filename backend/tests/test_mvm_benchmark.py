import json
from pathlib import Path
from app.services.mvm_benchmark import load_json_bytes, match


def test_load_json_handles_cp1252_byte():
    raw = '{"label":"copyright ©"}'.encode("cp1252")
    data = load_json_bytes(raw, "legacy.json")
    assert data["label"] == "copyright ©"


def test_match_only_compares_same_frames():
    pred = [
        {"frame": 1, "cx": 10, "cy": 10},
        {"frame": 2, "cx": 20, "cy": 20},
    ]
    ref = [
        {"frame": 1, "cx": 11, "cy": 10},
        {"frame": 2, "cx": 50, "cy": 50},
    ]
    matches = match(pred, ref, 2)
    assert len(matches) == 1
    assert matches[0][1:] == (0, 0)
