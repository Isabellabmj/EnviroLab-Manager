import firebase_admin
from dotenv import load_dotenv
from firebase_admin import firestore
from google.cloud.firestore import Client

# Indlæser miljøvariabler fra .env
load_dotenv()


def get_database() -> Client:
    # Initialiserer Firebase, hvis det ikke allerede er initialiseret
    try:
        firebase_admin.get_app()
    except ValueError:
        firebase_admin.initialize_app()

    # Afviser en forbindelse til et andet Firebase-projekt
    db = firestore.client()
    if db.project != "envirolab-manager":
        raise RuntimeError("Forkert Firebase-projekt. Forventede envirolab-manager.")
    return db
