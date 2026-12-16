from collections import Counter
from datetime import datetime

from envirolab_manager.models.sample import AnalysisStatus, SampleStatus


def calculate_dashboard(samples, analyses, technicians, now: datetime):
    active = [s for s in samples if s["status"] != SampleStatus.COMPLETED]
    overdue = [s for s in active if datetime.fromisoformat(s["deadline"]) < now]
    counts = Counter(a["status"] for a in analyses)

    # API'et returnerer kun aktive laboranter. Medtag også dem uden opgaver.
    minutes = {user["id"]: 0 for user in technicians}
    for analysis in analyses:
        uid = analysis["assigned_to"]
        if uid in minutes and analysis["status"] != AnalysisStatus.COMPLETED:
            minutes[uid] += analysis["estimated_minutes"]

    return {
        "active": len(active),
        "pending": counts[AnalysisStatus.PENDING],
        "completed": counts[AnalysisStatus.COMPLETED],
        "overdue": overdue,
        "minutes": minutes,
    }
