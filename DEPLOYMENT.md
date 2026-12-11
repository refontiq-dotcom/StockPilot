# Déploiement en ligne de StockPilot

Cette configuration prépare le déploiement du backend sur Render et du frontend Vue/Vite sur Vercel. MongoDB Atlas reste la base de données distante.

## Backend — Render

Le fichier `render.yaml` crée le service web `stockpilot-api`, construit depuis le dossier `backend`, démarre FastAPI et utilise `/health` comme contrôle de santé.

À renseigner dans les variables d'environnement Render :
- `MONGO_URI` : URI de connexion MongoDB Atlas (secret).
- `CORS_ORIGINS` : URL exacte du frontend Vercel si l'accès direct au backend depuis un navigateur est utilisé.

`JWT_SECRET` est généré automatiquement par Render. Ne jamais copier les secrets dans GitHub.

## Frontend — Vercel

Importer le dépôt GitHub `refontiq-dotcom/StockPilot` dans Vercel et définir le dossier racine sur `frontend`. Vercel détecte Vite ; la commande de build est `npm run build` et le dossier de sortie est `dist`.

Le fichier `frontend/vercel.json` relaie les appels `/api/*` vers le service Render `stockpilot-api`. Si le nom ou le domaine Render change, mettre à jour cette destination.

## Base de données

Configurer `MONGO_URI` uniquement dans les variables secrètes du service Render. La base utilisée par l'application est `stockpilot`. L'application crée ses index et initialise son catalogue de devises au démarrage ; aucune migration manuelle n'est requise ici.

## Important

- Ne pas déployer la branche de préparation en production avant validation du build et des variables.
- Ne jamais ajouter de fichier `.env`, d'identifiant ou de mot de passe dans Git.
- Le service Render gratuit peut se mettre en veille après une période d'inactivité ; le premier réveil peut être lent.
