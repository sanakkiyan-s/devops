# Resilient Webserver

[![Build Status](https://img.shields.io/badge/build-passing-brightgreen)](https://jenkins.example.com)
[![Docker](https://img.shields.io/badge/docker-ready-blue)](https://hub.docker.com)
[![Kubernetes](https://img.shields.io/badge/kubernetes-1.28+-blue)](https://kubernetes.io)

A **production-ready, enterprise-grade** Flask webserver demonstrating senior-level DevOps practices including:

- 🚀 **High Availability** - HPA, PDB, pod anti-affinity
- 📊 **Observability** - Prometheus metrics, structured JSON logging
- 🔒 **Security** - Non-root containers, NetworkPolicy, read-only filesystem
- 🔄 **CI/CD** - Jenkins pipeline with ECR and EKS deployment
- ⎈ **Kubernetes Native** - ConfigMaps, graceful shutdown

## 📁 Project Structure

```
resilient-webserver/
├── Jenkinsfile                     # CI/CD pipeline (Jenkins)
└── medify/resilient-webserver/
    ├── Dockerfile                  # Multi-stage, security-hardened
    ├── .dockerignore
    ├── monitor.sh                  # Health monitoring with alerting
    ├── src/
    │   ├── app.py                  # Flask app with metrics/logging
    │   ├── config.py               # Environment configuration
    │   └── requirements.txt
    ├── k8s/                        # Raw Kubernetes manifests
    │   ├── deployment.yaml
    │   ├── service.yaml
    │   ├── ingress.yaml
    │   ├── configmap.yaml
    │   ├── hpa.yaml
    │   ├── pdb.yaml
    │   ├── networkpolicy.yaml
    │   └── servicemonitor.yaml
```

## 🚀 Quick Start

### Local Development

```bash
# Install dependencies
cd medify/resilient-webserver/src
pip install -r requirements.txt

# Run locally
python app.py
```

### Docker

```bash
# Build image
cd medify/resilient-webserver
docker build -t resilient-webserver:latest .

# Run container
docker run -d -p 3000:3000 \
  -e ENVIRONMENT=development \
  -e LOG_LEVEL=DEBUG \
  resilient-webserver:latest

# Test endpoints
curl http://localhost:3000/health
curl http://localhost:3000/ready
curl http://localhost:3000/metrics
```

### Kubernetes

```bash
# Deploy to staging
kubectl apply -f k8s/

# For production, ensure you update replicas/resources in deployment.yaml
```

## 📡 API Endpoints

| Endpoint | Description | Use Case |
|----------|-------------|----------|
| `GET /` | Main endpoint | Application response |
| `GET /health` | Liveness probe | K8s liveness check |
| `GET /ready` | Readiness probe | K8s readiness check |
| `GET /metrics` | Prometheus metrics | Monitoring/alerting |

## ⚙️ Configuration

All configuration via environment variables:

| Variable | Default | Description |
|----------|---------|-------------|
| `APP_NAME` | resilient-webserver | Application name |
| `APP_VERSION` | 1.0.0 | Application version |
| `ENVIRONMENT` | development | Environment (development/staging/production) |
| `PORT` | 3000 | HTTP port |
| `LOG_LEVEL` | INFO | Logging level |
| `LOG_FORMAT` | json | Log format (json/text) |
| `METRICS_ENABLED` | true | Enable Prometheus metrics |

## 🔒 Security Features

- **Non-root user** (UID 1000)
- **Read-only root filesystem**
- **Dropped all Linux capabilities**
- **NetworkPolicy** restricting ingress/egress
- **Security headers** (X-Content-Type-Options, X-Frame-Options, etc.)

## 📊 Observability

### Prometheus Metrics

- `http_requests_total` - Request count by method/endpoint/status
- `http_request_duration_seconds` - Latency histogram
- `http_requests_in_progress` - Active connections gauge
- `app_info` - Application metadata

### Structured Logging

All logs in JSON format with:
- Timestamp, level, message
- Request ID for tracing
- Response time, status code
- Service metadata

## 🔄 CI/CD Pipeline (Jenkins)

The Jenkinsfile provides:

1. **Lint & Test** - Python linting with flake8
2. **Build** - Docker image with version tags
3. **Security Scan** - Trivy vulnerability scanning
4. **Push** - AWS ECR registry
5. **Deploy** - Apply K8s manifests (staging/production)

### Required Jenkins Credentials

- `aws-credentials` - AWS IAM credentials (ECR + EKS access)
- `AWS_ACCOUNT_ID` - Environment variable

## 📈 Scaling

### Horizontal Pod Autoscaler

- **Min replicas**: 2 (staging) / 3 (production)
- **Max replicas**: 10 (staging) / 20 (production)
- **Target CPU**: 70% / 60%
- **Target Memory**: 80% / 70%

### Resource Limits

| Environment | CPU Request | CPU Limit | Memory Request | Memory Limit |
|-------------|-------------|-----------|----------------|--------------|
| Development | 100m | 500m | 128Mi | 256Mi |
| Production | 200m | 1000m | 256Mi | 512Mi |

## 🛠 Development

### Prerequisites

- Python 3.11+
- Docker 20.10+
- Kubernetes 1.28+
- Helm 3.x
- AWS CLI (for ECR/EKS)

### Running Tests

```bash
pip install pytest flake8
flake8 src/ --max-line-length=120
pytest tests/ -v
```

## 📝 License

MIT License - See [LICENSE](LICENSE) for details.

## 👤 Author

**Badri Narayanan** - DevOps Engineer
