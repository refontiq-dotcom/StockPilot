# StockPilot

Application web de gestion de stock pour petits commerces.
Référence d'exigence : `CAHIER_DES_CHARGES.md`. Référence d'implémentation : `docs/architecture.md` (V1.5, validée).

## Stack

- Front : Vue 3 + TypeScript (Vite, Pinia, Vue Router, Axios, Lucide)
- Back : Python + FastAPI (Pymongo Async, Argon2id, JWT, Pydantic v2)
- Base : MongoDB **en replica set** (les transactions des mouvements de stock l'exigent)
- DevOps : Docker Compose, GitHub Actions (tests uniquement, pas de déploiement)

## Environnement de développement (Windows)

- Python 3.15, Node 26, npm 11. Pas d'`uv` installé ; le venv est créé avec `python -m venv` et installé par pip.
- Docker n'est **pas** installé sur cette machine : MongoDB tourne localement (replica set 1 nœud). La configuration Compose reste la référence CI/prod-like.
- Front dev : `npm run dev` (port 5173, proxy `/api` → `:8000`).
- Back dev : `uvicorn app.main:app --reload` depuis `backend/` (port 8000).

## Règles de travail du projet

- Travailler par étapes validées : expliquer avant de coder, exécuter les tests disponibles, ne pas passer à l'étape suivante sans validation.
- Jamais de déploiement ou modification sensible sans autorisation explicite.
- Les secrets vont dans `.env` (gitignoré) ; `env.example` contient les valeurs sûres.
- Toute donnée d'API est validée côté serveur (Pydantic) ; l'isolation inter-comptes est appliquée dans les repositories, pas dans les routes.
- `stock_movements` est immuable : aucune route de modification/suppression ; les corrections se font par mouvement inverse.

## Tests

- Back : `pytest` depuis `backend/` (vraie base MongoDB locale).
- Front : `vitest run` depuis `frontend/`.
