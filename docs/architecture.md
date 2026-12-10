# Architecture technique – StockPilot

**Version : V1.5** — validée par le développeur responsable.
Ce document est la référence d'implémentation. Tout écart doit y être documenté avant d'être appliqué.

## 1. Vue d'ensemble

```
┌─────────────────────┐        ┌──────────────────────────┐        ┌──────────────────┐
│  Front-end (Vue 3)  │  HTTP  │  Back-end (FastAPI)      │  BSON  │  MongoDB        │
│  TypeScript, Pinia │ ─────► │  Validation + métier +  │ ────► │  (replica set   │
│  Vite, Router,     │  JSON  │  sécurité (JWT/Argon2)   │       │  local)        │
│  Axios, Lucide     │ ◄───── │                          │ ◄──── │                  │
└─────────────────────┘        └──────────────────────────┘        └──────────────────┘
```

- **Monolithe modulaire** : un seul service back-end, découpé en modules (routers, services, repositories). Pour un MVP, un microservice par entité serait une surcharge ; la modularisation interne garde la porte ouverte à une séparation plus tard.
- **Étatless côté API** : l'identité vient du JWT (pas de session serveur). La seule source de vérité des droits est l'utilisateur + son compte, validés à chaque requête.
- **Multi-compte (multi-tenant)** : toutes les données portent un `account_id`. L'isolation est appliquée **dans toutes les requêtes à la base**, jamais à partir d'un paramètre client.

## 2. Arborescence du dépôt

```
stockpilot/
├── backend/
│   ├── app/
│   │   ├── main.py            # Création de l'app FastAPI, CORS, handlers d'erreurs
│   │   ├── config.py          # Paramètres par variables d'environnement (pydantic-settings)
│   │   ├── deps.py          # Dépendances FastAPI : get_db, get_current_user
│   │   ├── core/
│   │   │   ├── security.py    # Hachage Argon2id, création/vérification JWT
│   │   │   ├── errors.py      # Exceptions métier + handlers FastAPI uniformes
│   │   │   └── ratelimit.py   # Limitation des tentatives de connexion
│   │   ├── models/            # Schémas Pydantic (input + output), un fichier par agrégat
│   │   │   ├── account.py
│   │   │   ├── user.py
│   │   │   ├── category.py
│   │   │   ├── product.py
│   │   │   └── movement.py
│   │   ├── repositories/      # Accès à MongoDB (Pymongo Async) : une classe par collection
│   │   │   ├── base.py        # Répertoire de base : compte, index, filtres par account_id
│   │   │   ├── accounts.py
│   │   │   ├── users.py
│   │   │   ├── categories.py
│   │   │   ├── products.py
│   │   │   └── movements.py
│   │   ├── services/          # Logique métier (règles du §5 du cahier des charges)
│   │   │   ├── auth_service.py
│   │   │   ├── product_service.py
│   │   │   ├── category_service.py
│   │   │   ├── movement_service.py
│   │   │   └── dashboard_service.py
│   │   └── api/
│   │       └── routers/       # Routes HTTP (ne contiennent QUE de l'HTTP)
│   │           ├── auth.py
│   │           ├── products.py
│   │           ├── categories.py
│   │           ├── movements.py
│   │           └── dashboard.py
│   ├── tests/                 # Pytest (tests d'API contre vraie base locale)
│   ├── Dockerfile
│   └── pyproject.toml
├── frontend/
│   ├── src/
│   │   ├── main.ts
│   │   ├── App.vue            # Layout : sidebar + zone de contenu
│   │   ├── router/            # Vue Router : routes + garde d'authentification
│   │   ├── stores/            # Pinia : auth, produits, catégories, mouvements, dashboard
│   │   ├── api/
│   │   │   └── http.ts        # Client Axios : injecte le JWT, gère les 401
│   │   ├── components/        # Réutilisables : StatCard, DataTable, Modal, BadgeStock…
│   │   ├── views/             # Login, Register, Dashboard, Products, Categories,
│   │   │                      # Movements, History, Settings
│   │   ├── composables/       # usePagination, useDebounce, useToasts…
│   │   ├── styles/            # Tokens CSS (palette, typographie) + resets
│   │   └── types/             # Types TypeScript partagés (miroirs des modèles API)
│   ├── tests/                 # Vitest + vue-test-utils
│   ├── vite.config.ts
│   └── tsconfig.json
├── docker-compose.yml         # mongo (replica set) + backend + frontend (nginx)
├── .github/workflows/ci.yml   # Tests back + front, build front, lint
├── docs/
│   ├── architecture.md        # Ce document
│   └── screenshots/
├── CAHIER_DES_CHARGES.md
└── README.md
```

