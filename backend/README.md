# Adjoba Travel – Back-end (sprint 4)

API REST de l'application de gestion d'Adjoba Travel, faite avec **Django**, **Django REST Framework** et une base **PostgreSQL**. La documentation de l'API est générée par **drf-yasg**.

À ce stade, le back-end fonctionne seul : le front-end Angular n'est pas encore relié.

## Installation

### 1. Prérequis

- Python 3.11 ou plus récent
- PostgreSQL (avec pgAdmin) installé sur l'ordinateur

### 2. Créer la base de données

Dans pgAdmin (ou avec `psql`), créer une base nommée `adjoba_travel`.

```bash
psql -U postgres -c "CREATE DATABASE adjoba_travel;"
```

### 3. Installer le projet

```bash
cd backend
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

Sur Mac ou Linux, l'activation se fait avec `source venv/bin/activate`.

### 4. Configurer

Copier `.env.example` en `.env`, puis écrire le mot de passe PostgreSQL dans `POSTGRES_PASSWORD`. Le fichier `.env` n'est jamais envoyé sur GitHub.

### 5. Créer les tables et charger les données de démonstration

```bash
python manage.py makemigrations agence
python manage.py migrate
python manage.py charger_donnees_demo
```

Pour tout effacer et recharger les données de départ :

```bash
python manage.py charger_donnees_demo --reinitialiser
```

### 6. Lancer le serveur

```bash
python manage.py runserver
```

| Adresse | Contenu |
|---|---|
| http://127.0.0.1:8000/api/docs/ | Documentation Swagger (on peut tester chaque route) |
| http://127.0.0.1:8000/api/redoc/ | Documentation ReDoc (lecture) |
| http://127.0.0.1:8000/api/docs.json | Schéma OpenAPI |
| http://127.0.0.1:8000/admin/ | Administration Django (compte directrice) |

## Comptes de test

| Rôle | Identifiant | Mot de passe |
|---|---|---|
| Directrice | `directrice` | `adjoba2026` |
| Agent | `agent.1` | `adjoba2026` |
| Agent (désactivé) | `agent.2` | `adjoba2026` |
| Comptable | `comptable` | `adjoba2026` |

## Tester l'API dans Swagger

1. Ouvrir http://127.0.0.1:8000/api/docs/.
2. Ouvrir `POST /api/auth/connexion/`, cliquer sur **Try it out**, écrire l'identifiant et le mot de passe, puis **Execute**.
3. Copier la valeur de `acces` dans la réponse.
4. Cliquer sur **Authorize** en haut, écrire `Bearer ` suivi du jeton, puis **Authorize**.
5. Toutes les routes sont maintenant utilisables avec les droits du compte connecté.

Le jeton d'accès dure 8 heures. Pour en obtenir un nouveau, envoyer `{"refresh": "<rafraichissement>"}` à `POST /api/auth/rafraichir/`.

## Les routes

| Route | Méthodes | Qui |
|---|---|---|
| `/api/auth/connexion/` | POST | Tout le monde |
| `/api/auth/rafraichir/` | POST | Tout le monde |
| `/api/auth/moi/` | GET | Compte connecté |
| `/api/auth/mot-de-passe/` | POST | Compte connecté |
| `/api/tableau-de-bord/` | GET | Tous les rôles (contenu selon le rôle) |
| `/api/clients/` | GET, POST, PUT, PATCH | Lecture : tous · Écriture : directrice, agent |
| `/api/dossiers/` | GET, POST, PUT, PATCH | Lecture : tous · Écriture : directrice, agent |
| `/api/dossiers/{id}/changer-etape/` | POST | Directrice, agent |
| `/api/reservations/` | GET, POST, PUT, PATCH | Lecture : tous · Écriture : directrice, agent |
| `/api/paiements/` | GET, POST | Tous (l'agent : acomptes seulement) |
| `/api/paiements/{id}/decharge/` | GET | Tous |
| `/api/modeles-pieces/` | GET | Directrice, agent |
| `/api/pieces/` et `/api/pieces/{id}/basculer/` | GET, POST | Directrice, agent |
| `/api/echeances/` et `/api/echeances/{id}/basculer/` | GET, POST | Directrice, agent |
| `/api/statistiques/` | GET | Directrice |
| `/api/utilisateurs/` | GET, POST, PUT, PATCH | Directrice |
| `/api/utilisateurs/{id}/basculer-etat/` | POST | Directrice |
| `/api/utilisateurs/{id}/reinitialiser-mot-de-passe/` | POST | Directrice |
| `/api/utilisateurs/agents/` | GET | Tous les rôles |

## Règles appliquées par l'API

- Connexion par identifiant et mot de passe ; un compte désactivé est refusé.
- Seule la directrice crée et gère les comptes ; elle ne peut pas désactiver son propre compte.
- La comptable ne crée ni client, ni dossier, ni réservation, et n'a pas accès aux pièces et échéances.
- L'agent enregistre seulement des acomptes et n'a pas accès aux statistiques ni aux comptes.
- Un paiement n'est jamais bloqué : un acompte inférieur à 50 % ou un montant supérieur au reste renvoie seulement des avertissements.
- Le numéro de dossier (0004…) et le numéro de reçu (R-000125…) sont donnés automatiquement.
- Un paiement ne peut être ni modifié ni supprimé.
- Un visa payé en espèces crée automatiquement une décharge en 2 exemplaires.
- À la création d'un dossier, les pièces à fournir et les échéances (départ, limite de paiement J-7, dépôt visa J-21) sont créées selon le service et le pays.
- Chaque action importante est notée dans l'historique du dossier.

## Rappels automatiques de départ

La commande suivante envoie un e-mail à l'agence (agent responsable, directrice et adresse de l'agence) et au client (s'il a un e-mail et accepte les rappels), 7 jours, 3 jours et 1 jour avant chaque départ :

```bash
python manage.py envoyer_rappels
```

- Un même rappel n'est jamais envoyé deux fois.
- Chaque envoi est noté dans l'historique du dossier (« Système (rappel automatique) »).
- Pour tester un autre jour : `python manage.py envoyer_rappels --date 2026-11-20`.
- Par défaut (`EMAIL_BACKEND` console), les e-mails s'affichent dans le terminal au lieu d'être envoyés. Pour de vrais envois, mettre `django.core.mail.backends.smtp.EmailBackend` et remplir `EMAIL_HOST_USER` et `EMAIL_HOST_PASSWORD` dans `.env`.
- Pour un envoi tous les matins sous Windows : Planificateur de tâches → Créer une tâche de base → Quotidienne, 8 h → Démarrer un programme : `C:\chemin\backend\venv\Scripts\python.exe`, arguments `manage.py envoyer_rappels`, dossier de départ `C:\chemin\backend`.
- Évolution prévue : envoi par SMS ou WhatsApp.

## Tests

```bash
python manage.py test agence
```
