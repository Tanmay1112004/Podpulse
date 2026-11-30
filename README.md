# PodPulse

**Make Kubernetes traffic visible.** PodPulse is a lightweight Flask dashboard that shows which pod handled each request, how traffic is distributed across replicas, and what the responding container reports about its health.

It is designed as a small, explainable portfolio project: build a container, publish it to Amazon ECR Public, deploy replicas to Amazon EKS, and observe the service through its load balancer.

## Screenshots

The screenshots below show PodPulse running in Kubernetes, including the live pod response, traffic distribution, container health, traffic generator, and recent request history.

### Dashboard overview

![PodPulse dashboard showing the live cluster view and request summary](screenshots/01-dashboard-overview.png)

### Replica traffic and pod health

![PodPulse traffic distribution across three pods and container health metrics](screenshots/02-cluster-signals.png)

### Traffic generator and recent activity

![PodPulse traffic generator, kubectl commands, and recent requests](screenshots/03-traffic-generator.png)

### Recent request history

![PodPulse recent requests showing pod names, latency, and UTC response times](screenshots/04-recent-requests.png)

## What it demonstrates

- **Container delivery:** Docker image build and ECR Public image publishing.
- **Kubernetes service discovery:** a `LoadBalancer` Service routes requests to matching pods.
- **Replica behavior:** traffic bursts make the set of observed pod names and their request share visible.
- **Health checks and recovery:** `/health` is used by Kubernetes probes; the dashboard includes an optional pod-recovery demo when running in Kubernetes.
- **Runtime visibility:** pod, node, namespace, IP, version, uptime, memory, and system load are shown when available.
- **Operational signals:** `/metrics` exposes basic Prometheus text-format counters.
- **Browser-side request analytics:** session request count, average observed round-trip latency, recent activity, and CSV export.

> Replica counts in the dashboard are based on pods that have answered requests from this browser session. They are an observation of service traffic, not a Kubernetes inventory. Memory and load values are reported by the responding container and depend on the host's available OS metrics.

## Architecture

```text
Browser
  ├── Dashboard and request analytics
  └── HTTP requests
        ↓
AWS Load Balancer → Kubernetes Service → PodPulse replicas
                                         ├── /api/info
                                         ├── /api/stats
                                         ├── /health
                                         └── /metrics

Docker build → Amazon ECR Public → Amazon EKS
```

The Kubernetes manifests are in [`manifest/`](manifest/). The ReplicaSet defaults to three replicas; update the container image in `manifest/replicaset.yml` to your published ECR Public image before applying it.

## Run locally

Requirements: Python 3.10+.

```bash
python -m venv .venv
# Activate the virtual environment for your platform, then:
python -m pip install -r requirements.txt
python app.py
```

Open [http://localhost:5000](http://localhost:5000). Local development does not enable the pod-recovery demo because it is intended to be used inside Kubernetes.

## Run with Docker

```bash
docker build -t podpulse:local .
docker run --rm -p 5000:5000 podpulse:local
```

Open [http://localhost:5000](http://localhost:5000). The page and API are served by the same container.

## Publish to Amazon ECR Public

Create an ECR Public repository in `us-east-1` (AWS Console or AWS CLI), then substitute your registry alias:

```bash
aws ecr-public create-repository --repository-name podpulse --region us-east-1
aws ecr-public get-login-password --region us-east-1 |
  docker login --username AWS --password-stdin public.ecr.aws
docker build -t podpulse:latest .
docker tag podpulse:latest public.ecr.aws/<registry-alias>/podpulse:latest
docker push public.ecr.aws/<registry-alias>/podpulse:latest
```

Update the `image` value in `manifest/replicaset.yml` to the pushed image URI. The ECR Public repository must exist before pushing.

## Deploy to Amazon EKS

Configure `kubectl` for your EKS cluster, update the image as above, and apply the manifests:

```bash
kubectl apply -f manifest/replicaset.yml
kubectl apply -f manifest/services.yml
kubectl rollout status rs/podpulse-rs
kubectl get pods -l app=podpulse -o wide
kubectl get svc podpulse-svc
```

Open the address in the `EXTERNAL-IP` column of `podpulse-svc` in a browser. Cloud load balancer provisioning can take a few minutes. The ReplicaSet configures three replicas, readiness and liveness probes, resource requests and limits, and pod metadata through the Downward API.

Useful cluster checks:

```bash
kubectl get pods -l app=podpulse -w
kubectl scale rs podpulse-rs --replicas=5
kubectl logs -l app=podpulse --tail=20
```

Scaling back to three replicas:

```bash
kubectl scale rs podpulse-rs --replicas=3
```

## HTTP endpoints

| Endpoint | Purpose |
|---|---|
| `/` | Responsive PodPulse dashboard |
| `/api/info` | Responding pod identity, runtime metadata, and uptime |
| `/api/stats` | Available container/host memory and one-minute system load |
| `/health` | Lightweight health-probe response |
| `/metrics` | Basic Prometheus text-format request and uptime counters |
| `POST /api/crash` | Optional recovery demonstration; available only when Kubernetes is detected |

## Suggested resume bullets

- Built and containerized a Flask observability dashboard, published its image to Amazon ECR Public, and deployed a three-replica workload on Amazon EKS behind a Kubernetes LoadBalancer Service.
- Implemented Kubernetes health probes, resource requests and limits, and pod metadata injection; visualized request distribution, runtime signals, and replica recovery in a responsive dashboard.
- Added request-burst testing, browser-observed latency summaries, recent activity, CSV export, and health/metrics endpoints to make cluster behavior demonstrable.