### Responsabilités (ce qui est interdit où)

| Couche | Fait | Ne fait pas |
|---|---|---|
| `api/routers/` | Traduire HTTP → service (extraire les params, renvoyer les codes) | Logique métier, accès base directe |
| `services/` | Règles métier, orchestration, transactions | Connaître FastAPI (pas d'`HTTPException`) |
| `repositories/` | Requêtes Mongo, filtres par compte, index | Règles métier (pas de validation de stock) |
| `core/` | Sécurité (JWT, mots de passe, erreurs, rate limit) | Logique métier |

Cette séparation permet de tester la logique métier sans serveur HTTP et de changer d'API (ex. OpenAPI → autre) sans toucher aux règles.

## 3. Modèle de données (MongoDB)

Collections (identiques au cahier des charges §7) :

```
accounts            { _id, name, created_at }
users               { _id, account_id, full_name, email, password_hash,
                      role: "admin" | "user", active: bool, created_at }
categories          { _id, account_id, name, created_at }
products            { _id, account_id, category_id, name, sku, description?,
                      purchase_price, selling_price, quantity,
                      minimum_quantity, active: bool, created_at, updated_at }
stock_movements     { _id, account_id, product_id, user_id,
                      movement_type: "in" | "out", quantity,
                      previous_quantity, new_quantity, reason?,
                      reason_type?, created_at }
login_attempts      { _id, email (ou ip), attempts, first_at, last_at }  # TTL, anti-brute-force
```

Décisions et justifications :

- **`products.active` (soft delete)** — règle 9 du cahier des charges : un produit avec historique de mouvements n'est jamais supprimé physiquement. `DELETE /products/{id}` supprime réellement si aucun mouvement existe, sinon passe `active=false`. Les listings par défaut n'affichent que les produits actifs (filtre `?inactive=true` pour les voir).
- **`stock_movements` est immuable** — aucune route de modification/suppression. Une erreur est corrigée par un mouvement inverse (sortie compensant une entrée fautive), ce qui préserve l'audit complet.
- **`previous_quantity` / `new_quantity`** — l'historique est lisible sans recalcul ; `new_quantity` sert aussi de contrôle de cohérence (il doit correspondre à la progression des mouvements triés par date).
- **Email** : unique au niveau global (index `{ email: 1 }` unique) — la connexion est par email, pas par email+compte, ce qui simplifie l'UX.
- **SKU** : unique **par compte** (index composé `{ account_id: 1, sku: 1 }` unique) — règle 6.

### Index

| Collection | Index | Pourquoi |
|---|---|---|
| users | `email` unique | Connexion O(1) |
| products | `{ account_id, sku }` unique | Règle 6 |
| products | `{ account_id, category_id }` | Filtre par catégorie |
| products | `{ account_id, quantity }` | Alertes stock faible/rupture |
| stock_movements | `{ account_id, created_at }` desc | Historique, « mouvements du jour » |
| stock_movements | `{ account_id, product_id }` | Historique par produit |
| categories | `{ account_id }` | Listing par compte |
| login_attempts | `email`, TTL sur `expires_at` | Purge automatique |

Les index sont créés **au démarrage de l'application** (`ensure_indexes`) — idempotent, et documente les attentes de performance dans le code.

## 4. Routes API

Toutes les réponses sont JSON. Erreurs uniformes : `{ "detail": "message lisible", "code": "identifiant_stable" }` (le code permet au front de réagir sans parser le message).

### Auth
| Méthode | Route | Accès |
|---|---|---|
| POST | `/api/auth/register` | Public | Crée le compte + l'utilisateur admin (rôle `admin`), renvoie le JWT |
| POST | `/api/auth/login` | Public | Rate-limité (voir §6). 401 si identifiants faux |
| GET | `/api/auth/me` | JWT | Profil courant : utilisateur + compte |

« Déconnexion » : le JWT n'a pas d'état côté serveur ; le front détruit son token (suppression locale + effacement du stockage). Le token expire de toute façon (§6).

### Produits
| Méthode | Route | Accès | Rôle requis |
|---|---|---|---|
| GET | `/api/products` | JWT | user | Paramètres : `search`, `category_id`, `active`, `status` (low/out), `page`, `page_size` |
| POST | `/api/products` | JWT | admin | Création (SKU validé unique par compte, quantités entières ≥ 0) |
| GET | `/api/products/{id}` | JWT | user | 404 si produit d'un autre compte (ne pas révéler l'existence) |
| PUT | `/api/products/{id}` | JWT | admin | Ne modifie **jamais** `quantity` (le stock ne bouge que par mouvements) |
| DELETE | `/api/products/{id}` | JWT | admin | Suppression réelle si aucun mouvement, sinon soft delete (`active=false`) |

