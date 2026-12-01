"""Point d'entrée : `flask --app wsgi run` ou `gunicorn wsgi:app`."""
from app import create_app

app = create_app()
