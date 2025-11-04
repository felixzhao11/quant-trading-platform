# 🚀 QuantHub 部署指南

## 目录
- [环境要求](#环境要求)
- [快速部署](#快速部署)
- [详细部署](#详细部署)
- [生产环境部署](#生产环境部署)
- [监控和维护](#监控和维护)
- [故障排除](#故障排除)

## 环境要求

### 硬件要求

#### 最低配置
- **CPU**: 4核心
- **内存**: 8GB RAM
- **存储**: 100GB SSD
- **网络**: 100Mbps

#### 推荐配置
- **CPU**: 8核心以上
- **内存**: 16GB RAM以上
- **存储**: 500GB SSD以上
- **GPU**: NVIDIA GPU (CUDA支持，用于AI预测)
- **网络**: 1Gbps以上

#### 生产环境配置
- **CPU**: 16核心以上
- **内存**: 32GB RAM以上
- **存储**: 1TB NVMe SSD以上
- **GPU**: 多张高性能NVIDIA GPU
- **网络**: 10Gbps以上

### 软件要求

#### 必需软件
- **操作系统**: Ubuntu 20.04+ / CentOS 8+ / RHEL 8+
- **Docker**: 20.10+
- **Docker Compose**: 2.0+
- **Python**: 3.10+
- **Node.js**: 18+ (用于前端开发)

#### 可选软件
- **Kubernetes**: 1.20+ (用于集群部署)
- **Helm**: 3.0+ (用于Kubernetes包管理)
- **NVIDIA Container Toolkit**: (用于GPU支持)

## 快速部署

### 1. 环境准备

```bash
# 安装Docker
curl -fsSL https://get.docker.com -o get-docker.sh
sudo sh get-docker.sh

# 安装Docker Compose
sudo curl -L "https://github.com/docker/compose/releases/download/v2.0.1/docker-compose-$(uname -s)-$(uname -m)" -o /usr/local/bin/docker-compose
sudo chmod +x /usr/local/bin/docker-compose

# 验证安装
docker --version
docker-compose --version
```

### 2. 克隆项目

```bash
git clone https://github.com/your-org/quant-trading-platform.git
cd quant-trading-platform
```

### 3. 配置环境变量

```bash
# 复制环境变量模板
cp .env.example .env

# 编辑环境变量
nano .env
```

**`.env` 文件示例:**
```bash
# 数据库配置
DB_PASSWORD=your_secure_db_password
REDIS_PASSWORD=your_secure_redis_password

# 消息队列配置
RABBITMQ_PASSWORD=your_secure_rabbitmq_password

# 监控配置
GRAFANA_PASSWORD=your_secure_grafana_password

# API配置
JWT_SECRET=your_jwt_secret_key
SMTP_USERNAME=your_email@gmail.com
SMTP_PASSWORD=your_email_password

# GPU配置
CUDA_VISIBLE_DEVICES=0
```

### 4. 一键部署

```bash
# 启动所有服务
docker-compose up -d

# 查看服务状态
docker-compose ps

# 查看日志
docker-compose logs -f
```

### 5. 验证部署

```bash
# 检查API网关
curl http://localhost:8080/health

# 检查前端界面
curl http://localhost:3000

# 检查监控界面
curl http://localhost:3001  # Grafana
curl http://localhost:9090  # Prometheus
```

## 详细部署

### 1. 数据库部署

#### PostgreSQL 配置

```yaml
# docker-compose.override.yml
version: '3.8'
services:
  postgres:
    environment:
      POSTGRES_DB: quant_trading
      POSTGRES_USER: quant_user
      POSTGRES_PASSWORD: ${DB_PASSWORD}
    volumes:
      - postgres_data:/var/lib/postgresql/data
      - ./scripts/init.sql:/docker-entrypoint-initdb.d/init.sql
    command: >
      postgres
      -c shared_preload_libraries=pg_stat_statements
      -c max_connections=200
      -c shared_buffers=256MB
      -c effective_cache_size=1GB
      -c maintenance_work_mem=64MB
      -c checkpoint_completion_target=0.9
      -c wal_buffers=16MB
      -c default_statistics_target=100
      -c random_page_cost=1.1
      -c effective_io_concurrency=200
```

#### Redis 配置

```yaml
services:
  redis:
    command: >
      redis-server
      --requirepass ${REDIS_PASSWORD}
      --maxmemory 2gb
      --maxmemory-policy allkeys-lru
      --save 900 1
      --save 300 10
      --save 60 10000
```

### 2. 应用服务部署

#### AI预测服务

```bash
# 构建预测服务镜像
docker build -f deployment/docker/Dockerfile.prediction-service -t quanthub/prediction-service:latest .

# 配置GPU支持 (如果使用NVIDIA GPU)
distribution=$(. /etc/os-release;echo $ID$VERSION_ID)
curl -s -L https://nvidia.github.io/nvidia-docker/gpgkey | sudo apt-key add -
curl -s -L https://nvidia.github.io/nvidia-docker/$distribution/nvidia-docker.list | sudo tee /etc/apt/sources.list.d/nvidia-docker.list

sudo apt-get update && sudo apt-get install -y nvidia-docker2
sudo systemctl restart docker
```

#### 风险管理服务

```bash
# 构建风险管理服务镜像
docker build -f deployment/docker/Dockerfile.risk-service -t quanthub/risk-service:latest .
```

#### 执行服务

```bash
# 构建执行服务镜像
docker build -f deployment/docker/Dockerfile.execution-service -t quanthub/execution-service:latest .
```

### 3. 监控系统部署

#### Prometheus 配置

```yaml
# monitoring/prometheus.yml
global:
  scrape_interval: 15s
  evaluation_interval: 15s

rule_files:
  - "rules/*.yml"

scrape_configs:
  - job_name: 'quanthub-prediction'
    static_configs:
      - targets: ['prediction-service:8001']

  - job_name: 'quanthub-risk'
    static_configs:
      - targets: ['risk-service:8002']

  - job_name: 'quanthub-execution'
    static_configs:
      - targets: ['execution-service:8003']

  - job_name: 'postgres'
    static_configs:
      - targets: ['postgres:5432']

  - job_name: 'redis'
    static_configs:
      - targets: ['redis:6379']

alerting:
  alertmanagers:
    - static_configs:
        - targets:
          - alertmanager:9093
```

#### Grafana 仪表板

```bash
# 导入预配置的仪表板
curl -X POST \
  http://admin:${GRAFANA_PASSWORD}@localhost:3001/api/dashboards/db \
  -H 'Content-Type: application/json' \
  -d @monitoring/grafana/dashboards/quanthub-dashboard.json
```

## 生产环境部署

### 1. 安全配置

#### SSL/TLS 配置

```nginx
# deployment/nginx/nginx.conf
server {
    listen 443 ssl http2;
    server_name quanthub.example.com;

    ssl_certificate /etc/nginx/ssl/quanthub.crt;
    ssl_certificate_key /etc/nginx/ssl/quanthub.key;
    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_ciphers ECDHE-RSA-AES256-GCM-SHA512:DHE-RSA-AES256-GCM-SHA512;

    location / {
        proxy_pass http://api-gateway:8080;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

#### 防火墙配置

```bash
# UFW防火墙配置
sudo ufw enable
sudo ufw allow ssh
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
sudo ufw deny 5432/tcp  # 禁止外部访问数据库
sudo ufw deny 6379/tcp  # 禁止外部访问Redis
sudo ufw deny 5672/tcp  # 禁止外部访问RabbitMQ
```

### 2. Kubernetes 部署

#### Namespace 配置

```yaml
# deployment/k8s/namespace.yaml
apiVersion: v1
kind: Namespace
metadata:
  name: quanthub
```

#### ConfigMap 配置

```yaml
# deployment/k8s/configmap.yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: quanthub-config
  namespace: quanthub
data:
  config.yaml: |
    system:
      environment: production
      log_level: INFO
      max_workers: 8

    database:
      primary:
        host: postgres-service
        port: 5432
        name: quant_trading
        user: quant_user
```

#### Secret 配置

```yaml
# deployment/k8s/secret.yaml
apiVersion: v1
kind: Secret
metadata:
  name: quanthub-secrets
  namespace: quanthub
type: Opaque
data:
  db-password: <base64-encoded-password>
  redis-password: <base64-encoded-password>
  jwt-secret: <base64-encoded-jwt-secret>
```

#### Deployment 配置

```yaml
# deployment/k8s/prediction-service.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: prediction-service
  namespace: quanthub
spec:
  replicas: 2
  selector:
    matchLabels:
      app: prediction-service
  template:
    metadata:
      labels:
        app: prediction-service
    spec:
      containers:
      - name: prediction-service
        image: quanthub/prediction-service:latest
        ports:
        - containerPort: 8001
        env:
        - name: DB_HOST
          value: postgres-service
        - name: REDIS_HOST
          value: redis-service
        envFrom:
        - secretRef:
            name: quanthub-secrets
        resources:
          requests:
            memory: "2Gi"
            cpu: "1000m"
          limits:
            memory: "4Gi"
            cpu: "2000m"
            nvidia.com/gpu: 1
        livenessProbe:
          httpGet:
            path: /health
            port: 8001
          initialDelaySeconds: 60
          periodSeconds: 30
        readinessProbe:
          httpGet:
            path: /ready
            port: 8001
          initialDelaySeconds: 30
          periodSeconds: 10
---
apiVersion: v1
kind: Service
metadata:
  name: prediction-service
  namespace: quanthub
spec:
  selector:
    app: prediction-service
  ports:
  - port: 8001
    targetPort: 8001
  type: ClusterIP
```

#### Helm Chart

```yaml
# deployment/helm/Chart.yaml
apiVersion: v2
name: quanthub
description: QuantHub Enterprise Quantitative Trading Platform
type: application
version: 1.0.0
appVersion: "1.0.0"

dependencies:
  - name: postgresql
    version: 11.1.3
    repository: https://charts.bitnami.com/bitnami
  - name: redis
    version: 16.4.0
    repository: https://charts.bitnami.com/bitnami
  - name: kafka
    version: 18.1.2
    repository: https://charts.bitnami.com/bitnami
```

### 3. 负载均衡配置

#### HAProxy 配置

```haproxy
# deployment/haproxy/haproxy.cfg
global
    daemon
    maxconn 4096

defaults
    mode http
    timeout connect 5000ms
    timeout client 50000ms
    timeout server 50000ms

frontend quanthub_frontend
    bind *:80
    bind *:443 ssl crt /etc/ssl/certs/quanthub.pem
    redirect scheme https if !{ ssl_fc }

    default_backend quanthub_backend

backend quanthub_backend
    balance roundrobin
    server api1 api-gateway-1:8080 check
    server api2 api-gateway-2:8080 check
    server api3 api-gateway-3:8080 check
```

## 监控和维护

### 1. 日志管理

#### 日志聚合配置

```yaml
# monitoring/loki-config.yaml
auth_enabled: false

server:
  http_listen_port: 3100

ingester:
  lifecycler:
    address: 127.0.0.1
    ring:
      kvstore:
        store: inmemory
      replication_factor: 1

schema_config:
  configs:
    - from: 2020-10-24
      store: boltdb-shipper
      object_store: filesystem
      schema: v11
      index:
        prefix: index_
        period: 24h

storage_config:
  boltdb_shipper:
    active_index_directory: /loki/boltdb-shipper-active
    cache_location: /loki/boltdb-shipper-cache
    shared_store: filesystem
  filesystem:
    directory: /loki/chunks

limits_config:
  enforce_metric_name: false
  reject_old_samples: true
  reject_old_samples_max_age: 168h
```

#### 日志轮转配置

```bash
# /etc/logrotate.d/quanthub
/app/logs/*.log {
    daily
    missingok
    rotate 30
    compress
    delaycompress
    notifempty
    create 644 quant_user quant_group
    postrotate
        docker kill -s USR1 quanthub-container
    endscript
}
```

### 2. 备份策略

#### 数据库备份

```bash
#!/bin/bash
# scripts/backup_db.sh

BACKUP_DIR="/backup/postgres"
DATE=$(date +%Y%m%d_%H%M%S)
DB_NAME="quant_trading"

mkdir -p $BACKUP_DIR

# 创建备份
docker exec quanthub-postgres pg_dump -U quant_user $DB_NAME | gzip > $BACKUP_DIR/backup_$DATE.sql.gz

# 删除7天前的备份
find $BACKUP_DIR -name "backup_*.sql.gz" -mtime +7 -delete

echo "数据库备份完成: backup_$DATE.sql.gz"
```

#### 模型备份

```bash
#!/bin/bash
# scripts/backup_models.sh

BACKUP_DIR="/backup/models"
DATE=$(date +%Y%m%d_%H%M%S)
MODEL_DIR="/app/data/models"

mkdir -p $BACKUP_DIR

# 同步模型文件
rsync -av --delete $MODEL_DIR/ $BACKUP_DIR/current/

# 创建增量备份
tar -czf $BACKUP_DIR/models_$DATE.tar.gz -C $MODEL_DIR .

# 删除30天前的备份
find $BACKUP_DIR -name "models_*.tar.gz" -mtime +30 -delete

echo "模型备份完成: models_$DATE.tar.gz"
```

### 3. 性能优化

#### 数据库优化

```sql
-- scripts/optimize_postgres.sql
-- 创建索引
CREATE INDEX CONCURRENTLY idx_market_data_symbol_time ON market_data(symbol, timestamp);
CREATE INDEX CONCURRENTLY idx_orders_status_time ON orders(status, created_time);
CREATE INDEX CONCURRENTLY idx_executions_order_time ON executions(order_id, timestamp);

-- 配置参数优化
ALTER SYSTEM SET shared_preload_libraries = 'pg_stat_statements';
ALTER SYSTEM SET max_connections = 200;
ALTER SYSTEM SET shared_buffers = '256MB';
ALTER SYSTEM SET effective_cache_size = '1GB';
ALTER SYSTEM SET maintenance_work_mem = '64MB';
ALTER SYSTEM SET checkpoint_completion_target = 0.9;
ALTER SYSTEM SET wal_buffers = '16MB';
ALTER SYSTEM SET default_statistics_target = 100;
ALTER SYSTEM SET random_page_cost = 1.1;
ALTER SYSTEM SET effective_io_concurrency = 200;

-- 应用配置
SELECT pg_reload_conf();
```

#### Redis 优化

```redis
# redis.conf
maxmemory 2gb
maxmemory-policy allkeys-lru
save 900 1
save 300 10
save 60 10000
tcp-keepalive 300
timeout 0
```

### 4. 自动化运维

#### 健康检查脚本

```bash
#!/bin/bash
# scripts/health_check.sh

SERVICES=("prediction-service" "risk-service" "execution-service" "data-service")
FAILED_SERVICES=()

for service in "${SERVICES[@]}"; do
    if ! docker exec quanthub-$service curl -f http://localhost:8001/health > /dev/null 2>&1; then
        FAILED_SERVICES+=($service)
    fi
done

if [ ${#FAILED_SERVICES[@]} -gt 0 ]; then
    echo "以下服务不健康: ${FAILED_SERVICES[*]}"
    # 发送告警
    curl -X POST "https://api.telegram.org/bot$TELEGRAM_BOT_TOKEN/sendMessage" \
         -d "chat_id=$TELEGRAM_CHAT_ID" \
         -d "text=🚨 QuantHub 服务异常: ${FAILED_SERVICES[*]}"

    # 重启服务
    for service in "${FAILED_SERVICES[@]}"; do
        docker restart quanthub-$service
    done
else
    echo "所有服务运行正常"
fi
```

#### 定时任务配置

```bash
# crontab -e
# 每分钟健康检查
* * * * * /app/scripts/health_check.sh

# 每小时数据库备份
0 * * * * /app/scripts/backup_db.sh

# 每天模型备份
0 2 * * * /app/scripts/backup_models.sh

# 每周日志清理
0 3 * * 0 find /app/logs -name "*.log" -mtime +7 -delete

# 每月系统更新
0 4 1 * * apt update && apt upgrade -y
```

## 故障排除

### 常见问题

#### 1. 容器启动失败

```bash
# 查看容器日志
docker-compose logs <service_name>

# 检查容器状态
docker-compose ps

# 重启特定服务
docker-compose restart <service_name>

# 重新构建镜像
docker-compose build --no-cache <service_name>
```

#### 2. 数据库连接问题

```bash
# 检查数据库状态
docker exec quanthub-postgres pg_isready -U quant_user

# 测试连接
docker exec quanthub-postgres psql -U quant_user -d quant_trading -c "SELECT 1;"

# 查看数据库日志
docker logs quanthub-postgres
```

#### 3. GPU相关错误

```bash
# 检查GPU状态
nvidia-smi

# 检查Docker GPU支持
docker run --rm --gpus all nvidia/cuda:11.0-base nvidia-smi

# 重新安装NVIDIA Container Toolkit
distribution=$(. /etc/os-release;echo $ID$VERSION_ID)
curl -s -L https://nvidia.github.io/nvidia-docker/gpgkey | sudo apt-key add -
curl -s -L https://nvidia.github.io/nvidia-docker/$distribution/nvidia-docker.list | sudo tee /etc/apt/sources.list.d/nvidia-docker.list

sudo apt-get update && sudo apt-get install -y nvidia-docker2
sudo systemctl restart docker
```

#### 4. 内存不足

```bash
# 检查内存使用
free -h

# 检查容器内存使用
docker stats

# 增加swap空间
sudo fallocate -l 2G /swapfile
sudo chmod 600 /swapfile
sudo mkswap /swapfile
sudo swapon /swapfile
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
```

#### 5. 网络连接问题

```bash
# 检查网络连接
docker network ls
docker network inspect quanthub_quanthub-network

# 测试服务间连接
docker exec quanthub-api-gateway ping quanthub-postgres

# 重新创建网络
docker-compose down
docker network prune
docker-compose up -d
```

### 性能调优

#### 1. 数据库性能优化

```sql
-- 查看慢查询
SELECT query, mean_time, calls
FROM pg_stat_statements
ORDER BY mean_time DESC
LIMIT 10;

-- 分析表统计信息
ANALYZE market_data;
ANALYZE orders;
ANALYZE executions;

-- 查看数据库大小
SELECT pg_size_pretty(pg_database_size('quant_trading'));
```

#### 2. 应用性能优化

```bash
# 监控CPU使用
htop

# 监控内存使用
free -h

# 监控磁盘I/O
iotop

# 监控网络流量
iftop
```

### 紧急恢复

#### 1. 数据恢复

```bash
# 恢复数据库备份
gunzip -c /backup/postgres/backup_20231201_020000.sql.gz | docker exec -i quanthub-postgres psql -U quant_user -d quant_trading

# 恢复模型文件
tar -xzf /backup/models/models_20231201.tar.gz -C /app/data/models/
```

#### 2. 系统重启

```bash
# 完整重启流程
docker-compose down
docker system prune -f
docker-compose up -d

# 验证所有服务
curl http://localhost:8080/health
```

---

**注意**: 在生产环境中部署前，请确保：
1. 充分测试所有功能
2. 配置适当的监控和告警
3. 建立完整的备份策略
4. 制定应急响应计划
5. 进行安全审计和渗透测试