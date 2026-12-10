Projet Full-Stack de la semaine 1 : StockPilot
Nouveau parcours
Niveau débutant → intermédiaire
Projet indépendant

Cette semaine, nous allons travailler sur un projet professionnel qui te permettra d'apprendre plusieurs technologies, de comprendre leur fonctionnement et surtout de développer une compétence essentielle : piloter un agent IA pour construire une véritable application Full-Stack, sans être dépendant de lui pour comprendre le résultat.
1. Le projet : StockPilot






















12














StockPilot : application de gestion de stock pour les petits commerces et entreprises.

Le problème à résoudre : beaucoup de petits commerçants suivent encore leurs marchandises dans des cahiers ou des fichiers Excel. Ils ne savent pas toujours combien de produits leur restent, quelles marchandises se vendent le plus ou quand renouveler leurs stocks.

Nous allons créer une application qui résout ce problème.
Objectifs fonctionnels
L'application devra permettre à un commerçant de :
- Créer un compte et se connecter.
- Enregistrer ses produits.
- Ajouter et retirer des quantités de stock.
- Consulter l'historique des mouvements.
- Recevoir des alertes lorsque le stock est faible.
- Consulter un tableau de bord avec des indicateurs.
- Rechercher et filtrer ses produits.
Exemple de tableau de bord attendu
Produits enregistrés
128


Valeur du stock
2,8 M
FCFA

Stock faible
8


Mouvements du jour
24



Maquette illustrative : les données seront fictives pendant le développement.
2. Technologies que nous allons apprendre
Nous allons volontairement changer d'écosystème par rapport à tes travaux habituels autour de Node.js et PostgreSQL.
Couche	Technologie	Pourquoi ?
Front-end	Vue.js 3 + TypeScript	Comprendre les composants et la réactivité
Interface	HTML5 + CSS3	Maîtriser la structure et la présentation
Back-end	Python + FastAPI	Construire une API moderne
Base de données	MongoDB	Découvrir les bases documentaires
API	REST	Faire communiquer front-end et back-end
Authentification	JWT	Sécuriser les accès
Conteneurisation	Docker	Isoler les services
CI/CD	GitHub Actions	Automatiser les contrôles
Tests	Pytest + Vitest	Vérifier le fonctionnement

Aperçu de l'architecture
Vue.js 3 + TypeScript

Interface utilisateur

HTTPS / JSON – API REST

Python + FastAPI

Logique métier, validation, authentification JWT


MongoDB

Produits, utilisateurs et mouvements de stock


Docker Compose

Orchestration locale des services

GitHub Actions

Tests et intégration continue


3. Cahier des charges
Nous allons construire le MVP en quatre modules.
Module	Fonctionnalités
Authentification	Inscription, connexion, déconnexion
Produits	CRUD, catégories, prix, seuil d'alerte
Stocks	Entrées, sorties, historique
Tableau de bord	Indicateurs, alertes, statistiques

Règles métier à respecter :
1. Un produit ne peut pas avoir une quantité négative.
2. Une sortie de stock ne peut pas dépasser la quantité disponible.
3. Chaque mouvement doit conserver sa date, son type et sa quantité.
4. Un utilisateur ne peut pas consulter les données d'un autre utilisateur.
5. Les mots de passe ne sont jamais enregistrés en clair.
6. Les données reçues par l'API doivent être validées côté serveur.
Nous ne développerons pas la facturation, les paiements ou la gestion multi-entrepôts dans cette première version. Nous voulons terminer un produit fonctionnel plutôt que commencer dix modules.
4. Les notions professionnelles à apprendre
Voici ce que tu dois être capable d'expliquer à la fin.
Notion	Ce que tu dois comprendre
Vue.js	Composants, props, événements, réactivité
TypeScript	Types, interfaces, fonctions
Python	Fonctions, classes, exceptions
FastAPI	Routes, schémas, dépendances
MongoDB	Collections, documents, index
REST	GET, POST, PUT, PATCH, DELETE
JWT	Access tokens, expiration, validation
Docker	Images, conteneurs, volumes, réseaux
CI/CD	Pipeline, tests automatiques, intégration
OWASP	Validation, contrôle d'accès, injections, secrets

