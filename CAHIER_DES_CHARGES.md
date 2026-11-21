# STOCKPILOT
## Cahier des charges fonctionnel et technique – Version 1.0

### 1. Présentation du projet

StockPilot est une application web de gestion de stock destinée aux petits commerces, boutiques et petites entreprises.

L'objectif est de permettre aux commerçants de gérer leurs produits, suivre les mouvements de marchandises, surveiller leurs quantités disponibles et anticiper les ruptures de stock.

L'application doit être simple à utiliser, sécurisée, responsive et évolutive.

### 2. Objectifs

- Digitaliser la gestion des stocks.
- Réduire les erreurs de suivi manuel.
- Connaître les quantités disponibles en temps réel.
- Tracer chaque entrée et sortie de marchandises.
- Identifier rapidement les produits en rupture ou en stock faible.
- Fournir des indicateurs utiles à la prise de décision.

### 3. Utilisateurs

Version initiale : deux profils.

**Administrateur du compte**
- Accéder au tableau de bord.
- Gérer les produits.
- Gérer les catégories.
- Enregistrer les entrées et sorties.
- Consulter l'historique.
- Configurer les seuils d'alerte.

**Utilisateur du compte**
- Consulter les produits autorisés.
- Consulter les stocks.
- Enregistrer les mouvements si les permissions le permettent.

Chaque utilisateur appartient à un compte commercial. Les données d'un compte ne doivent jamais être accessibles à un autre compte.

### 4. Fonctionnalités

#### 4.1 Authentification
- Inscription.
- Connexion.
- Déconnexion.
- Hachage des mots de passe.
- Authentification JWT.
- Expiration des jetons.
- Protection des routes privées.

#### 4.2 Gestion des produits

Chaque produit possède :
- Un identifiant unique.
- Un nom.
- Une description facultative.
- Une référence SKU unique par compte.
- Une catégorie.
- Un prix d'achat.
- Un prix de vente.
- Une quantité disponible.
- Un seuil minimal d'alerte.
- Une date de création.
- Une date de dernière modification.

Opérations :
- Ajouter un produit.
- Consulter un produit.
- Modifier un produit.
- Supprimer ou désactiver un produit.
- Rechercher et filtrer les produits.

#### 4.3 Gestion des catégories
- Créer une catégorie.
- Modifier une catégorie.
- Consulter les catégories.
- Supprimer une catégorie si elle n'est pas utilisée.

#### 4.4 Gestion des mouvements de stock

Deux types de mouvements :

**Entrée**
- Réception de marchandises.
- Ajout de quantités.
- Motif facultatif.

**Sortie**
- Vente.
- Perte ou détérioration.
- Retrait manuel autorisé.
- Motif obligatoire.

Chaque mouvement contient :
- Un identifiant.
- Le produit concerné.
- Le type de mouvement.
- La quantité.
- La quantité avant mouvement.
- La quantité après mouvement.
- Le motif.
- L'utilisateur responsable.
- La date et l'heure.

Les mouvements sont historisés et ne peuvent pas être modifiés ou supprimés directement par les utilisateurs dans le MVP.

#### 4.5 Alertes de stock

L'application doit :
- Détecter les produits dont le stock atteint ou passe sous le seuil minimal.
- Afficher les produits concernés.
- Identifier les produits en rupture.
- Actualiser les alertes après chaque mouvement.

#### 4.6 Tableau de bord

Afficher :
- Nombre total de produits.
- Nombre de catégories.
- Valeur estimée du stock au prix d'achat.
- Nombre de produits en stock faible.
- Nombre de produits en rupture.
- Nombre de mouvements du jour.
- Liste des derniers mouvements.

Les indicateurs doivent provenir des données réelles de l'application.

### 5. Règles métier

1. Une quantité ne peut jamais être négative.
2. Une sortie ne peut pas dépasser le stock disponible.
3. Un mouvement doit être enregistré de manière atomique avec la mise à jour du stock.
4. Chaque mouvement doit être associé à un utilisateur et à un compte commercial.
5. Un utilisateur ne peut pas accéder aux données d'un autre compte.
6. Les SKU doivent être uniques dans un même compte.
7. Les quantités doivent être des nombres entiers strictement positifs.
8. Les prix doivent être positifs ou nuls.
9. Un produit ayant des mouvements historiques ne doit pas être supprimé physiquement.
10. Toute opération sensible doit être contrôlée côté serveur.

### 6. Architecture technique

**Front-end**
- Vue.js 3.
- TypeScript.
- Composition API.
- Vue Router.
- Pinia pour l'état partagé.
- Axios ou Fetch API pour les appels HTTP.
- CSS3 responsive.

**Back-end**
- Python.
- FastAPI.
- Pydantic pour la validation.
- Architecture modulaire.
- Documentation OpenAPI.

