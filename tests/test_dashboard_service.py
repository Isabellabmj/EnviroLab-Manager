from datetime import datetime
from zoneinfo import ZoneInfo

from envirolab_manager.services.dashboard_service import calculate_dashboard

NOW = datetime(2026, 7, 1, 12, tzinfo=ZoneInfo("Europe/Copenhagen"))


def test_active_and_overdue_samples():
    samples = [
        {"status": "RECEIVED", "deadline": "2026-07-01T09:59:00Z"},
        {"status": "IN_PROGRESS", "deadline": "2026-07-01T10:00:00Z"},
        {"status": "RECEIVED", "deadline": "2026-07-01T11:00:00Z"},
        {"status": "COMPLETED", "deadline": "2026-06-30T10:00:00Z"},
    ]
    data = calculate_dashboard(samples, [], [], NOW)
    assert data["active"] == 3
    assert data["overdue"] == [samples[0]]


def test_analysis_counts_and_workload():
    analyses = [
        {"status": "PENDING", "assigned_to": "A", "estimated_minutes": 20},
        {"status": "IN_PROGRESS", "assigned_to": "A", "estimated_minutes": 15},
        {"status": "COMPLETED", "assigned_to": "A", "estimated_minutes": 50},
        {"status": "PENDING", "assigned_to": None, "estimated_minutes": 10},
        {"status": "PENDING", "assigned_to": "C", "estimated_minutes": 30},
    ]
    data = calculate_dashboard([], analyses, [{"id": "A"}, {"id": "B"}], NOW)
    assert data["pending"] == 3
    assert data["completed"] == 1
    assert data["minutes"] == {"A": 35, "B": 0}