Il ne suffit pas que l'agent IA réalise ces éléments. Tu devras être capable d'expliquer pourquoi ils sont présents et comment ils fonctionnent.
5. Feuille de route de la semaine
1. Jour 1 – Comprendre et préparer le projet
   - Découvrir Vue.js, FastAPI et MongoDB.
   - Préparer l'architecture.
   - Créer un nouveau dépôt GitHub.
   - Définir les règles de développement.
   Livrable : architecture et cahier des charges
2. Jour 2 – Construire le front-end
   - Initialiser Vue.js avec TypeScript.
   - Créer le tableau de bord.
   - Concevoir les pages produits et mouvements.
   - Réaliser un affichage responsive.
   Livrable : interface navigable
3. Jour 3 – Construire le back-end
   - Initialiser FastAPI.
   - Comprendre les routes REST.
   - Connecter MongoDB.
   - Créer les opérations CRUD.
   Livrable : API fonctionnelle
4. Jour 4 – Sécurité et authentification
   - Inscription et connexion.
   - Hachage des mots de passe.
   - JWT et protection des routes.
   - Isolation des données par utilisateur.
   Livrable : API sécurisée
5. Jour 5 – Connexion des deux applications
   - Relier Vue.js à FastAPI.
   - Afficher les données réelles de MongoDB.
   - Ajouter les formulaires.
   - Gérer les erreurs et états de chargement.
   Livrable : application Full-Stack fonctionnelle
6. Jour 6 – Qualité et DevOps
   - Tests Pytest et Vitest.
   - Vérification des permissions.
   - Docker Compose.
   - GitHub Actions.
   - Analyse des risques de sécurité.
   Livrable : projet vérifié automatiquement
7. Jour 7 – Présentation professionnelle
   - Finaliser le README.
   - Ajouter les captures d'écran.
   - Enregistrer une démonstration.
   - Expliquer les choix techniques.
   - Présenter honnêtement ton rôle dans le projet.
   Livrable : portfolio GitHub présentable
6. Comment piloter ton agent IA
C'est la partie la plus importante de notre parcours.

Tu vas utiliser ton environnement de développement habituel et ton agent IA, mais tu ne lui donneras pas immédiatement l'ordre de construire toute l'application.

Voici les instructions que tu lui transmettras progressivement.
Prompt 1 – Architecte logiciel
Tu es un architecte logiciel senior spécialisé en Vue.js 3, TypeScript, Python, FastAPI et MongoDB.

Nous développons StockPilot, une application de gestion de stock destinée aux petits commerces.

Ta première mission est uniquement d'analyser le cahier des charges et de proposer une architecture technique complète.

Contraintes :
- Front-end Vue.js 3 avec TypeScript.
- Back-end Python avec FastAPI.
- MongoDB.
- API REST.
- Authentification JWT.
- Docker Compose.
- Tests automatisés.
Ne crée aucun fichier et ne modifie aucun code pour le moment.

Présente :
1. L'architecture des dossiers.
2. Les responsabilités de chaque module.
3. Les modèles de données.
4. Les routes API.
5. Les règles de sécurité.
6. Les dépendances nécessaires.
7. Les risques techniques.
Explique tes choix de manière pédagogique afin qu'un développeur en apprentissage puisse les comprendre.

Attends la validation de l'architecture avant toute implémentation.




Prompt 2 – Développeur front-end
Tu es développeur front-end senior spécialisé en Vue.js 3 et TypeScript.

Implémente uniquement le front-end de StockPilot conformément à l'architecture validée.

Exigences :
- Interface professionnelle et responsive.
- Tableau de bord.
- Gestion des produits.
- Gestion des mouvements de stock.
- Pages de connexion et d'inscription.
- Composants réutilisables.
- Gestion des états de chargement et des erreurs.
- Accessibilité et validation des formulaires.
Utilise des données fictives provisoires, sans prétendre que l'API est déjà connectée.

N'implémente pas le back-end et ne modifie aucune base de données.

Avant chaque étape, explique les fichiers concernés et leur responsabilité.

À la fin, lance les vérifications disponibles et présente les résultats.




Prompt 3 – Développeur back-end
Tu es développeur back-end senior spécialisé en Python et FastAPI.

Implémente l'API REST de StockPilot avec MongoDB.

