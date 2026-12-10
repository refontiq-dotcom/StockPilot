# StockPilot

Application web de gestion de stock multi-commerces, conçue pour les petits commerces, boutiques et petites entreprises.

[![CI Status](https://github.com/refontiq-dotcom/StockPilot/actions/workflows/ci.yml/badge.svg)](https://github.com/refontiq-dotcom/StockPilot/actions)
![Vue 3](https://img.shields.io/badge/Vue.js-3.4-green?logo=vuedotjs)
![FastAPI](https://img.shields.io/badge/FastAPI-0.109-009688?logo=fastapi)
![MongoDB](https://img.shields.io/badge/MongoDB-7.0-47A248?logo=mongodb)
![TypeScript](https://img.shields.io/badge/TypeScript-5.3-3178C6?logo=typescript)
![Python](https://img.shields.io/badge/Python-3.15-3776AB?logo=python)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker)

---

## 📌 Présentation & Problème résolu

Les petits commerçants et artisans gèrent souvent leurs stocks sur des tableurs complexes ou sur papier, ce qui entraîne des erreurs fréquentes : surstockage, ruptures inexpliquées, erreurs de frappe, incohérences lors des inventaires, et impossibilité de tracer les entrées/sorties avec précision.

**StockPilot** apporte une solution web clé en main :
- **Sécurisée et multi-comptes** : Chaque commerce ou boutique dispose d'un espace totalement isolé.
- **Fiable et sans incohérence** : Les mouvements de stock sont gérés par des transactions ACID (MongoDB replica set) empêchant les stocks négatifs et la perte de données même en cas d'accès concourants.
- **Transparente et immuable** : L'historique des mouvements est 100% immuable (aucune suppression/modification directe, corrections obligatoires par mouvement inverse).
- **Alerte intelligente** : Visualisation en temps réel des produits proches ou en-dessous de leur seuil de réapprovisionnement.

---

## ✨ Fonctionnalités principales

- **Authentification & Gestion des accès**
  - Inscription d'un commerce (création simultanée de l'espace multi-tenant et du compte administrateur).
  - Connexion sécurisée avec hachage Argon2id, jetons JWT et protection contre les attaques par force brute (verrouillage temporaire après 5 échecs).
  - Validation du jeton à chaque requête et rafraîchissement d'état.

- **Gestion des Catégories & Produits (CRUD complet)**
  - Gestion hiérarchique ou par catégories des articles.
  - Création, modification, archivage/suppression de produits avec SKU (référence unique), nom, description, prix d'achat, prix de vente, quantité actuelle, et seuil d'alerte.
  - Filtrage rapide, recherche par nom/SKU, et tri interactif.

- **Mouvements de Stock (Entrées, Sorties, Ajustements)**
  - Enregistrement des mouvements avec type (`IN` / `OUT` / `ADJUSTMENT`), quantité, motif, et référence produit.
  - Garantie ACID grâce aux transactions MongoDB replica set.
  - Blocage automatique côté serveur des sorties dépassant la quantité en stock disponible (empêche les stocks négatifs).
  - Journal d'audit immuable : chaque mouvement enregistre la date, l'utilisateur, l'ancien et le nouveau niveau de stock.

- **Tableau de Bord & Analytics**
  - Vue d'ensemble synthétique : nombre total de références, valeur totale du stock (prix d'achat & prix de vente), alertes de stock bas.
  - Widgets interactifs montrant les 5 derniers mouvements et les produits nécessitant un réapprovisionnement prioritaire.

---

## 🏗️ Architecture technique

L'architecture suit une approche **monolithe modulaire** state-less documentée dans `docs/architecture.md` (V1.5 validée).

```
┌────────────────────────────────┐        ┌──────────────────────────┐        ┌──────────────────┐
│  Front-end (Vue 3 + TS)        │  HTTP  │  Back-end (FastAPI)      │  BSON  │  MongoDB         │
│  Pinia, Vite, Router, Axios    │ ─────► │  Validation + Métier +   │ ────► │  (Replica Set    │
│  Interface responsive Lucide   │  JSON  │  Sécurité (JWT / Argon2) │ ◄──── │   1-node rs0)    │
└────────────────────────────────┘        └──────────────────────────┘        └──────────────────┘
```

### Stack détaillée
- **Front-end** : Vue 3 (Composition API `<script setup>`), TypeScript, Vite, Pinia (gestion d'état auth & produits), Vue Router (gardes de navigation), Axios (intercepteur JWT automatique), Lucide Icons.
- **Back-end** : Python 3.15, FastAPI, Pydantic v2 (validation stricte des entrées/sorties), PyMongo Async (`AsyncMongoClient` natif), Argon2id (`passlib`), PyJWT.
- **Base de données** : MongoDB 7.0 en **replica set** (nouveau nœud `rs0` requis pour le support des sessions et transactions multi-documents).
- **DevOps & CI/CD** : Docker, Docker Compose, GitHub Actions (pipeline 3 jobs : tests back, tests front, validation de la stack compose).

---

## 📂 Arborescence du projet

```
StockPilot/
├── .github/
│   └── workflows/
│       └── ci.yml             # Pipeline CI GitHub Actions (Pytest + Vitest + Docker Compose)
├── backend/
│   ├── app/
│   │   ├── main.py            # Point d'entrée FastAPI, middleware CORS et gestion d'erreurs
│   │   ├── config.py          # Configuration par variables d'environnement (pydantic-settings)
│   │   ├── deps.py            # Injection de dépendances (get_db, get_current_user)
│   │   ├── core/              # Sécurité (Argon2, JWT, rate-limit)
│   │   ├── models/            # Schémas Pydantic (User, Product, Category, Movement)
│   │   ├── repositories/      # Isolation des requêtes MongoDB (avec tenant_id obligatoire)
│   │   ├── services/          # Logique métier et transactions MongoDB
│   │   └── routers/           # Endpoints API REST (/auth, /products, /movements, /dashboard, etc.)
│   ├── tests/                 # 53 tests unitaires et d'intégration Pytest
│   ├── Dockerfile             # Image Docker Python 3.15 slim
│   ├── pyproject.toml         # Dépendances backend & configuration pytest
│   └── env.example            # Exemple de variables d'environnement backend
├── frontend/
│   ├── src/
│   │   ├── components/        # Composants réutilisables (Navbar, StatCard, ProductModal, etc.)
│   │   ├── views/             # Vues principales (Dashboard, Products, Movements, Login, Register...)
│   │   ├── stores/            # Store Pinia (auth, notifications)
│   │   ├── api/               # Client API Axios avec intercepteurs
│   │   └── router/            # Router Vue avec navigation guards
│   ├── tests/                 # 5 tests unitaire/composants Vitest
│   ├── Dockerfile             # Build multi-stage (Node 26 -> Nginx Alpine)
│   ├── nginx.conf             # Proxy Nginx (/api -> backend:8000)
│   └── package.json           # Dépendances npm & scripts
├── docs/
│   ├── architecture.md        # Documentation d'architecture complète V1.5
│   └── screenshots/           # Captures d'écran de l'application
├── CAHIER_DES_CHARGES.md      # Spécifications fonctionnelles et techniques initiales
├── CLAUDE.md                  # Consignes de développement du projet
├── docker-compose.yml         # Stacking local (Mongo rs0 + Backend + Frontend/Nginx)
└── README.md                  # Documentation principale du dépôt
```

---

## 🚀 Installation & Exécution rapide

### Option 1 : Via Docker Compose (Recommandé pour tester la stack complète)

**Prérequis** : Docker Desktop installé.

```bash
# 1. Cloner le dépôt
git clone https://github.com/refontiq-dotcom/StockPilot.git
cd StockPilot

# 2. Lancer la stack complète (MongoDB replica set + Backend + Frontend)
docker compose up --build -d

# 3. Accéder à l'application
# - Application Web (Frontend via Nginx Proxy) : http://localhost:5173 (ou http://localhost)
# - API Backend / Documentation Swagger OpenAPI : http://localhost:8000/docs
```

### Option 2 : Développement local manuel (Windows / Linux / Mac)

#### A. Base de données MongoDB (Replica Set local requis)
Les mouvements de stock utilisent les transactions MongoDB, qui nécessitent un replica set même à 1 seul nœud.

```bash
# Lancer MongoDB local en replica set
mongod --replSet rs0 --bind_ip_all

# Dans un autre terminal (initialiser le replSet si premier lancement) :
mongosh --eval 'rs.initiate({ _id: "rs0", members: [{ _id: 0, host: "localhost:27017" }] })'
```

#### B. Lancement du Back-end (FastAPI)
```bash
cd backend

# Créer l'environnement virtuel Python
python -m venv venv
# Activation (Windows PowerShell) :
.\venv\Scripts\Activate.ps1
# Activation (Linux/Mac) :
source venv/bin/activate

# Installer les dépendances
pip install -e .[dev]

# Lancer le serveur de développement avec rechargement chaud
uvicorn app.main:app --reload --port 8000
```

#### C. Lancement du Front-end (Vue 3)
```bash
cd frontend

# Installer les dépendances npm
npm install

# Lancer le serveur de dev Vite
npm run dev
# L'application est accessible sur http://localhost:5173
```

---

## 🧪 Tests & Qualité

Le projet intègre une suite de tests automatisés validée à 100% sur le backend et le frontend.

### Exécution des tests backend (Pytest)
```bash
cd backend
pytest -v
```
- **53 tests exécutés avec succès** :
  - Inscription, connexion, validation JWT, expiration, rejet des jetons invalides.
  - Protection contre les attaques par force brute (verrouillage temporaire du compte).
  - Isolation stricte des données entre commerces (tentatives de lecture inter-comptes bloquées).
  - Opérations CRUD complètes sur les produits et catégories.
  - Validation transactionnelle des mouvements (prévention des stocks négatifs, rollback atomique).

### Exécution des tests frontend (Vitest)
```bash
cd frontend
npm test
```
- **5 suite de tests fonctionnels & composants** (store d'authentification, intercepteurs HTTP, validation de formulaires).

### Validation de la chaîne CI (GitHub Actions)
La CI sur GitHub Actions exécute automatiquement à chaque commit sur `main` et `master` :
1. **`backend-tests`** : Démarrage dynamique d'un MongoDB replica set `rs0`, initialisation du PRIMARY, installation des dépendances et exécution de Pytest.
2. **`frontend-tests`** : Installation Node 26, exécution des tests Vitest, vérification du typage TypeScript (`vue-tsc`) et build Vite.
3. **`docker-compose-validation`** : Build réel des conteneurs via Docker Compose, vérification du démarrage des services et sondages HTTP sur l'API (`:8000/health`), le proxy Nginx (`/api/health`) et le frontend (`http://localhost/`).

---

## 🔒 Sécurité & Conformité OWASP

- **Argon2id** : Algorithme recommandé OWASP pour le hachage des mots de passe.
- **JWT (JSON Web Tokens)** : Jetons signés avec expiration contrôlée (60 min par défaut).
- **Isolation Multi-tenant** : L'identifiant de compte (`account_id`) est extrait du jeton JWT validé côté serveur et obligatoirement injecté par la couche repository. Aucun paramètre venant du client ne peut altérer le scope du tenant.
- **Transactions ACID** : Prévention des conditions de concurrence (*race conditions*) lors de la mise à jour des quantités de stock.
- **Validation Pydantic v2** : Assainissement et validation stricte de tous les corps de requête JSON.
- **Politique CORS restrictive** : Autorisation explicite des origines autorisées (paramétrable via `CORS_ORIGINS`).

---

## 📋 Tableau de validation des exigences (13/13)

- [x] **Inscription et connexion fonctionnelles** (JWT + Argon2id, lockout anti-bruteforce)
- [x] **Isolation stricte des données entre utilisateurs** (Filtrage automatique par `tenant_id` côté serveur)
- [x] **Création, modification et suppression de produits** (CRUD complet avec SKU unique)
- [x] **Entrées et sorties de stock correctes** (Transactions MongoDB ACID)
- [x] **Blocage des stocks négatifs** (Vérification et rollback transactionnel si quantité insuffisante)
- [x] **Historique des mouvements consultable** (Journal d'audit immuable avec filtres)
- [x] **Tests front-end et back-end exécutés** (53 tests Pytest + 5 tests Vitest 100% verts)
- [x] **Validation des entrées et protection contre les injections** (Pydantic v2 + requêtes BSON paramétrées)
- [x] **Aucun secret exposé dans Git** (`.env` gitignoré, `env.example` propre)
- [x] **Docker Compose fonctionne localement** (`docker-compose.yml` multi-services valide)
- [x] **GitHub Actions passe avec succès** (Workflow 3 jobs automatisé sur `main`/`master`)
- [x] **README avec architecture, installation et détails techniques** (Présent document)
- [x] **Transparence sur le pilotage IA & Démonstration** (Section méthodologique intégrée)

---

## 🤖 Méthodologie & Pilotage par Agents IA

Conformément à la démarche de transparence du projet :
- **Rôle du développeur responsable** : Analyse du besoin, définition des spécifications et du cahier des charges, choix de l'architecture V1.5, cadrage des agents IA via des prompts dédiés, revue systématique du code généré, arbitrage des choix de sécurité (Argon2id, replica set MongoDB pour transactions) et contrôle des résultats de tests.
- **Contribution de l'Agent IA (Claude Code)** : Génération de la structure boilerplate, rédaction des schémas Pydantic et composants Vue 3, assistance à la rédaction des tests unitaires Pytest/Vitest, et configuration du pipeline GitHub Actions CI.

---

## 📜 Licence

Projet développé sous licence MIT. Libre d'utilisation pour l'apprentissage et le déploiement commercial.
