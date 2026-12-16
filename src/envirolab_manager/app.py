from firebase_admin import auth
from firebase_admin.exceptions import FirebaseError
from flask import Flask, g, render_template, request, send_from_directory
from google.api_core.exceptions import GoogleAPICallError

from envirolab_manager.config.firebase_config import get_database
from envirolab_manager.repositories.sample_repository import SampleRepository
from envirolab_manager.repositories.user_repository import UserRepository
from envirolab_manager.routes.sample_routes import create_sample_blueprint
from envirolab_manager.routes.user_routes import create_user_blueprint
from envirolab_manager.services.sample_service import SampleService
from envirolab_manager.services.user_service import UserService


def create_app() -> Flask:
    # Opretter Flask-applikationen
    app = Flask(__name__)

    # Opretter og forbinder afhængighederne til brugerruterne
    db = get_database()
    user_repository = UserRepository(db)
    user_service = UserService(user_repository)
    app.register_blueprint(create_user_blueprint(user_service))

    sample_service = SampleService(SampleRepository(db), user_service)
    app.register_blueprint(create_sample_blueprint(sample_service))

    @app.before_request
    def require_admin():
        # Kontrollér både token og aktuelle rettigheder ved hvert API-kald.
        if not request.path.startswith("/api/"):
            return None
        parts = request.headers.get("Authorization", "").split()
        if len(parts) != 2 or parts[0].lower() != "bearer":
            return {"error": "Login påkrævet"}, 401
        try:
            claims = auth.verify_id_token(parts[1], check_revoked=True)
            g.admin_name = user_service.get_admin_name(claims["uid"])
        except auth.CertificateFetchError:
            return {"error": "Login kunne ikke kontrolleres"}, 503
        except (
            ValueError,
            auth.InvalidIdTokenError,
            auth.UserDisabledError,
            auth.UserNotFoundError,
        ):
            return {"error": "Ugyldigt eller udløbet login"}, 401
        except (FirebaseError, GoogleAPICallError):
            return {"error": "Adgang kunne ikke kontrolleres"}, 503
        if not g.admin_name:
            return {"error": "Adgang kræver en aktiv administrator"}, 403
        return None

    @app.get("/openapi.json")
    def openapi():
        return send_from_directory(app.root_path, "openapi.json")

    @app.get("/docs")
    def docs():
        return render_template("docs.html")

    # Endpoint til at kontrollere, at API'en kører
    @app.get("/health")
    def health():
        return {"status": "ok"}, 200

    return app
