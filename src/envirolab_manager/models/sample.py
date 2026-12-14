from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum


class SampleStatus(StrEnum):
    RECEIVED = "RECEIVED"
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"


class AnalysisStatus(StrEnum):
    PENDING = "PENDING"
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"


@dataclass
class Sample:
    sample_number: str
    sample_type: str
    analysis_methods: list[str]
    deadline: datetime
    status: SampleStatus = SampleStatus.RECEIVED


@dataclass
class Analysis:
    id: str
    sample_number: str
    method: str
    estimated_minutes: int
    assigned_to: str | None = None
    status: AnalysisStatus = AnalysisStatus.PENDING
