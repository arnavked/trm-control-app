"""Saves one real backend answer for the dashboard tests.

It shows every kind of module: ok, drift, dead, and off because it is hot.
Run it again if the backend's answer changes on purpose:

    python tests/record_dashboard_state.py
"""

import json
from pathlib import Path

from fastapi.testclient import TestClient

from backend.main import app

FILE = Path(__file__).parent.parent / "dashboard" / "tests" / "state.json"

STEPS = [
    ("reset", None),
    ("steer", {"angle_deg": 30, "mode": "rx"}),
    ("modules/1", {"phase_error_deg": 60}),
    ("modules/6", {"phase_error_deg": 60}),
    ("modules/4", {"dead": True}),
    ("modules/11", {"dead": True}),
    ("calibrate", None),
    ("modules/8", {"temp_c": 90}),
]


def demo_state():
    client = TestClient(app)
    for path, body in STEPS:
        response = client.post(f"/api/{path}", json=body)
        assert response.status_code == 200, response.text
    return response.json()


if __name__ == "__main__":
    FILE.write_text(json.dumps(demo_state()) + "\n", encoding="utf-8")
    print(f"Saved {FILE}")