**Base de données**
- MongoDB.
- Modélisation des utilisateurs, comptes, produits, catégories et mouvements.
- Index adaptés aux recherches.
- Transactions lorsque disponibles pour garantir la cohérence des stocks.

**Communication**
- API REST.
- Format JSON.
- Codes HTTP appropriés.
- Gestion uniforme des erreurs.

### 7. Modèle de données

Collections principales :

**accounts**
- _id
- name
- created_at

**users**
- _id
- account_id
- full_name
- email
- password_hash
- role
- created_at

**categories**
- _id
- account_id
- name
- created_at

**products**
- _id
- account_id
- category_id
- name
- sku
- description
- purchase_price
- selling_price
- quantity
- minimum_quantity
- created_at
- updated_at

**stock_movements**
- _id
- account_id
- product_id
- user_id
- movement_type
- quantity
- previous_quantity
- new_quantity
- reason
- created_at

Les identifiants et relations doivent être validés côté serveur.

### 8. API REST prévisionnelle

Authentification :
- POST /api/auth/register
- POST /api/auth/login
- GET /api/auth/me

Produits :
- GET /api/products
- POST /api/products
- GET /api/products/{id}
- PUT /api/products/{id}
- DELETE /api/products/{id}

Catégories :
- GET /api/categories
- POST /api/categories
- PUT /api/categories/{id}
- DELETE /api/categories/{id}

Stocks :
- POST /api/stock-movements
- GET /api/stock-movements
- GET /api/stock-movements/{id}

Tableau de bord :
- GET /api/dashboard/summary
- GET /api/dashboard/low-stock

Les routes devront appliquer les permissions et contrôles d'accès appropriés.

### 9. Sécurité

Respecter les bonnes pratiques OWASP :

- Hachage des mots de passe avec Argon2id ou bcrypt.
- Protection des routes privées.
- Vérification des permissions côté serveur.
- Validation stricte des données.
- Protection contre les injections.
- Gestion sécurisée des JWT.
- Configuration CORS restrictive.
- Secrets dans des variables d'environnement.
- Absence de secrets dans Git.
- Limitation des tentatives de connexion.
- Gestion des erreurs sans exposition d'informations sensibles.

### 10. Tests et qualité

Back-end :
- Pytest.
- Tests des routes.
- Tests des règles métier.
- Tests des permissions.
- Tests d'isolation entre comptes.

Front-end :
- Vitest.
- Tests des composants.
- Tests des formulaires.
- Tests des interactions.

Qualité générale :
- Revue du code.
- Gestion des erreurs.
- Vérification des dépendances.
- Documentation technique.
- Vérification des résultats réels des tests.

### 11. DevOps

- Git pour le versionnement.
- GitHub pour héberger le dépôt.
- Docker pour les conteneurs.
- Docker Compose pour l'environnement local.
- GitHub Actions pour automatiser les tests et contrôles.

Aucun déploiement en production n'est inclus dans le périmètre initial.

### 12. Interface utilisateur

L'application doit comporter :
- Une page de connexion.
- Une page d'inscription.
- Un tableau de bord.
- Une page Produits.
- Une page Catégories.
- Une page Mouvements de stock.
- Une page Historique.
- Une page Paramètres.

L'interface doit être professionnelle, claire, responsive et accessible sur ordinateur, tablette et mobile.

### 13. Hors périmètre du MVP

Les fonctionnalités suivantes ne sont pas prévues pour cette première version :
- Paiements en ligne.
- Facturation.
- Comptabilité.
- Gestion multi-entrepôts.
- Application mobile native.
- Notifications SMS.
- Intégration avec des logiciels externes.

### 14. Livrables attendus

1. Code source complet.
2. Front-end fonctionnel.
3. API REST fonctionnelle.
4. Base MongoDB locale de développement.
5. Authentification sécurisée.
6. Tests automatisés.
7. Configuration Docker.
8. Pipeline GitHub Actions.
9. Documentation README.
10. Documentation de l'architecture.
11. Captures d'écran.
12. Vidéo de démonstration.

### 15. Conditions de validation

Le projet sera considéré comme terminé lorsque :
- Toutes les fonctionnalités du MVP seront opérationnelles.
- Les règles métier seront respectées.
- Les tests essentiels seront réussis.
- Les données seront isolées entre comptes.
- L'application fonctionnera dans son environnement Docker local.
- La documentation permettra à un autre développeur de l'installer.
- Les limites et les risques connus seront documentés.

### 16. Méthode de travail

Le développement sera réalisé avec l'assistance d'agents IA sous la supervision du développeur responsable.

L'agent doit :
- Analyser avant d'implémenter.
- Expliquer ses choix techniques.
- Respecter le cahier des charges.
- Travailler par étapes validées.
- Signaler ses incertitudes.
- Exécuter les tests réellement disponibles.
- Ne jamais effectuer de déploiement ou de modification sensible sans autorisation explicite.

Le développeur conserve la responsabilité des choix d'architecture, de la validation du code, de la sécurité et de la livraison.