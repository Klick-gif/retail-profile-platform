from fastapi.testclient import TestClient

import demo


def test_demo_is_isolated_and_repeatable(tmp_path, monkeypatch):
    monkeypatch.setattr(demo, "ROOT", tmp_path)
    data = tmp_path / "data"
    data.mkdir()
    original = data / "member_system.csv"
    original.write_text("untouched")
    for _ in range(2):
        with TestClient(demo.demo_app()) as client:
            assert client.get("/api/health").json()["users"] == 120
            campaign, = client.get("/api/marketing/campaigns").json()
            assert min(campaign["group_counts"].values()) > 0
            url = "/api/analysis/" + campaign["id"]
            assert client.get(url + "?mode=simulated").json()["event_count"] > 0
            assert client.get(url + "?mode=real").json()["event_count"] == 0
    assert original.read_text() == "untouched"
