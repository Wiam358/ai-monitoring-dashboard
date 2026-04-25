# AI Monitoring Dashboard

Projet DevOps + AI conçu pour démontrer une chaîne complète de monitoring intelligent sur une application déployée sur Kubernetes.

Le projet combine :

- une application FastAPI instrumentée pour Prometheus ;
- une stack d'observabilité avec Prometheus et Grafana ;
- un service Python d'anomaly detection ;
- un dashboard web custom pour visualiser l'état global, les alertes et les recommandations ;
- des manifests Kubernetes prêts pour Kind ou Minikube ;
- une stack Docker Compose pour les tests locaux rapides.

## Objectifs

- Monitorer l'état d'une application déployée sur Kubernetes.
- Collecter CPU, RAM, requêtes HTTP, erreurs, latence et état de santé.
- Détecter automatiquement les anomalies à partir des métriques Prometheus.
- Générer des alertes avec niveau de gravité et recommandations.
- Présenter le tout dans une interface claire, exploitable dans un portfolio DevOps + AI.

## Architecture

Voir le détail dans [docs/architecture.md](./docs/architecture.md).

### Composants

- `app/`: application monitorée avec endpoints `/`, `/health`, `/api/data`, `/metrics`, `/stress/cpu`, `/stress/memory`, `/simulate/errors`
- `anomaly-detector/`: service FastAPI qui interroge Prometheus toutes les 15 secondes et détecte les anomalies
- `dashboard/`: dashboard custom HTML/CSS/JavaScript
- `monitoring/`: provisioning local Prometheus + Grafana
- `k8s/`: manifests Kubernetes
- `data/`: stockage local des alertes au format JSON

## Technologies utilisées

- Python 3.11
- FastAPI
- Prometheus
- Grafana
- Docker / Docker Compose
- Kubernetes
- Kind ou Minikube
- JavaScript, HTML, CSS
- Détection d'anomalies par modèle hybride seuils + z-score

## Structure du projet

```text
ai-monitoring-dashboard/
├── app/
├── anomaly-detector/
├── dashboard/
├── data/
├── docs/
├── k8s/
├── monitoring/
├── docker-compose.yml
└── README.md
```

## Installation locale avec Docker Compose

### 1. Construire et lancer la stack

```bash
docker compose up --build
```

### 2. Services disponibles

- Application monitorée: `http://localhost:8000`
- Prometheus: `http://localhost:9090`
- Grafana: `http://localhost:3000`
- Anomaly Detector API: `http://localhost:8100`
- Custom Dashboard: `http://localhost:8080`

### 3. Identifiants Grafana

- user: `admin`
- password: `admin123`

## Endpoints principaux

### Application monitorée

- `GET /`
- `GET /health`
- `GET /api/data`
- `GET /metrics`
- `POST /stress/cpu?duration=30&workers=2`
- `POST /stress/memory?size_mb=256&duration=30`
- `POST /simulate/errors?status_code=500&message=demo`

### Anomaly Detector

- `GET /`
- `GET /health`
- `GET /snapshot`
- `GET /alerts`
- `GET /alerts/latest`
- `GET /status`

## Déploiement Kubernetes

### 1. Préparer le cluster

Avec Kind :

```bash
kind create cluster --name ai-monitoring
```

Ou avec Minikube :

```bash
minikube start
```

### 2. Construire les images

```bash
docker build -t ai-monitoring-app:latest ./app
docker build -t ai-monitoring-anomaly-detector:latest ./anomaly-detector
docker build -t ai-monitoring-dashboard-ui:latest ./dashboard
```

Pour Kind, charger les images dans le cluster :

```bash
kind load docker-image ai-monitoring-app:latest --name ai-monitoring
kind load docker-image ai-monitoring-anomaly-detector:latest --name ai-monitoring
kind load docker-image ai-monitoring-dashboard-ui:latest --name ai-monitoring
```

### 3. Déployer les manifests

```bash
kubectl apply -f k8s/namespace.yaml
kubectl apply -f k8s/prometheus-config.yaml
kubectl apply -f k8s/grafana-config.yaml
kubectl apply -f k8s/app-deployment.yaml
kubectl apply -f k8s/app-service.yaml
kubectl apply -f k8s/prometheus-deployment.yaml
kubectl apply -f k8s/grafana-deployment.yaml
kubectl apply -f k8s/anomaly-detector-deployment.yaml
kubectl apply -f k8s/dashboard-deployment.yaml
```

