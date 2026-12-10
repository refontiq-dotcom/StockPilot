# StockPilot

Application de gestion de stock destinée aux petits commerces, boutiques et petites entreprises.

## État du projet

Étape 6 – Tests et sécurité réalisés (53 tests back-end + 5 tests front-end, concurrence, isolation, authentification). Reste l'étape 7 (finalisation).

## Architecture

Documentée et validée V1.5 : voir `docs/architecture.md` (arborescence, modules, modèles de données, routes API, règles de sécurité, risques).

## Stack technique

- Front-end : Vue.js 3, TypeScript, Composition API, Vue Router, Pinia, Axios, CSS3
- Back-end : Python, FastAPI, Pydantic, PyMongo Async (AsyncMongoClient)
- Base de données : MongoDB (replica set local pour les transactions)
- Authentification : JWT, Argon2id
- DevOps : Docker, Docker Compose, GitHub Actions
- Tests : Pytest (back-end), Vitest (front-end)

## Étapes de réalisation

1. ~~Préparation du dossier, dépôt Git et environnement de travail~~ ✅
2. ~~Architecture documentée et validée (`docs/architecture.md`, V1.5)~~ ✅
3. ~~Initialisation technique : structure frontend/backend et configuration Docker~~ ✅
4. ~~Back-end : MongoDB, modèles, authentification et API~~ ✅
5. ~~Front-end : Vue.js, navigation, interface et intégration API~~ ✅
6. ~~Tests et sécurité : concurrence, isolation, authentification et tests fonctionnels~~ ✅
7. Finalisation : documentation, vérifications et bilan

## Cahier des charges

Consulter `CAHIER_DES_CHARGES.md` à la racine.