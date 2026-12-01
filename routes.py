"""Contrôleurs (routes) de l'application."""
from datetime import date, timedelta
from functools import wraps

from flask import (Blueprint, abort, current_app, flash, redirect,
                   render_template, request, url_for)
from flask_login import current_user, login_required, login_user, logout_user
from sqlalchemy import func

from models import ROLES, Categorie, Emprunt, Livre, Reservation, Utilisateur, db

bp = Blueprint("main", __name__)


# ---------------------------------------------------------------- utilitaires
def role_required(*roles):
    """Restreint l'accès à certains rôles (contrôle d'accès par rôle)."""
    def decorateur(vue):
        @wraps(vue)
        @login_required
        def enveloppe(*args, **kwargs):
            if current_user.role not in roles:
                abort(403)
            return vue(*args, **kwargs)
        return enveloppe
    return decorateur


def creer_emprunt(utilisateur, livre):
    """Applique les règles de gestion. Retourne (ok, message)."""
    if not utilisateur.actif:
        return False, "Ce compte est désactivé."
    if not livre.est_disponible():
        return False, "Aucun exemplaire disponible."
    if utilisateur.a_retard():
        return False, "L'adhérent a un retard en cours."
    if len(utilisateur.emprunts_en_cours()) >= current_app.config["MAX_EMPRUNTS"]:
        return False, "Limite d'emprunts simultanés atteinte."
    retour = date.today() + timedelta(days=current_app.config["DUREE_PRET"])
    db.session.add(Emprunt(utilisateur=utilisateur, livre=livre, date_retour_prevue=retour))
    livre.nb_disponibles -= 1
    db.session.commit()
    return True, f"Emprunt enregistré. Retour prévu le {retour.strftime('%d/%m/%Y')}."


# ------------------------------------------------------------------ catalogue
@bp.route("/")
def catalogue():
    q = request.args.get("q", "").strip()
    cat_id = request.args.get("categorie", type=int)
    requete = Livre.query
    if q:
        motif = f"%{q}%"
        requete = requete.filter(Livre.titre.ilike(motif) | Livre.auteur.ilike(motif))
    if cat_id:
        requete = requete.filter_by(categorie_id=cat_id)
    livres = requete.order_by(Livre.titre).all()
    return render_template("catalogue.html", livres=livres, q=q, cat_id=cat_id,
                           categories=Categorie.query.order_by(Categorie.nom).all())


@bp.route("/livre/<int:livre_id>")
def fiche_livre(livre_id):
    livre = db.get_or_404(Livre, livre_id)
    deja_reserve = current_user.is_authenticated and Reservation.query.filter_by(
        utilisateur_id=current_user.id, livre_id=livre.id, statut="en_attente").first()
    return render_template("livre.html", livre=livre, deja_reserve=deja_reserve)


# ------------------------------------------------------------ authentification
@bp.route("/inscription", methods=["GET", "POST"])
def inscription():
    if request.method == "POST":
        nom = request.form["nom"].strip()
        prenom = request.form["prenom"].strip()
        email = request.form["email"].strip().lower()
        mdp = request.form["mot_de_passe"]
        if not (nom and prenom and email):
            flash("Tous les champs sont obligatoires.", "danger")
        elif len(mdp) < 8:
            flash("Le mot de passe doit contenir au moins 8 caractères.", "danger")
        elif Utilisateur.query.filter_by(email=email).first():
            flash("Cette adresse e-mail est déjà utilisée.", "danger")
        else:
            u = Utilisateur(nom=nom, prenom=prenom, email=email, role="etudiant")
            u.set_password(mdp)
            db.session.add(u)
            db.session.commit()
            flash("Compte créé. Vous pouvez vous connecter.", "success")
            return redirect(url_for("main.connexion"))
    return render_template("inscription.html")


@bp.route("/connexion", methods=["GET", "POST"])
def connexion():
    if request.method == "POST":
        email = request.form["email"].strip().lower()
        u = Utilisateur.query.filter_by(email=email).first()
        if u and u.actif and u.verifier_mot_de_passe(request.form["mot_de_passe"]):
            login_user(u)
            suivant = request.args.get("next", "")
            # on n'accepte que les redirections internes
            if suivant.startswith("/") and not suivant.startswith("//"):
                return redirect(suivant)
            return redirect(url_for("main.catalogue"))
        flash("E-mail ou mot de passe incorrect.", "danger")
    return render_template("connexion.html")


