from flask import Blueprint, request
from google.api_core.exceptions import Conflict, GoogleAPICallError, NotFound
from pydantic import ValidationError
from pydantic_core import to_jsonable_python

from envirolab_manager.schemas.sample_schema import (
    AnalysisUpdate,
    SampleCreate,
    SampleFilter,
    SampleUpdate,
)
from envirolab_manager.services.sample_service import InvalidAssignment, SampleService


def create_sample_blueprint(service: SampleService) -> Blueprint:
    blueprint = Blueprint("samples", __name__, url_prefix="/api")

    @blueprint.post("/samples")
    def create_sample():
        data = SampleCreate.model_validate(request.get_json())
        return to_jsonable_python(service.create_sample(data)), 201

    @blueprint.get("/samples")
    def get_samples():
        filters = SampleFilter.model_validate(request.args.to_dict())
        return to_jsonable_python(service.get_samples(filters)), 200

    @blueprint.patch("/samples/<number>")
    def update_sample(number: str):
        service.update_sample(number, SampleUpdate.model_validate(request.get_json()))
        return "", 204

    @blueprint.get("/analyses")
    def get_analyses():
        return to_jsonable_python(service.get_analyses()), 200

    @blueprint.patch("/analyses/<analysis_id>")
    def update_analysis(analysis_id: str):
        service.update_analysis(
            analysis_id, AnalysisUpdate.model_validate(request.get_json())
        )
        return "", 204

    # Returnerer kun felt og fejlbesked, aldrig rå input eller databasefejl
    @blueprint.errorhandler(ValidationError)
    def invalid_data(error):
        return {
            "errors": [
                {"field": item["loc"], "message": item["msg"]}
                for item in error.errors()
            ]
        }, 400

    @blueprint.errorhandler(InvalidAssignment)
    def invalid_assignment(error):
        return {"error": str(error)}, 400

    @blueprint.errorhandler(GoogleAPICallError)
    def database_error(error):
        if isinstance(error, NotFound):
            return {"error": "Prøven eller opgaven findes ikke"}, 404
        if isinstance(error, Conflict):
            return {"error": "Dokumentet findes allerede"}, 409
        return {"error": "Databasen er utilgængelig"}, 503

    return blueprint
