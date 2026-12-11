#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm repo add grafana https://grafana.github.io/helm-charts
helm repo add metrics-server https://kubernetes-sigs.github.io/metrics-server/
helm repo update
kubectl create namespace monitoring --dry-run=client -o yaml | kubectl apply -f -
kubectl create namespace oficina --dry-run=client -o yaml | kubectl apply -f -
kubectl apply -f monitoring/storage.yaml
# Cria senha aleatória apenas na primeira instalação; não imprime nem redefine senha existente.
if ! kubectl -n monitoring get secret grafana-admin >/dev/null 2>&1; then
  python3 -c 'import json,secrets,base64; print(json.dumps({"apiVersion":"v1","kind":"Secret","metadata":{"name":"grafana-admin","namespace":"monitoring"},"data":{"username":base64.b64encode(b"admin").decode(),"password":base64.b64encode(secrets.token_urlsafe(32).encode()).decode()}}))' | kubectl apply -f -
fi
helm upgrade --install metrics-server metrics-server/metrics-server --version 3.12.2 -n kube-system --wait --timeout 5m
helm upgrade --install monitoring prometheus-community/kube-prometheus-stack --version 69.8.2 -n monitoring -f monitoring/prometheus-values.yaml --wait --timeout 10m
helm upgrade --install loki grafana/loki --version 6.30.1 -n monitoring -f monitoring/loki-values.yaml --wait --timeout 10m
helm upgrade --install tempo grafana/tempo --version 1.21.1 -n monitoring -f monitoring/tempo-values.yaml --wait --timeout 5m
helm upgrade --install alloy grafana/alloy --version 0.12.5 -n monitoring -f monitoring/alloy-values.yaml --wait --timeout 5m
kubectl apply -f monitoring/oficina.yaml
kubectl -n monitoring create configmap oficina-dashboard --from-file=oficina.json=monitoring/dashboard.json --dry-run=client -o yaml | kubectl apply -f -
kubectl -n monitoring label configmap oficina-dashboard grafana_dashboard=1 --overwrite
