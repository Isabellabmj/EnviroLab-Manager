import firebase_admin
from firebase_admin import firestore
from dotenv import load_dotenv
from google.cloud.firestore import Client

# Indlæser miljøvariabler fra .env
load_dotenv()


def get_database() -> Client:
    # Initialiserer Firebase, hvis det ikke allerede er initialiseret
    try:
        firebase_admin.get_app()
    except ValueError:
        firebase_admin.initialize_app()

    # Returnerer forbindelsen til Firestore
    return firestore.client()