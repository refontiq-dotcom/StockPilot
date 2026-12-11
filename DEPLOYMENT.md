# Déploiement en ligne de StockPilot

Cette configuration prépare le déploiement du backend sur Render et du frontend Vue/Vite sur Vercel. MongoDB Atlas reste la base de données distante.

## Backend — Render

Le Blueprint Render prévoit le service web `stockpilot-api-4jqo`, construit depuis le dossier `backend`, qui démarre FastAPI et utilise `/health` comme contrôle de santé.

À renseigner dans les variables d'environnement Render :
- `MONGO_URI` : URI de connexion MongoDB Atlas (secret).
- `CORS_ORIGINS` : URL exacte du frontend Vercel si l'accès direct au backend depuis un navigateur est utilisé.

`JWT_SECRET` est généré automatiquement par Render. Ne jamais copier les secrets dans GitHub.

## Frontend — Vercel

Importer le dépôt GitHub `refontiq-dotcom/StockPilot` dans Vercel et définir le dossier racine sur `frontend`. Vercel détecte Vite ; la commande de build est `npm run build` et le dossier de sortie est `dist`.

Le fichier `frontend/vercel.json` relaie les appels `/api/*` vers `https://stockpilot-api-4jqo.onrender.com`. Cette destination correspond au nom de service prévu dans le plan Render ; la confirmer après création du service.

## Base de données

Configurer `MONGO_URI` uniquement dans les variables secrètes du service Render. La base utilisée par l'application est `stockpilot`. L'application crée ses index et initialise son catalogue de devises au démarrage ; aucune migration manuelle n'est requise ici.

MongoDB doit fonctionner en replica set pour prendre en charge les transactions ACID utilisées par StockPilot. Le cluster MongoDB Atlas configuré pour le projet doit être utilisé via son URI de connexion.

## Important

- Le plan Render est préparé mais aucun service n'a encore été créé ni déployé.
- Ne pas déployer la branche de préparation en production avant validation du build et des variables.
- Ne jamais ajouter de fichier `.env`, d'identifiant ou de mot de passe dans Git.
- Le service Render gratuit peut se mettre en veille après une période d'inactivité ; le premier réveil peut être lent.
