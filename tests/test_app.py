from datetime import date, timedelta

from conftest import se_connecter
from models import Emprunt, Livre, Utilisateur, db


# ---- tests unitaires (modèles) ------------------------------------------------
def test_mot_de_passe_hache(app):
    with app.app_context():
        u = Utilisateur.query.filter_by(email="etu@test.tn").first()
        assert u.mot_de_passe_hash != "password123"
        assert u.verifier_mot_de_passe("password123")
        assert not u.verifier_mot_de_passe("faux")


def test_emprunt_en_retard(app):
    with app.app_context():
        u = Utilisateur.query.filter_by(email="etu@test.tn").first()
        livre = Livre.query.first()
        e = Emprunt(utilisateur=u, livre=livre, date_retour_prevue=date.today() - timedelta(days=1))
        db.session.add(e)
        db.session.commit()
        assert e.est_en_retard()
        assert u.a_retard()


# ---- tests d'intégration (routes) --------------------------------------------
def test_catalogue_public(client):
    r = client.get("/")
    assert r.status_code == 200
    assert b"Livre A" in r.data


def test_recherche(client):
    assert b"Livre A" in client.get("/?q=livre").data
    assert b"Livre A" not in client.get("/?q=introuvable").data


def test_inscription_et_connexion(client):
    client.post("/inscription", data={"nom": "N", "prenom": "P", "email": "n@test.tn",
                                      "mot_de_passe": "motdepasse1"})
    r = se_connecter(client, "n@test.tn")
    assert "N".encode() in r.data


def test_acces_refuse_a_un_etudiant(client):
    se_connecter(client, "etu@test.tn")
    assert client.get("/biblio/emprunts").status_code == 403
    assert client.get("/admin/utilisateurs").status_code == 403


def test_page_protegee_redirige(client):
    r = client.get("/mes-emprunts")
    assert r.status_code == 302 and "/connexion" in r.headers["Location"]


def test_cycle_emprunt_retour(client, app):
    se_connecter(client, "bib@test.tn")
    client.post("/biblio/emprunts", data={"email": "etu@test.tn", "livre_id": 1})
    with app.app_context():
        assert db.session.get(Livre, 1).nb_disponibles == 0
        assert Emprunt.query.count() == 1
    client.post("/biblio/emprunts/1/retour")
    with app.app_context():
        assert db.session.get(Livre, 1).nb_disponibles == 1


def test_emprunt_refuse_si_indisponible(client, app):
    se_connecter(client, "bib@test.tn")
    client.post("/biblio/emprunts", data={"email": "etu@test.tn", "livre_id": 1})
    r = client.post("/biblio/emprunts", data={"email": "bib@test.tn", "livre_id": 1},
                    follow_redirects=True)
    assert "Aucun exemplaire disponible".encode() in r.data
    with app.app_context():
        assert Emprunt.query.count() == 1


def test_emprunt_refuse_si_retard(client, app):
    with app.app_context():
        u = Utilisateur.query.filter_by(email="etu@test.tn").first()
        autre = Livre(titre="Livre B", auteur="X", nb_exemplaires=1, nb_disponibles=0)
        db.session.add(autre)
        db.session.add(Emprunt(utilisateur=u, livre=autre,
                               date_retour_prevue=date.today() - timedelta(days=3)))
        db.session.commit()
    se_connecter(client, "bib@test.tn")
    r = client.post("/biblio/emprunts", data={"email": "etu@test.tn", "livre_id": 1},
                    follow_redirects=True)
    assert "retard".encode() in r.data


def test_limite_emprunts(client, app):
    with app.app_context():
        for i in range(3):
            db.session.add(Livre(titre=f"L{i}", auteur="X", nb_exemplaires=1, nb_disponibles=1))
        db.session.commit()
    se_connecter(client, "bib@test.tn")
    for livre_id in (2, 3, 4):
        client.post("/biblio/emprunts", data={"email": "etu@test.tn", "livre_id": livre_id})
    r = client.post("/biblio/emprunts", data={"email": "etu@test.tn", "livre_id": 1},
                    follow_redirects=True)
    assert "Limite".encode() in r.data


def test_reservation_livre_indisponible(client, app):
    with app.app_context():
        db.session.get(Livre, 1).nb_disponibles = 0
        db.session.commit()
    se_connecter(client, "etu@test.tn")
    r = client.post("/reserver/1", follow_redirects=True)
    assert "Réservation enregistrée".encode() in r.data