### Catégories
| Méthode | Route | Accès | Règle |
|---|---|---|---|
| GET | `/api/categories` | JWT | Lit le compteur de produits par catégorie |
| POST | `/api/categories` | JWT (admin) | Nom unique par compte (case-insensitive) |
| PUT | `/api/categories/{id}` | JWT (admin) | Vérifie l'unicité du nom |
| DELETE | `/api/categories/{id}` | JWT (admin) | 409 si des produits l'utilisent (cahier §4.3) |

### Stock
| Méthode | Route | Accès |
|---|---|---|
| POST | `/api/stock-movements` | JWT (user ou admin, si autorisé) |
| GET | `/api/stock-movements` | JWT — filtres : `product_id`, `movement_type`, `from`, `to`, `page` |
| GET | `/api/stock-movements/{id}` | JWT |

Corps de création :
```json
{
  "product_id": "...",
  "movement_type": "in" | "out",
  "quantity": 3,
  "reason": "Recommandation fournisseur"   // obligatoire si "out"
}
```

### Dashboard
| Méthode | Route | Contenu |
|---|---|---|
| GET | `/api/dashboard/summary` | nb produits (actifs), nb catégories, valeur du stock au prix d'achat (`Σ quantity × purchase_price`), nb stock faible, nb ruptures, nb mouvements du jour |
| GET | `/api/dashboard/low-stock` | Produits avec `quantity ≤ minimum_quantity`, triés par marge avant rupture la plus courte |

## 5. Règles métier et leur implémentation

