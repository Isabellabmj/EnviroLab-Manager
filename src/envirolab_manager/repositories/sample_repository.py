from dataclasses import asdict

from google.cloud.firestore import Client

from envirolab_manager.models.sample import Analysis, Sample


class SampleRepository:
    def __init__(self, db: Client):
        self.db = db
        self.samples = db.collection("samples")
        self.analyses = db.collection("sampleAnalyses")

    def new_sample_number(self) -> str:
        # Firestore genererer et dokument-ID lokalt uden at skrive til databasen
        return self.samples.document().id

    def create(self, sample: Sample, analyses: list[Analysis]) -> None:
        # Opretter prøven og alle opgaver samlet uden at overskrive eksisterende data
        batch = self.db.batch()
        batch.create(self.samples.document(sample.sample_number), asdict(sample))
        for analysis in analyses:
            batch.create(self.analyses.document(analysis.id), asdict(analysis))
        batch.commit()

    def get_samples(self) -> list[Sample]:
        return [Sample(**doc.to_dict()) for doc in self.samples.stream()]

    def get_analyses(self) -> list[Analysis]:
        return [Analysis(**doc.to_dict()) for doc in self.analyses.stream()]

    def update_sample(self, number: str, changes: dict) -> None:
        self.samples.document(number).update(changes)

    def update_analysis(self, analysis_id: str, changes: dict) -> None:
        self.analyses.document(analysis_id).update(changes)
