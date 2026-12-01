# Bibliothèque ISI – gestion des emprunts

Application web Flask de gestion des emprunts d'une bibliothèque universitaire
(mini-projet « Outils de travail collaboratif », L2-CS).

## Installation

```bash
python -m venv .venv
source .venv/bin/activate        # Windows : .venv\Scripts\activate
pip install -r requirements.txt
python seed.py                   # données de démonstration
flask --app wsgi run --debug
```

Ouvrir http://127.0.0.1:5000

Comptes de démonstration (mot de passe `password123`) :
`admin@isi.tn`, `biblio@isi.tn`, `etudiant@isi.tn`

## Tests

```bash
pytest
```

## Structure

| Fichier | Rôle |
|---|---|
| `models.py` | Modèles SQLAlchemy (Utilisateur, Livre, Categorie, Emprunt, Reservation) |
| `routes.py` | Contrôleurs et règles de gestion |
| `app.py` | Fabrique de l'application, configuration |
| `templates/`, `static/` | Vues Jinja2 et CSS |
| `tests/` | Tests pytest |

## Déploiement (Render)

1. Pousser le dépôt sur GitHub.
2. Créer un *Web Service* Render lié au dépôt.
3. Build command : `pip install -r requirements.txt`
4. Start command : `gunicorn wsgi:app`
5. Variables d'environnement : `SECRET_KEY` (valeur aléatoire longue) et,
   pour PostgreSQL, `DATABASE_URL` (fournie par la base Render).