@bp.route("/deconnexion", methods=["POST"])
@login_required
def deconnexion():
    logout_user()
    return redirect(url_for("main.catalogue"))


# ------------------------------------------------------------------- étudiant
@bp.route("/mes-emprunts")
@login_required
def mes_emprunts():
    emprunts = sorted(current_user.emprunts, key=lambda e: e.date_emprunt, reverse=True)
    reservations = [r for r in current_user.reservations if r.statut == "en_attente"]
    return render_template("mes_emprunts.html", emprunts=emprunts, reservations=reservations)


@bp.route("/reserver/<int:livre_id>", methods=["POST"])
@role_required("etudiant")
def reserver(livre_id):
    livre = db.get_or_404(Livre, livre_id)
    if livre.est_disponible():
        flash("Ce livre est disponible : demandez-le au comptoir.", "info")
    elif Reservation.query.filter_by(utilisateur_id=current_user.id, livre_id=livre.id,
                                     statut="en_attente").first():
        flash("Vous avez déjà réservé ce livre.", "info")
    else:
        db.session.add(Reservation(utilisateur_id=current_user.id, livre_id=livre.id))
        db.session.commit()
        flash("Réservation enregistrée.", "success")
    return redirect(url_for("main.fiche_livre", livre_id=livre.id))


# -------------------------------------------------------------- bibliothécaire
def _lire_formulaire_livre(livre):
    titre = request.form.get("titre", "").strip()
    auteur = request.form.get("auteur", "").strip()

    if not titre or not auteur:
        return "Le titre et l'auteur sont obligatoires."

    try:
        nb = int(request.form.get("nb_exemplaires", "1"))
        annee = request.form.get("annee", "").strip()
        annee = int(annee) if annee else None
    except (ValueError, TypeError):
        return "Veuillez saisir des nombres valides."

    if nb < 0:
        return "Le nombre d'exemplaires ne peut pas être négatif."

    if annee is not None and annee < 0:
        return "L'année n'est pas valide."

    # Nombre de copies actuellement empruntées
    empruntes = 0
    if livre.id is not None:
        empruntes = livre.nb_exemplaires - livre.nb_disponibles

    # Impossible de réduire le total sous les copies empruntées
    if nb < empruntes:
        return (
            f"Modification impossible : {empruntes} exemplaire(s) "
            "sont actuellement empruntés."
        )

    livre.titre = titre
    livre.auteur = auteur
    livre.isbn = request.form.get("isbn", "").strip() or None
    livre.annee = annee

    # Mise à jour cohérente du stock
    livre.nb_exemplaires = nb
    livre.nb_disponibles = nb - empruntes

    nouvelle_cat = request.form.get("nouvelle_categorie", "").strip()

    if nouvelle_cat:
        cat = Categorie.query.filter_by(nom=nouvelle_cat).first()
        if cat is None:
            cat = Categorie(nom=nouvelle_cat)
            db.session.add(cat)
            db.session.flush()

        livre.categorie_id = cat.id
    else:
        livre.categorie_id = request.form.get(
            "categorie_id", type=int
        ) or None

    return None

@bp.route("/biblio/livres/nouveau", methods=["GET", "POST"])
@role_required("bibliothecaire", "admin")
def livre_nouveau():
    if request.method == "POST":
        livre = Livre()
        erreur = _lire_formulaire_livre(livre)

        if erreur:
            flash(erreur, "danger")
        else:
            db.session.add(livre)
            db.session.commit()
            flash("Livre ajouté.", "success")
            return redirect(url_for("main.fiche_livre", livre_id=livre.id))
    return render_template("livre_form.html", livre=None,
                           categories=Categorie.query.order_by(Categorie.nom).all())


@bp.route("/biblio/livres/<int:livre_id>/modifier", methods=["GET", "POST"])
@role_required("bibliothecaire", "admin")
def livre_modifier(livre_id):
    livre = db.get_or_404(Livre, livre_id)
    if request.method == "POST":
        erreur = _lire_formulaire_livre(livre)
        if erreur:
            flash(erreur, "danger")
        else:
            db.session.commit()
            flash("Livre modifié.", "success")
            return redirect(url_for("main.fiche_livre", livre_id=livre.id))
    return render_template("livre_form.html", livre=livre,
                           categories=Categorie.query.order_by(Categorie.nom).all())


