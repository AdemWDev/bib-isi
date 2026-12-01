"""Fabrique de l'application Flask."""
import os

from flask import Flask
from flask_login import LoginManager
from flask_wtf import CSRFProtect

from models import Utilisateur, db

login_manager = LoginManager()
csrf = CSRFProtect()


@login_manager.user_loader
def charger_utilisateur(user_id):
    return db.session.get(Utilisateur, int(user_id))


def create_app(config=None):
    app = Flask(__name__)
    uri = os.environ.get("DATABASE_URL", "sqlite:///biblio.db")
    if uri.startswith("postgres://"):  # format fourni par certains hébergeurs
        uri = uri.replace("postgres://", "postgresql://", 1)
    app.config.update(
        SECRET_KEY=os.environ.get("SECRET_KEY", "dev-change-me"),
        SQLALCHEMY_DATABASE_URI=uri,
        DUREE_PRET=15,   # jours
        MAX_EMPRUNTS=3,  # emprunts simultanés
    )
    if config:
        app.config.update(config)

    db.init_app(app)
    csrf.init_app(app)
    login_manager.init_app(app)
    login_manager.login_view = "main.connexion"
    login_manager.login_message = "Connectez-vous pour accéder à cette page."

    from routes import bp
    app.register_blueprint(bp)

    with app.app_context():
        db.create_all()
    return app
