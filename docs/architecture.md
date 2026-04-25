# Architecture

## Vue d'ensemble

```mermaid
flowchart LR
    U["Utilisateur / Ops"] --> D["Custom Dashboard"]
    U --> G["Grafana"]
    D --> AD["Anomaly Detector API"]
    AD --> P["Prometheus API"]
    P --> A["FastAPI App (/metrics)"]
    A --> K["Kubernetes"]
    G --> P
    AD --> S["alerts.json + logs + webhook"]
```

## Composants

- `app/`: application FastAPI instrumentée avec Prometheus.
- `anomaly-detector/`: service Python qui interroge Prometheus, applique un modèle hybride de détection et enregistre les alertes.
- `dashboard/`: interface web légère pour exposer l'état global, les anomalies et les recommandations.
- `monitoring/`: provisioning local pour Prometheus et Grafana.
- `k8s/`: manifests pour déployer toute la stack sur un cluster local Kind ou Minikube.

## Flux de données

1. L'application expose `/metrics` au format Prometheus.
2. Prometheus scrape périodiquement l'application.
3. L'anomaly detector interroge l'API Prometheus toutes les 15 secondes.
4. Les anomalies sont évaluées via seuils + z-score.
5. Les alertes sont enregistrées dans `data/alerts.json`, loguées et éventuellement envoyées par webhook.
6. Le dashboard custom interroge l'API du détecteur pour afficher l'état courant.
7. Grafana lit directement Prometheus pour les graphes techniques et les alertes récentes.

## Métriques surveillées

- `app_cpu_usage_percent`
- `app_memory_usage_bytes`
- `http_requests_total`
- `http_request_duration_seconds`
- `app_health_status`

## Stratégie AI

Le modèle `HybridAnomalyModel` combine :

- des seuils absolus pour les cas critiques clairs ;
- une fenêtre glissante d'historique ;
- un calcul de z-score pour détecter les écarts soudains par rapport au comportement habituel.

Cette approche reste légère, explicable, et suffisante pour une démo portfolio DevOps + AI.
