"""Données de démonstration : `python seed.py`."""
from app import create_app
from models import Categorie, Livre, Utilisateur, db

app = create_app()

with app.app_context():
    if Utilisateur.query.count() == 0:
        for nom, prenom, email, role in [
            ("Admin", "Super", "admin@isi.tn", "admin"),
            ("Biblio", "Sami", "biblio@isi.tn", "bibliothecaire"),
            ("Ben Ali", "Yasmine", "etudiant@isi.tn", "etudiant"),
        ]:
            u = Utilisateur(nom=nom, prenom=prenom, email=email, role=role)
            u.set_password("password123")
            db.session.add(u)

        info = Categorie(nom="Informatique")
        lit = Categorie(nom="Littérature")
        sci = Categorie(nom="Sciences")
        db.session.add_all([info, lit, sci])
        db.session.flush()

        db.session.add_all([
            Livre(titre="Algorithmique", auteur="T. Cormen", annee=2010, nb_exemplaires=3, nb_disponibles=3, categorie_id=info.id),
            Livre(titre="Clean Code", auteur="R. Martin", annee=2008, nb_exemplaires=2, nb_disponibles=2, categorie_id=info.id),
            Livre(titre="UML 2 pour les développeurs", auteur="P. Roques", annee=2006, nb_exemplaires=1, nb_disponibles=1, categorie_id=info.id),
            Livre(titre="Les Misérables", auteur="V. Hugo", annee=1862, nb_exemplaires=2, nb_disponibles=2, categorie_id=lit.id),
            Livre(titre="Physique générale", auteur="D. Halliday", annee=2005, nb_exemplaires=1, nb_disponibles=1, categorie_id=sci.id),
        ])
        db.session.commit()
        print("Données créées. Comptes (mot de passe : password123) :")
        print("  admin@isi.tn / biblio@isi.tn / etudiant@isi.tn")
    else:
        print("La base contient déjà des données.")