Fonctionnalités :
- Authentification et gestion des utilisateurs.
- CRUD des produits.
- Entrées et sorties de stock.
- Historique des mouvements.
- Seuils d'alerte.
- Isolation des données entre utilisateurs.
Exigences :
- Validation stricte des entrées.
- Hachage sécurisé des mots de passe.
- JWT avec expiration.
- Gestion centralisée des erreurs.
- Contrôle des autorisations côté serveur.
- Documentation OpenAPI.
- Tests automatisés avec Pytest.
Respecte l'architecture validée.

Ne déploie rien et n'utilise aucune base de données réelle ou externe. Utilise uniquement un environnement local de développement et des données fictives.

Explique les décisions techniques et les risques de sécurité.




Prompt 4 – Auditeur qualité et sécurité
Tu es un auditeur senior spécialisé en qualité logicielle, sécurité applicative et DevOps.

Effectue un audit complet de StockPilot.

Vérifie :
1. La qualité et la lisibilité du code.
2. Les erreurs TypeScript et Python.
3. Les tests unitaires et d'intégration.
4. Les permissions et l'isolation des utilisateurs.
5. Les risques OWASP Top 10.
6. La gestion des secrets.
7. La validation des données.
8. La configuration Docker.
9. Le workflow GitHub Actions.
10. La documentation.
Commence par un audit en lecture seule.

Classe les problèmes par criticité, donne des preuves précises et propose un plan de correction.

N'effectue aucune correction, migration de base de données ou opération de déploiement sans autorisation explicite.

Ne déclare jamais un test réussi s'il n'a pas réellement été exécuté.




7. Contrôle qualité et critères de réussite
Pour que ce projet soit valorisable auprès d'un recruteur, il devra passer ces contrôles.
Grille de validation finale
0/13



[ ] Inscription et connexion fonctionnelles
[ ] Un utilisateur ne peut pas consulter les données d'un autre
[ ] Création, modification et suppression de produits
[ ] Entrées et sorties de stock correctes
[ ] Blocage des stocks négatifs
[ ] Historique des mouvements consultable
[ ] Tests front-end et back-end exécutés
[ ] Validation des entrées et protection contre les injections
[ ] Aucun secret exposé dans Git
[ ] Docker Compose fonctionne localement
[ ] GitHub Actions passe avec succès
[ ] README avec architecture, installation et captures
[ ] Démonstration vidéo enregistrée
Réinitialiser la grille
8. Publication GitHub et valorisation professionnelle
Le dépôt final devra contenir :
stockpilot/
├── frontend/
├── backend/
├── docker-compose.yml
├── .github/
│   └── workflows/
├── docs/
│   ├── architecture.md
│   └── screenshots/
├── README.md
└── .gitignore


Dans ton README, il faudra notamment présenter :
- Le problème résolu.
- Les fonctionnalités.
- L'architecture.
- Les technologies utilisées.
- Les instructions d'installation.
- Les captures et la démonstration.
- Les tests et résultats.
- Les limites connues.
- Ton rôle dans la conception, les décisions, le pilotage des agents IA, la revue et la validation.
La transparence est importante : tu ne dois pas présenter du code généré par IA comme du code intégralement écrit manuellement. Tu dois plutôt démontrer que tu sais analyser un besoin, choisir une architecture, guider un agent, contrôler ses résultats et assumer les décisions techniques.

9. Ton bilan de compétences de la semaine
À la fin du projet, nous ferons un bilan sur quatre dimensions :
Dimension	Ce que nous mesurerons
Compréhension	Les technologies que tu peux expliquer
Réalisation	Les fonctionnalités réellement terminées
Pilotage IA	Ta capacité à donner des instructions et contrôler le résultat
Professionnalisme	Tests, sécurité, documentation et GitHub

Nous identifierons aussi les points à renforcer avant de passer à la suite.

Progression de difficulté envisagée :
- Semaine 1 : Vue.js + Python + MongoDB.
- Semaine 2 : Angular + Java/Spring Boot + PostgreSQL.
- Semaine 3 : React + .NET + SQL Server.
- Semaine 4 : Node.js + microservices + communication REST/SOAP.
- Semaines suivantes : Oracle, sécurité avancée, OAuth 2.0, Kubernetes, CI/CD et projets d'intégration plus complexes.
Ce programme évoluera selon tes résultats : nous n'avancerons pas simplement parce qu'une semaine est terminée.

Notre objectif final : te faire évoluer vers un profil de développeur Full-Stack capable de concevoir, comprendre, auditer et livrer des applications professionnelles en utilisant efficacement l'intelligence artificielle.