### 4. Vérifier les pods

```bash
kubectl get pods -n ai-monitoring
kubectl get svc -n ai-monitoring
```

### 5. Port-forward utile

```bash
kubectl port-forward -n ai-monitoring service/prometheus-service 9090:9090
kubectl port-forward -n ai-monitoring service/grafana-service 3000:3000
kubectl port-forward -n ai-monitoring service/anomaly-detector-service 8100:8100
kubectl port-forward -n ai-monitoring service/dashboard-service 8080:80
kubectl port-forward -n ai-monitoring service/app-service 8000:8000
```

## Comment lancer Prometheus

### En local

```bash
docker compose up prometheus
```

### En Kubernetes

```bash
kubectl apply -f k8s/prometheus-config.yaml
kubectl apply -f k8s/prometheus-deployment.yaml
kubectl port-forward -n ai-monitoring service/prometheus-service 9090:9090
```

## Comment lancer Grafana

### En local

```bash
docker compose up grafana
```

### En Kubernetes

```bash
kubectl apply -f k8s/grafana-config.yaml
kubectl apply -f k8s/grafana-deployment.yaml
kubectl port-forward -n ai-monitoring service/grafana-service 3000:3000
```

Le dashboard Grafana est provisionné automatiquement avec :

- CPU
- RAM
- nombre total de requêtes
- taux d'erreurs
- temps de réponse moyen
- état de santé
- alertes récentes

## Partie AI / détection d'anomalies

Le service `anomaly-detector` utilise un modèle hybride :

- seuils absolus pour les cas critiques
- fenêtre glissante d'historique
- z-score pour repérer les écarts anormaux

### Anomalies surveillées

- CPU trop élevé
- mémoire trop élevée
- hausse du temps de réponse
- montée du taux d'erreur
- chute du taux de requêtes
- application indisponible ou unhealthy

### Exemple d'alerte

```text
cpu_usage_percent anomaly detected: 92.0%. Severity: high.
Recommendation: Check pod scaling or resource limits.
```

### Sorties des alertes

- console
- fichier JSON `data/alerts.json`
- fichier de log
- webhook optionnel via la variable `WEBHOOK_URL`

## Dashboard custom

Le dashboard web custom affiche :

- état global du système
- métriques principales
- dernières anomalies
- historique des alertes
- recommandations générées

Au premier chargement, renseigner l'URL de l'API `anomaly-detector`, par exemple :

```text
http://localhost:8100
```

## Tester les anomalies

### Générer de la charge CPU

```bash
curl -X POST "http://localhost:8000/stress/cpu?duration=45&workers=4"
```

### Générer de la pression mémoire

```bash
curl -X POST "http://localhost:8000/stress/memory?size_mb=384&duration=45"
```

### Simuler des erreurs HTTP

```bash
curl -X POST "http://localhost:8000/simulate/errors?status_code=500&message=test"
```

### Créer du trafic

```bash
curl "http://localhost:8000/api/data"
```

Répéter la commande plusieurs fois pour nourrir Prometheus, puis observer :

- Grafana pour les graphes
- `http://localhost:8100/alerts` pour les anomalies détectées
- `http://localhost:8080` pour le dashboard custom

## Commandes Docker utiles

```bash
docker compose up --build
docker compose down
docker compose logs -f anomaly-detector
docker compose logs -f app
docker compose ps
```

## Commandes Kubernetes utiles

```bash
kubectl get all -n ai-monitoring
kubectl describe pod <pod-name> -n ai-monitoring
kubectl logs deployment/anomaly-detector -n ai-monitoring
kubectl logs deployment/monitored-app -n ai-monitoring
kubectl delete namespace ai-monitoring
```

## Captures d'écran

À ajouter plus tard :

- dashboard Grafana
- dashboard custom
- Prometheus targets
- détection d'une anomalie CPU
- historique d'alertes

## Idées d'amélioration

- remplacer le modèle actuel par Isolation Forest
- stocker les alertes dans PostgreSQL ou MongoDB
- ajouter Slack ou Discord avec format enrichi
- intégrer Alertmanager
- ajouter Helm chart
- brancher CI/CD GitHub Actions
- ajouter tests unitaires et tests d'intégration

## Résultat portfolio

Ce projet montre concrètement :

- monitoring cloud-native
- instrumentation Prometheus
- visualisation Grafana
- déploiement Kubernetes
- détection d'anomalies en Python
- automatisation des alertes
- documentation structurée
