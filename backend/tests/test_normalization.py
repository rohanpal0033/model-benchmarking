from app.services.normalization import normalize_json


def test_normalize_canonical():
    data = {
        "items": [{
            "item_id": "frame_1",
            "annotations": [{
                "label": "ball",
                "bbox": [1, 2, 3, 4],
            }],
        }]
    }
    result = normalize_json(data)
    assert result[0]["item_id"] == "frame_1"
    assert result[0]["annotations"][0]["bbox"] == [1.0, 2.0, 3.0, 4.0]
