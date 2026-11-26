from flask import Flask


def create_app() -> Flask:
    # Opretter Flask-applikationen
    app = Flask(__name__)

    # Endpoint til at kontrollere, at API'en kører
    @app.get("/health")
    def health():
        return {"status": "ok"}, 200

    return app