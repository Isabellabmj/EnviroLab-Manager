from flask import Blueprint, g, jsonify

from envirolab_manager.schemas.user_schema import UserResponse
from envirolab_manager.services.user_service import UserService


def create_user_blueprint(service: UserService) -> Blueprint:
    # Opretter et Blueprint til brugerrelaterede endpoints
    blueprint = Blueprint("users", __name__, url_prefix="/api/users")

    @blueprint.get("/me")
    def current_user():
        return {"name": g.admin_name}, 200

    @blueprint.get("")
    def get_all_users():
        # Henter alle brugere gennem service-laget
        users = service.get_all_users()

        # Konverterer domænemodeller til JSON-kompatible DTO'er
        response = [
            UserResponse.model_validate(user).model_dump(mode="json")
            for user in users
        ]

        return jsonify(response), 200

    @blueprint.get("/lab-technicians")
    def get_active_lab_technicians():
        # Henter kun aktive laboranter
        users = service.get_active_lab_technicians()

        response = [
            UserResponse.model_validate(user).model_dump(mode="json")
            for user in users
        ]

        return jsonify(response), 200

    return blueprint
