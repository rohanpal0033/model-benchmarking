from app.services.metrics import detection_metrics, iou_xywh


def test_iou_identical_boxes():
    assert iou_xywh([0, 0, 10, 10], [0, 0, 10, 10]) == 1.0


def test_detection_perfect_match():
    items = [{
        "item_id": "1",
        "annotations": [{"label": "ball", "bbox": [0, 0, 10, 10]}],
    }]
    result = detection_metrics(items, items)
    assert result["precision"] == 1.0
    assert result["recall"] == 1.0
    assert result["f1"] == 1.0


def test_human_overlap_excludes_missing_clips():
    a = [
        {"item_id": "1", "annotations": [{"label": "ball", "bbox": [0,0,10,10]}]},
        {"item_id": "2", "annotations": [{"label": "ball", "bbox": [0,0,10,10]}]},
    ]
    b = [
        {"item_id": "1", "annotations": [{"label": "ball", "bbox": [0,0,10,10]}]},
    ]
    result = detection_metrics(a, b, overlap_only=True)
    assert result["compared_items"] == 1
    assert result["missing_from_reference"] == 1
    assert result["f1"] == 1.0
