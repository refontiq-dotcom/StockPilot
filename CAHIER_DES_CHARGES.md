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


#design:
Pour **StockPilot**, nous avons déjà défini les fonctionnalités et les quatre indicateurs principaux du tableau de bord, mais nous n'avons pas encore arrêté officiellement sa direction artistique.

Je te propose un design **SaaS moderne de gestion de stock**, professionnel, épuré et facile à utiliser pour un commerçant qui n'est pas forcément à l'aise avec l'informatique.

L'objectif : en quelques secondes, l'utilisateur doit savoir ce qu'il possède en stock, ce qui manque et ce qui a bougé dans sa boutique.

## **1. Direction artistique proposée**

**Palette proposée**

- Bleu nuit : structure et navigation.
- Bleu vif : actions principales et éléments actifs.
- Gris très clair : arrière-plans.
- Blanc : cartes et surfaces.
- Vert : stock normal.
- Rouge : rupture et alertes critiques.

* **Style :** minimaliste, lumineux, professionnel.
* **Typographie :** Inter.
* **Formes :** cartes légèrement arrondies, bordures fines, ombres discrètes.
* **Icônes :** Lucide.
* **Thème :** clair par défaut ; mode sombre à prévoir.
* **Responsive :** ordinateur, tablette et téléphone.

## **2. Maquette fonctionnelle du tableau de bord**

Voici comment je vois l'écran principal :

**StockPilot**

**MENU**

**Accueil**

Produits

Catégories

Mouvements

Rapports

Paramètres

# **Bonjour !**

Voici la situation de votre stock aujourd'hui.

# **248**

Produits enregistrés

# **3,8 M**

Valeur du stock

# **12**

Stock faible

# **18**

Mouvements du jour

**Alertes de stock**

12 produits à réapprovisionner

À surveiller

Exemple de visualisation uniquement

**Derniers mouvements**

Riz parfumé 25 kg

Entrée

**+20**

Huile 5 L

Sortie

**-3**

Sucre 1 kg

Entrée

**+15**

Maquette conceptuelle du tableau de bord desktop, avec données fictives. Ce n'est pas encore une interface développée.

## **3. Les autres écrans du projet**

Je propose cette organisation :

[Inventory Management Web App](https://images.openai.com/static-rsc-4/5YdGturrwcrd9kbeQh0T04jv_TzV4p8Ij5gSeQ02mY7pKkEybAEeDNW15GdAjaw6hClPpyJEbYtUyatvgrOLkZPBQIO9_o0lk5K2XLOk-ONOgntSuMlUDbKnHW1WmrE43OcZBHyzVmCTJPdNwrd0-4vy0TALDDxiI0ScNud_xUk?purpose=inline)

**Produits**

Liste des produits, recherche, filtres, SKU, prix, quantité disponible, seuil minimal et état du stock.

[Un meilleur contrôle des stocks grâce à l’utilisation de codes-barres](https://images.openai.com/static-rsc-4/giRoUMmpGe9YPmzj_l7pUOBIt0hLOEQ-qC1aK0wE2s2GjS8RK7rbyLqC3ac5rGPUOhxKFtWZ3LPbHkhDEns1N01hpv3hgZdftPYnDxwIk5qKgJdN_Li5puvcwGYDt3Hf81uu36EZ9bMB8rpFCwKOuhPKmCj08QqrdjrVAHsIoZU?purpose=inline)

**Mouvements de stock**

Enregistrement d'une entrée ou sortie, motif, quantité et historique consultable.

[Inventory Management SaaS Dashboard UI/UX Design by Musemind SaaS for Musemind on Dribbble](https://images.openai.com/static-rsc-4/MwrLYINm3NuKDtkI9Fwz0d2_2YTYjtZFW8D-ABVxOZ8eUI-LkX9ZymRNHQ4fNxOCbiR69QVvyIfTZBUix8TqLDgaGwRql7bdQ5_FiTNO2ZeOVEDcrDv7slZqI0ke4hTRoio60_Ue-V71eS3J09bzm1IRGCbrvwpnqIMrOJZImvc?purpose=inline)

**Catégories**

Organisation des produits par famille, création et modification des catégories.

**Paramètres**

Profil, compte commercial, gestion des utilisateurs et rôles.

## **4. Références visuelles à consulter**

Voici trois pistes intéressantes pour guider la conception :

- [Dribbble – Inventory Management Dashboard](https://dribbble.com/search/inventory-management-dashboard?utm_source=chatgpt.com) : inspiration générale pour les tableaux de bord de stock.
- [Dribbble – Dashboard Inventory Management](https://dribbble.com/search/dashboard-inventory-management?utm_source=chatgpt.com) : cartes statistiques, graphiques et hiérarchie visuelle.
- [Dribbble – Inventory Management UI](https://dribbble.com/search/inventory-management-ui?utm_source=chatgpt.com) : pages produits, tableaux et interfaces de gestion.

Ces références servent d'inspiration, pas de modèles à copier.

## **5. Ce que je recommande pour StockPilot**

Je retiendrais un produit qui ressemble à un véritable logiciel SaaS commercialisable, et non à un simple exercice scolaire :

- Interface professionnelle et moderne.
- Navigation latérale simple.
- Tableau de bord informatif sans surcharge.
- Tableaux avec recherche, filtres et pagination.
- Formulaires faciles à comprendre.
- Alertes visuelles immédiatement reconnaissables.
- Interface responsive.
- Français comme langue initiale.

**Une précision importante :** les quatre indicateurs du tableau de bord sont déjà prévus dans notre cahier des charges ; les couleurs, la typographie et la mise en page restent des propositions à valider.&#x20;

Je te propose de retenir cette direction artistique comme référence officielle de StockPilot, puis de préparer un brief UI/UX complet à transmettre à l'agent avant l'implémentation du frontend.