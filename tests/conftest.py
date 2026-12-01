import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from app import create_app  # noqa: E402
from models import Livre, Utilisateur, db  # noqa: E402


@pytest.fixture
def app():
    app = create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": "sqlite://",
                      "WTF_CSRF_ENABLED": False})
    with app.app_context():
        for nom, email, role in [("Etu", "etu@test.tn", "etudiant"),
                                 ("Bib", "bib@test.tn", "bibliothecaire"),
                                 ("Adm", "adm@test.tn", "admin")]:
            u = Utilisateur(nom=nom, prenom="Test", email=email, role=role)
            u.set_password("password123")
            db.session.add(u)
        db.session.add(Livre(titre="Livre A", auteur="Auteur", nb_exemplaires=1, nb_disponibles=1))
        db.session.commit()
    return app


@pytest.fixture
def client(app):
    return app.test_client()


def se_connecter(client, email):
    return client.post("/connexion", data={"email": email, "mot_de_passe": "password123"},
                       follow_redirects=True)