| Règle (cahier §5) | Où elle est appliquée | Comment |
|---|---|---|
| 1. Quantité jamais négative | `movement_service` | Avant la transaction, vérification `previous ≥ 0` ; la base en a toujours ≥ 0 par invariant |
| 2. Sortie ≤ stock disponible | `movement_service` | Dans la transaction : lecture du produit, vérification `quantity ≥ sortie`, sinon 409 `OUT_OF_STOCK` |
| 3. Atomicité mouvement + stock | `movement_service` | **Transaction MongoDB** (replica set) : lecture produit → mise à jour `quantity` + `updated_at` → insertion du mouvement, en un seul commit. Soit tout, soit rien |
| 4. Mouvement rattaché à un utilisateur et un compte | `services` | `user_id` et `account_id` pris **du JWT**, jamais du corps de la requête |
| 5. Isolation inter-comptes | `repositories` (toutes les requêtes) | Chaque requête est filtrée par l'`account_id` de l'utilisateur authentifié. Un produit inconnu renvoie 404, pas 403 (ne pas révéler d'existence) |
| 6. SKU unique par compte | `product_service` + index unique | L'index composé `{account_id, sku}` est le garde-fou final : collision → `DuplicateKeyError` → 409 `SKU_EXISTS` |
| 7. Quantités entières strictement positives (mouvements) | Schémas Pydantic | `int`, `ge=1` |
| 8. Prix positifs ou nuls | Schémas Pydantic | `float`, `ge=0`, 2 décimales max (`multiple_of=0.01`) |
| 9. Pas de suppression physique si historique | `product_service` | Voir §3 (soft delete) |
| 10. Contrôle côté serveur | Globalement | Le front n'est qu'une vue : toutes les règles existent aussi en Pydantic + services + index Mongo |

**Concurrence** : les transactions MongoDB (isolation snapshot) sérialisent deux mouvements simultanés sur le même produit : le second voit le résultat du premier et rejette si le stock ne suffit plus. C'est la raison d'exiger un **replica set** même en développement local (les transactions ne fonctionnent pas sur un `mongod` simple).

## 6. Sécurité

| Mesure | Détail |
|---|---|
| Mots de passe | **Argon2id** (via `argon2-cffi`), paramètres par défaut de la bibliothèque. Jamais stocké en clair, jamais loggé |
| JWT | HS256, clé via variable d'env (`JWT_SECRET`), expiration **60 min**, `sub` = user id, `account_id` et `role` en claims. Vérification stricte de `exp` et du `iss` |
| Revocation | Hors MVP — le token reste valide jusqu'à expiration (risque documenté dans §9) |
| Rate limiting (login) | Compteur par email dans `login_attempts` : 5 échecs → blocage 15 min (429 `TOO_MANY_ATTEMPTS`) |
| Validation | Pydantic v2 en entrée (types stricts, longueurs bornées, `str` nettoyés). Toute entrée non valide → 422 uniformisé |
| Injection | Pymongo ne concatène pas de SQL/regex utilisateur : la protection provient du typage strict + l'absence de `eval` de données |
| CORS | Liste blanche par variable d'env (dev : http://localhost:5173) ; en prod nginx sert le même origine que l'API (voir §8) |
| Secrets | `.env` (gitignoré) + `env.example` (valeurs sûres). Aucune valeur réelle dans le dépôt |
| Erreurs | Messages stables sans détails internes ; les exceptions non gérées renvoyent 500 générique, la stack trace reste dans les logs serveur uniquement |
| Headers | `X-Content-Type-Options: nosniff`, `Referrer-Policy` |

## 7. Dépendances

### Back-end (`backend/pyproject.toml`)
| Paquet | Rôle |
|---|---|
| `fastapi` | Framework HTTP |
| `uvicorn[standard]` | Serveur ASGI |
| `pymongo` (≥ 4.13) | `AsyncMongoClient` (client asynchrone officiel) |
| `pydantic` v2 + `pydantic-settings` | Validation et configuration |
| `argon2-cffi` | Hachage Argon2id |
| `pyjwt` | Signature/vérification JWT |
| `httpx`, `pytest`, `pytest-asyncio` | Tests d'API (client asynchrone FastAPI) |

> ⚠️ L'environnement de développement tourne sous **Python 3.15** (version très récente). Au moment de l'installation, les versions exactes de chaque paquet sont vérifiées (fiches PyPI / wheels disponibles) et figées dans `pyproject.toml`. Si un paquet n'est pas encore compatible, le Python de l'environnement virtuel est abaissé (3.12/3.13) plutôt que de bricoler des paquets.

### Front-end
| Paquet | Rôle |
|---|---|
| `vue` 3, `vue-router`, `pinia` | Composants, navigation, état |
| `axios` | Appels API (intercepteurs : injection du token, gestion 401) |
| `lucide-vue-next` | Icônes (direction artistique) |
| `vite` + plugin vue + `typescript` | Outils de build |
| `vitest`, `vue-test-utils`, `jsdom` | Tests front-end |

## 8. DevOps

### Docker Compose (environnement local et CI)
```yaml
services:
  mongo:        # replica set à 1 nœud (pour les transactions)
  backend:      # uvicorn, dépend de mongo
  frontend:     # nginx servant le build Vite + proxy /api → backend
```
- Volume nommé `mongo-data` pour persister les données de dev.
- `mongo-init` (commande du service) lance `rs.initiate()` au premier démarrage.
- **Choix nginx en même origine** : pas de CORS en « production conteneurisée », et le front appelle l'API en relatif (`/api/...`).

### Développement local sans Docker
MongoDB installé localement en replica set (1 nœud) :
```
mongod --dbpath .mongo --replSet rs0 --port 27017
# une fois : dbadmin → rs.initiate()
```
Le back-end se lance avec `uvicorn app.main:app --reload` ; le front avec `npm run dev` (Vite, proxy `/api` → `:8000`).

### GitHub Actions (`.github/workflows/ci.yml`)
Deux jobs parallèles :
- **backend** : `setup-python` → installation des dépendances → service Docker `mongo:7` (replica set) → `pytest`
- **frontend** : `setup-node` → `npm ci` → `vue-tsc` (typecheck) → `vitest` → `npm run build`
- Le pipeline échoue sur tout échec de test ou de type. Pas de déploiement (hors périmètre MVP).

## 9. Risques techniques identifiés

| Risque | Impact | Mitigation |
|---|---|---|
| Python 3.15 très récent : certaines paques n'ont pas encore de wheels/compat | Installation back-end bloquée | Étape 2 vérifie chaque paque ; repli sur Python 3.12/3.13 dans le venv |
| Transactions Mongo exigent un replica set | Mouvements non atomiques si `mongod` simple | Compose et setup local en replica set dès le départ ; test dédié qui échoue si ce n'est pas le cas |
| Docker non installé sur la machine de dev | L'environnement Compose est inopérant aujourd'hui | MongoDB installé localement pour l'instant ; Compose reste le chemin CI et prod-like (décision du développeur : MongoDB local) |
| Pas de révocation de JWT | Un token volé est valide jusqu'à expiration | Durée courte (60 min), risque documenté ; un `token_blacklist` pourra être ajouté post-MVP |
| Rate limit en base (pas en mémoire) | Un `login_attempts` volumineux sur l'env de test | Index TTL + purge ; en dev l'impact est négligeable |
| Montant monétaire sans devise dans les modèles | L'affichage FCFA (mockup) n'est pas dans le modèle | Limite connue du MVP : devise affichée configurable côté front (localStorage), pas de conversion. Documenté dans le README |
| Devises/prices `float` | Erreurs d'arrondi possibles | Les prix sont `float` avec 2 décimales (contrôle `multiple_of`) ; la valeur totale du dashboard est un calcul d'affichage, pas une écriture comptable (pas de facturation au MVP) |

## 10. Critères de fin d'étape (correspondance avec le cahier §15)

- [ ] `docker compose up` monte mongo (replica set), backend, frontend
- [ ] Tous les endpoints du §4 existent et sont testés (Pytest, vraie base)
- [ ] Les règles §5 sont couvertes par des tests dédiés, y compris concurrence et isolation inter-comptes
- [ ] Le front affiche les 8 pages du cahier §12 et consomme l'API réelle
- [ ] Tests Vitest des composants et formulaires
- [ ] `ci.yml` passe ; README et `docs/` complets