@bp.route("/biblio/livres/<int:livre_id>/supprimer", methods=["POST"])
@role_required("bibliothecaire", "admin")
def livre_supprimer(livre_id):
    livre = db.get_or_404(Livre, livre_id)
    if livre.emprunts or livre.reservations:
        flash("Suppression impossible : ce livre a un historique d'emprunts ou de réservations.", "danger")
        return redirect(url_for("main.fiche_livre", livre_id=livre.id))
    db.session.delete(livre)
    db.session.commit()
    flash("Livre supprimé.", "success")
    return redirect(url_for("main.catalogue"))


@bp.route("/biblio/emprunts", methods=["GET", "POST"])
@role_required("bibliothecaire", "admin")
def emprunts():
    if request.method == "POST":
        email = request.form["email"].strip().lower()
        utilisateur = Utilisateur.query.filter_by(email=email).first()
        livre = db.session.get(Livre, request.form.get("livre_id", type=int) or 0)
        if not utilisateur or not livre:
            flash("Adhérent ou livre introuvable.", "danger")
        else:
            ok, message = creer_emprunt(utilisateur, livre)
            flash(message, "success" if ok else "danger")
        return redirect(url_for("main.emprunts"))
    en_cours = (Emprunt.query.filter(Emprunt.date_retour_effective.is_(None))
                .order_by(Emprunt.date_retour_prevue).all())
    return render_template("emprunts.html", emprunts=en_cours,
                           livres=Livre.query.order_by(Livre.titre).all(), today=date.today())


@bp.route("/biblio/emprunts/<int:emprunt_id>/retour", methods=["POST"])
@role_required("bibliothecaire", "admin")
def retour(emprunt_id):
    emprunt = db.get_or_404(Emprunt, emprunt_id)
    if emprunt.date_retour_effective is None:
        emprunt.enregistrer_retour()
        db.session.commit()
        flash("Retour enregistré.", "success")
    return redirect(url_for("main.emprunts"))


@bp.route("/biblio/reservations", methods=["GET", "POST"])
@role_required("bibliothecaire", "admin")
def reservations():
    if request.method == "POST":
        r = db.get_or_404(Reservation, request.form.get("reservation_id", type=int) or 0)
        r.statut = "traitee"
        db.session.commit()
        flash("Réservation marquée comme traitée.", "success")
        return redirect(url_for("main.reservations"))
    liste = Reservation.query.filter_by(statut="en_attente").order_by(Reservation.date_reservation).all()
    return render_template("reservations.html", reservations=liste)


@bp.route("/biblio/statistiques")
@role_required("bibliothecaire", "admin")
def statistiques():
    top = (db.session.query(Livre.titre, func.count(Emprunt.id).label("nb"))
           .join(Emprunt).group_by(Livre.id).order_by(func.count(Emprunt.id).desc()).limit(5).all())
    total = Emprunt.query.count()
    retards = sum(1 for e in Emprunt.query.filter(Emprunt.date_retour_effective.is_(None)) if e.est_en_retard())
    return render_template("statistiques.html", top=top, total=total, retards=retards,
                           livres=Livre.query.count(), adherents=Utilisateur.query.filter_by(role="etudiant").count())


# -------------------------------------------------------------- administrateur
@bp.route("/admin/utilisateurs")
@role_required("admin")
def utilisateurs():
    return render_template("utilisateurs.html", utilisateurs=Utilisateur.query.order_by(Utilisateur.nom).all(),
                           roles=ROLES)


@bp.route("/admin/utilisateurs/<int:user_id>", methods=["POST"])
@role_required("admin")
def utilisateur_modifier(user_id):
    u = db.get_or_404(Utilisateur, user_id)
    if u.id == current_user.id:
        flash("Vous ne pouvez pas modifier votre propre compte ici.", "danger")
        return redirect(url_for("main.utilisateurs"))
    role = request.form.get("role")
    if role in ROLES:
        u.role = role
    u.actif = request.form.get("actif") == "1"
    db.session.commit()
    flash("Compte mis à jour.", "success")
    return redirect(url_for("main.utilisateurs"))


@bp.app_errorhandler(403)
def interdit(_):
    return render_template("erreur.html", message="Vous n'avez pas accès à cette page."), 403


@bp.app_errorhandler(404)
def introuvable(_):
    return render_template("erreur.html", message="Page introuvable."), 404
