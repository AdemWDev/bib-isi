"""Modèles de données (SQLAlchemy) de l'application de bibliothèque."""
from datetime import date

from flask_login import UserMixin
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import check_password_hash, generate_password_hash

db = SQLAlchemy()

ROLES = ("etudiant", "bibliothecaire", "admin")


class Utilisateur(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nom = db.Column(db.String(80), nullable=False)
    prenom = db.Column(db.String(80), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    mot_de_passe_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="etudiant")
    actif = db.Column(db.Boolean, nullable=False, default=True)

    emprunts = db.relationship("Emprunt", back_populates="utilisateur")
    reservations = db.relationship("Reservation", back_populates="utilisateur")

    def set_password(self, mot_de_passe):
        self.mot_de_passe_hash = generate_password_hash(mot_de_passe)

    def verifier_mot_de_passe(self, mot_de_passe):
        return check_password_hash(self.mot_de_passe_hash, mot_de_passe)

    @property
    def is_active(self):  # utilisé par Flask-Login
        return self.actif

    @property
    def nom_complet(self):
        return f"{self.prenom} {self.nom}"

    def emprunts_en_cours(self):
        return [e for e in self.emprunts if e.date_retour_effective is None]

    def a_retard(self):
        return any(e.est_en_retard() for e in self.emprunts_en_cours())


class Categorie(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nom = db.Column(db.String(80), unique=True, nullable=False)
    livres = db.relationship("Livre", back_populates="categorie")


class Livre(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    titre = db.Column(db.String(200), nullable=False)
    auteur = db.Column(db.String(120), nullable=False)
    isbn = db.Column(db.String(20))
    annee = db.Column(db.Integer)
    nb_exemplaires = db.Column(db.Integer, nullable=False, default=1)
    nb_disponibles = db.Column(db.Integer, nullable=False, default=1)
    categorie_id = db.Column(db.Integer, db.ForeignKey("categorie.id"))

    categorie = db.relationship("Categorie", back_populates="livres")
    emprunts = db.relationship("Emprunt", back_populates="livre")
    reservations = db.relationship("Reservation", back_populates="livre")

    def est_disponible(self):
        return self.nb_disponibles > 0


class Emprunt(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    date_emprunt = db.Column(db.Date, nullable=False, default=date.today)
    date_retour_prevue = db.Column(db.Date, nullable=False)
    date_retour_effective = db.Column(db.Date)
    utilisateur_id = db.Column(db.Integer, db.ForeignKey("utilisateur.id"), nullable=False)
    livre_id = db.Column(db.Integer, db.ForeignKey("livre.id"), nullable=False)

    utilisateur = db.relationship("Utilisateur", back_populates="emprunts")
    livre = db.relationship("Livre", back_populates="emprunts")

    def est_en_retard(self):
        return self.date_retour_effective is None and date.today() > self.date_retour_prevue

    def enregistrer_retour(self):
        self.date_retour_effective = date.today()
        self.livre.nb_disponibles += 1


class Reservation(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    date_reservation = db.Column(db.Date, nullable=False, default=date.today)
    statut = db.Column(db.String(20), nullable=False, default="en_attente")  # en_attente | traitee
    utilisateur_id = db.Column(db.Integer, db.ForeignKey("utilisateur.id"), nullable=False)
    livre_id = db.Column(db.Integer, db.ForeignKey("livre.id"), nullable=False)

    utilisateur = db.relationship("Utilisateur", back_populates="reservations")
    livre = db.relationship("Livre", back_populates="reservations")
