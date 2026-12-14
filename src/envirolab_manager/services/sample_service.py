from dataclasses import asdict
from datetime import UTC, datetime
from uuid import uuid4

from envirolab_manager.models.sample import Analysis, AnalysisStatus, Sample
from envirolab_manager.repositories.sample_repository import SampleRepository
from envirolab_manager.schemas.sample_schema import (
    AnalysisUpdate,
    SampleCreate,
    SampleFilter,
    SampleUpdate,
)
from envirolab_manager.services.user_service import UserService


class InvalidAssignment(ValueError):
    pass


class SampleService:
    def __init__(self, repository: SampleRepository, users: UserService):
        self.repository = repository
        self.users = users

    def create_sample(self, data: SampleCreate) -> Sample:
        number = self.repository.new_sample_number()
        sample = Sample(
            number, data.sample_type, [a.method for a in data.analyses], data.deadline
        )
        analyses = [
            Analysis(uuid4().hex, number, item.method, item.estimated_minutes)
            for item in data.analyses
        ]
        self.repository.create(sample, analyses)
        return sample

    def get_samples(self, filters: SampleFilter) -> list[Sample]:
        return [
            sample
            for sample in self.repository.get_samples()
            if (not filters.status or sample.status == filters.status)
            and (not filters.sample_type or sample.sample_type == filters.sample_type)
            and (not filters.method or filters.method in sample.analysis_methods)
        ]

    def update_sample(self, number: str, data: SampleUpdate) -> None:
        self.repository.update_sample(number, data.model_dump(exclude_unset=True))

    def get_analyses(self) -> list[dict]:
        # Henter opgaverne først, så nye prøver ikke mangler i opslaget
        analyses = self.repository.get_analyses()
        deadlines = {s.sample_number: s.deadline for s in self.repository.get_samples()}
        now = datetime.now(UTC)
        tasks = []
        for analysis in analyses:
            deadline = deadlines[analysis.sample_number]
            buffer = (deadline - now).total_seconds() / 60 - analysis.estimated_minutes
            tasks.append(
                {**asdict(analysis), "deadline": deadline, "buffer_minutes": buffer}
            )

        # Mindste tidsbuffer først, afsluttede opgaver sidst
        return sorted(
            tasks,
            key=lambda task: (
                task["status"] == AnalysisStatus.COMPLETED,
                task["buffer_minutes"],
            ),
        )

    def update_analysis(self, analysis_id: str, data: AnalysisUpdate) -> None:
        if data.assigned_to is not None:
            technicians = self.users.get_active_lab_technicians()
            if not any(user.id == data.assigned_to for user in technicians):
                raise InvalidAssignment("Vælg en aktiv laborant")
        self.repository.update_analysis(
            analysis_id, data.model_dump(exclude_unset=True)
        )
