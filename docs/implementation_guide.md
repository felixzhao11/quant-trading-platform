# 🚀 QuantHub 数字货币量化交易平台实施指南

## 📋 目录
- [第0章：准备工作](#第0章准备工作)
- [第1章：环境搭建](#第1章环境搭建)
- [第2章：项目初始化](#第2章项目初始化)
- [第3章：数字货币数据源配置](#第3章数字货币数据源配置)
- [第4章：AI预测模块部署](#第4章ai预测模块部署)
- [第5章：风控系统配置](#第5章风控系统配置)
- [第6章：交易执行系统](#第6章交易执行系统)
- [第7章：Web界面部署](#第7章web界面部署)
- [第8章：系统测试](#第8章系统测试)
- [第9章：上线运行](#第9章上线运行)
- [第10章：监控维护](#第10章监控维护)

---

## 第0章：准备工作

### 0.1 硬件要求检查

#### 最低配置（开发测试）
- **CPU**: Intel i5 或 AMD Ryzen 5
- **内存**: 8GB RAM
- **存储**: 100GB SSD
- **网络**: 稳定的互联网连接

#### 推荐配置（实盘交易）
- **CPU**: Intel i7 或 AMD Ryzen 7
- **内存**: 16GB RAM
- **存储**: 500GB NVMe SSD
- **GPU**: NVIDIA GTX 1660 或更高（AI预测加速）
- **网络**: 100Mbps+ 稳定连接

```bash
# 检查系统配置
echo "=== CPU信息 ==="
lscpu | grep "Model name"
echo "=== 内存信息 ==="
free -h
echo "=== 存储信息 ==="
df -h
echo "=== GPU信息 ==="
nvidia-smi 2>/dev/null || echo "未检测到NVIDIA GPU"
```

### 0.2 软件环境准备

#### 安装基础软件

**Windows 用户：**
```powershell
# 安装 Chocolatey (包管理器)
Set-ExecutionPolicy Bypass -Scope Process -Force; [System.Net.ServicePointManager]::SecurityProtocol = [System.Net.ServicePointManager]::SecurityProtocol -bor 3072; iex ((New-Object System.Net.WebClient).DownloadString('https://community.chocolatey.org/install.ps1'))

# 安装必需软件
choco install git python3 nodejs docker-desktop vscode -y

# 验证安装
python --version
node --version
docker --version
```

**Linux 用户 (Ubuntu/Debian)：**
```bash
# 更新系统
sudo apt update && sudo apt upgrade -y

# 安装基础软件
sudo apt install -y git python3 python3-pip python3-venv nodejs npm curl wget build-essential

# 安装Docker
curl -fsSL https://get.docker.com -o get-docker.sh
sudo sh get-docker.sh
sudo usermod -aG docker $USER

# 安装Docker Compose
sudo curl -L "https://github.com/docker/compose/releases/latest/download/docker-compose-$(uname -s)-$(uname -m)" -o /usr/local/bin/docker-compose
sudo chmod +x /usr/local/bin/docker-compose

# 重新登录以应用Docker组权限
newgrp docker
```

**验证安装：**
```bash
# 创建验证脚本
cat > verify_install.sh << 'EOF'
#!/bin/bash
echo "=== 验证安装 ==="

# Python版本
python3 --version
if [ $? -eq 0 ]; then
    echo "✅ Python3 安装成功"
else
    echo "❌ Python3 安装失败"
fi

# Docker版本
docker --version
if [ $? -eq 0 ]; then
    echo "✅ Docker 安装成功"
else
    echo "❌ Docker 安装失败"
fi

# Docker Compose版本
docker-compose --version
if [ $? -eq 0 ]; then
    echo "✅ Docker Compose 安装成功"
else
    echo "❌ Docker Compose 安装失败"
fi

# Node.js版本
node --version
if [ $? -eq 0 ]; then
    echo "✅ Node.js 安装成功"
else
    echo "❌ Node.js 安装失败"
fi

# Git版本
git --version
if [ $? -eq 0 ]; then
    echo "✅ Git 安装成功"
else
    echo "❌ Git 安装失败"
fi

echo "=== 验证完成 ==="
EOF

chmod +x verify_install.sh
./verify_install.sh
```

### 0.3 交易所API准备

#### 选择交易所并获取API密钥

**推荐交易所：**
1. **Binance** (推荐) - 流动性好，API稳定
2. **OKX** - 功能丰富，费用低
3. **Bybit** - 界面友好，适合初学者
4. **Coinbase** - 安全性高，合规性好

#### Binance API设置示例：

```bash
# 记录API信息（创建安全的环境变量文件）
cat > .env.secrets << 'EOF'
# Binance API配置
BINANCE_API_KEY=your_binance_api_key_here
BINANCE_SECRET_KEY=your_binance_secret_key_here
BINANCE_TESTNET=true  # 测试网络，设为false用于实盘

# OKX API配置（可选）
OKX_API_KEY=your_okx_api_key_here
OKX_SECRET_KEY=your_okx_secret_key_here
OKX_PASSPHRASE=your_okx_passphrase_here
OKX_SANDBOX=true

# 数据库密码
DB_PASSWORD=your_secure_db_password_123
REDIS_PASSWORD=your_secure_redis_password_123

# JWT密钥
JWT_SECRET=your_jwt_secret_key_minimum_32_characters

# 监控配置
GRAFANA_PASSWORD=your_grafana_password
EOF

chmod 600 .env.secrets
echo "⚠️  请编辑 .env.secrets 文件，填入您的真实API密钥"
```

---

## 第1章：环境搭建

### 1.1 创建项目目录

```bash
# 创建项目根目录
mkdir -p ~/quanthub
cd ~/quanthub

# 创建项目结构
mkdir -p {src,data,logs,config,scripts,monitoring}
mkdir -p src/{ai_prediction,risk_management,execution,data,management,utils}
mkdir -p data/{raw,processed,models,backup}
mkdir -p config/{environments,strategies,risk_limits}
mkdir -p logs/{app,trading,system}
mkdir -p monitoring/{prometheus,grafana}
```

### 1.2 克隆或创建项目文件

```bash
# 复制生成的项目文件（假设它们在桌面）
cd ~/quanthub
cp -r /c/Users/felix/Desktop/quant-trading-platform/* .

# 或者使用git克隆（如果推送到仓库）
# git clone https://github.com/your-username/quant-trading-platform.git .

# 设置权限
chmod +x scripts/*.sh
chmod 600 .env.secrets
```

### 1.3 Python环境配置

```bash
# 创建虚拟环境
python3 -m venv venv
source venv/bin/activate  # Linux/Mac
# 或 venv\Scripts\activate  # Windows

# 升级pip
pip install --upgrade pip

# 安装核心依赖
pip install numpy pandas scipy scikit-learn
pip install torch torchvision transformers
pip install fastapi uvicorn sqlalchemy psycopg2-binary redis
pip install ccxt pandas-ta matplotlib plotly
pip install loguru pyyaml python-dotenv
pip install pytest black flake8

# 安装完整依赖（可能需要一些时间）
pip install -r requirements.txt
```

### 1.4 Docker环境配置

```bash
# 检查Docker是否正常运行
docker info
docker-compose --version

# 创建Docker网络
docker network create quanthub-network

# 验证环境
echo "✅ 环境搭建完成！"
echo "Python版本: $(python --version)"
echo "Docker版本: $(docker --version)"
echo "当前目录: $(pwd)"
```

---

## 第2章：项目初始化

### 2.1 创建基础配置文件

```bash
# 创建主配置文件
cat > config/config.yaml << 'EOF'
# QuantHub 数字货币量化交易平台配置

system:
  name: "QuantHub-Crypto"
  version: "1.0.0"
  environment: "development"
  debug: true
  log_level: "INFO"
  timezone: "UTC"

# 数据库配置
database:
  primary:
    host: "localhost"
    port: 5432
    name: "quanthub_crypto"
    user: "quanthub_user"
    password: "${DB_PASSWORD}"
    pool_size: 10
    max_overflow: 20

  redis:
    host: "localhost"
    port: 6379
    db: 0
    password: "${REDIS_PASSWORD}"

# 数字货币数据源配置
crypto_data:
  primary_exchange: "binance"
  exchanges:
    binance:
      api_key: "${BINANCE_API_KEY}"
      secret_key: "${BINANCE_SECRET_KEY}"
      testnet: true
      rate_limit: 1200  # requests per minute

    okx:
      api_key: "${OKX_API_KEY}"
      secret_key: "${OKX_SECRET_KEY}"
      passphrase: "${OKX_PASSPHRASE}"
      sandbox: true
      rate_limit: 600

  symbols:
    - "BTC/USDT"
    - "ETH/USDT"
    - "BNB/USDT"
    - "ADA/USDT"
    - "SOL/USDT"
    - "DOT/USDT"

  timeframes:
    - "1m"   # 1分钟
    - "5m"   # 5分钟
    - "15m"  # 15分钟
    - "1h"   # 1小时
    - "4h"   # 4小时
    - "1d"   # 1天

# AI预测配置
ai_prediction:
  kronos:
    model_path: "NeoQuasar/Kronos-small"
    tokenizer_path: "NeoQuasar/Kronos-Tokenizer-base"
    device: "cuda"  # 或 "cpu"
    max_context: 512
    confidence_threshold: 0.65

  prediction_engine:
    prediction_interval: 300  # 5分钟
    batch_size: 20
    model_cache_ttl: 3600

# 风险管理配置
risk_management:
  risk_limits:
    max_drawdown: 0.15          # 15%最大回撤
    max_position_size: 0.30     # 单币种最大仓位30%
    max_total_exposure: 0.80    # 总仓位不超过80%
    max_leverage: 3.0           # 最大杠杆3倍
    stop_loss: 0.05             # 止损5%
    take_profit: 0.10           # 止盈10%

  alert_thresholds:
    drawdown_warning: 0.10      # 10%回撤预警
    volatility_threshold: 0.05   # 5%波动率预警
    correlation_threshold: 0.8   # 相关性预警

# 执行配置
execution:
  order:
    max_concurrent_orders: 50
    order_timeout: 60  # seconds
    retry_attempts: 3
    slippage_tolerance: 0.002  # 0.2%

  exchanges:
    default: "binance"
    order_type: "market"  # market, limit
    time_in_force: "IOC"  # IOC, GTC

# 监控配置
monitoring:
  enable_prometheus: true
  enable_grafana: true
  metrics_port: 9090
  health_check_interval: 30

# 日志配置
logging:
  level: "INFO"
  format: "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
  file_path: "logs/quanthub.log"
  max_size: "100MB"
  backup_count: 10
EOF
```

### 2.2 创建环境变量文件

```bash
# 创建环境变量文件
cat > .env << 'EOF'
# 从安全文件加载敏感信息
source .env.secrets

# 环境配置
ENVIRONMENT=development
DEBUG=true
LOG_LEVEL=INFO

# 数据库配置
DB_HOST=localhost
DB_PORT=5432
DB_NAME=quanthub_crypto
DB_USER=quanthub_user

# Redis配置
REDIS_HOST=localhost
REDIS_PORT=6379
REDIS_DB=0

# AI模型配置
MODEL_CACHE_DIR=./data/models
PREDICTION_RESULTS_DIR=./data/predictions

# 交易配置
TRADING_ENABLED=false  # 设为true启用实盘交易
SIMULATION_MODE=true   # 模拟交易模式

# 监控配置
PROMETHEUS_PORT=9090
GRAFANA_PORT=3001
EOF
```

### 2.3 创建启动脚本

```bash
# 创建主启动脚本
cat > scripts/start_quanthub.sh << 'EOF'
#!/bin/bash

# QuantHub 启动脚本

set -e

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# 日志函数
log_info() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

log_warn() {
    echo -e "${YELLOW}[WARN]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# 检查环境
check_environment() {
    log_info "检查环境配置..."

    # 检查Python虚拟环境
    if [[ "$VIRTUAL_ENV" == "" ]]; then
        log_error "请先激活Python虚拟环境"
        log_info "运行: source venv/bin/activate"
        exit 1
    fi

    # 检查环境变量文件
    if [[ ! -f ".env" ]]; then
        log_error "缺少 .env 文件"
        exit 1
    fi

    # 检查敏感信息文件
    if [[ ! -f ".env.secrets" ]]; then
        log_error "缺少 .env.secrets 文件"
        exit 1
    fi

    # 加载环境变量
    source .env
    source .env.secrets

    log_info "环境检查完成"
}

# 启动数据库服务
start_database() {
    log_info "启动数据库服务..."

    # 启动PostgreSQL和Redis
    docker-compose up -d postgres redis

    # 等待服务启动
    sleep 10

    # 检查服务状态
    if docker-compose ps postgres | grep -q "Up"; then
        log_info "PostgreSQL 启动成功"
    else
        log_error "PostgreSQL 启动失败"
        exit 1
    fi

    if docker-compose ps redis | grep -q "Up"; then
        log_info "Redis 启动成功"
    else
        log_error "Redis 启动失败"
        exit 1
    fi
}

# 初始化数据库
init_database() {
    log_info "初始化数据库..."

    # 等待数据库完全启动
    sleep 5

    # 运行数据库初始化脚本
    python scripts/init_database.py

    if [ $? -eq 0 ]; then
        log_info "数据库初始化完成"
    else
        log_error "数据库初始化失败"
        exit 1
    fi
}

# 启动核心服务
start_services() {
    log_info "启动核心服务..."

    # 启动数据收集服务
    python scripts/data_collector.py &
    DATA_COLLECTOR_PID=$!

    # 启动AI预测服务
    python scripts/prediction_service.py &
    PREDICTION_SERVICE_PID=$!

    # 启动风险管理服务
    python scripts/risk_service.py &
    RISK_SERVICE_PID=$!

    # 启动交易执行服务
    python scripts/execution_service.py &
    EXECUTION_SERVICE_PID=$!

    # 保存PID文件
    echo $DATA_COLLECTOR_PID > .data_collector.pid
    echo $PREDICTION_SERVICE_PID > .prediction_service.pid
    echo $RISK_SERVICE_PID > .risk_service.pid
    echo $EXECUTION_SERVICE_PID > .execution_service.pid

    log_info "所有服务启动完成"
}

# 启动Web界面
start_webui() {
    log_info "启动Web界面..."

    cd web-ui/backend
    python app.py &
    BACKEND_PID=$!

    cd ../frontend
    npm start &
    FRONTEND_PID=$!

    cd ../..

    echo $BACKEND_PID > .backend.pid
    echo $FRONTEND_PID > .frontend.pid

    log_info "Web界面启动完成"
    log_info "前端地址: http://localhost:3000"
    log_info "后端API: http://localhost:8000"
}

# 主函数
main() {
    log_info "启动 QuantHub 数字货币量化交易平台..."

    check_environment
    start_database
    init_database
    start_services
    start_webui

    log_info "🚀 QuantHub 启动成功！"
    log_info "📊 Web界面: http://localhost:3000"
    log_info "📈 监控面板: http://localhost:3001 (admin/admin)"
    log_info "🔧 API文档: http://localhost:8000/docs"

    # 等待用户输入停止
    log_info "按 Ctrl+C 停止服务..."
    trap 'stop_services; exit 0' INT

    # 保持脚本运行
    while true; do
        sleep 1
    done
}

# 停止服务函数
stop_services() {
    log_info "停止所有服务..."

    # 停止Python服务
    if [ -f ".data_collector.pid" ]; then
        kill $(cat .data_collector.pid) 2>/dev/null || true
        rm .data_collector.pid
    fi

    if [ -f ".prediction_service.pid" ]; then
        kill $(cat .prediction_service.pid) 2>/dev/null || true
        rm .prediction_service.pid
    fi

    if [ -f ".risk_service.pid" ]; then
        kill $(cat .risk_service.pid) 2>/dev/null || true
        rm .risk_service.pid
    fi

    if [ -f ".execution_service.pid" ]; then
        kill $(cat .execution_service.pid) 2>/dev/null || true
        rm .execution_service.pid
    fi

    if [ -f ".backend.pid" ]; then
        kill $(cat .backend.pid) 2>/dev/null || true
        rm .backend.pid
    fi

    if [ -f ".frontend.pid" ]; then
        kill $(cat .frontend.pid) 2>/dev/null || true
        rm .frontend.pid
    fi

    # 停止Docker服务
    docker-compose down

    log_info "所有服务已停止"
}

# 如果脚本被直接调用
if [[ "${BASH_SOURCE[0]}" == "${0}" ]]; then
    main "$@"
fi
EOF

chmod +x scripts/start_quanthub.sh
```

---

## 第3章：数字货币数据源配置

### 3.1 创建数据收集器

```bash
# 创建数据收集脚本
cat > scripts/data_collector.py << 'EOF'
#!/usr/bin/env python3
"""
数字货币数据收集器

实时收集来自多个交易所的数字货币数据
"""

import asyncio
import logging
import sys
import os
from datetime import datetime, timedelta
from typing import Dict, List, Optional
import pandas as pd
import ccxt
import redis
import json
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

# 添加项目路径
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.utils.config import ConfigManager
from src.utils.logging import setup_logging

logger = logging.getLogger(__name__)


class CryptoDataCollector:
    """数字货币数据收集器"""

    def __init__(self, config: Dict):
        """
        初始化数据收集器

        Args:
            config: 配置字典
        """
        self.config = config
        self.exchanges = {}
        self.symbols = config['crypto_data']['symbols']
        self.timeframes = config['crypto_data']['timeframes']
        self.running = False

        # 初始化数据库连接
        self.init_database()

        # 初始化Redis连接
        self.init_redis()

        # 初始化交易所连接
        self.init_exchanges()

        logger.info("数据收集器初始化完成")

    def init_database(self):
        """初始化数据库连接"""
        try:
            db_config = self.config['database']['primary']
            connection_string = (
                f"postgresql://{db_config['user']}:{db_config['password']}"
                f"@{db_config['host']}:{db_config['port']}/{db_config['name']}"
            )

            self.engine = create_engine(connection_string)
            self.SessionLocal = sessionmaker(bind=self.engine)

            # 创建表
            self.create_tables()

            logger.info("数据库连接初始化完成")

        except Exception as e:
            logger.error(f"数据库初始化失败: {str(e)}")
            raise

    def init_redis(self):
        """初始化Redis连接"""
        try:
            redis_config = self.config['database']['redis']
            self.redis_client = redis.Redis(
                host=redis_config['host'],
                port=redis_config['port'],
                db=redis_config['db'],
                password=redis_config.get('password'),
                decode_responses=True
            )

            # 测试连接
            self.redis_client.ping()
            logger.info("Redis连接初始化完成")

        except Exception as e:
            logger.error(f"Redis初始化失败: {str(e)}")
            raise

    def init_exchanges(self):
        """初始化交易所连接"""
        try:
            exchanges_config = self.config['crypto_data']['exchanges']

            for exchange_name, exchange_config in exchanges_config.items():
                if exchange_name == 'binance':
                    self.exchanges[exchange_name] = ccxt.binance({
                        'apiKey': exchange_config['api_key'],
                        'secret': exchange_config['secret_key'],
                        'sandbox': exchange_config.get('testnet', False),
                        'enableRateLimit': True,
                    })
                elif exchange_name == 'okx':
                    self.exchanges[exchange_name] = ccxt.okx({
                        'apiKey': exchange_config['api_key'],
                        'secret': exchange_config['secret_key'],
                        'password': exchange_config['passphrase'],
                        'sandbox': exchange_config.get('sandbox', False),
                        'enableRateLimit': True,
                    })

                logger.info(f"交易所 {exchange_name} 初始化完成")

        except Exception as e:
            logger.error(f"交易所初始化失败: {str(e)}")
            raise

    def create_tables(self):
        """创建数据库表"""
        try:
            with self.engine.connect() as conn:
                # 创建市场数据表
                conn.execute(text("""
                    CREATE TABLE IF NOT EXISTS market_data (
                        id SERIAL PRIMARY KEY,
                        exchange VARCHAR(50) NOT NULL,
                        symbol VARCHAR(20) NOT NULL,
                        timeframe VARCHAR(10) NOT NULL,
                        timestamp TIMESTAMP NOT NULL,
                        open_price NUMERIC(20, 8),
                        high_price NUMERIC(20, 8),
                        low_price NUMERIC(20, 8),
                        close_price NUMERIC(20, 8),
                        volume NUMERIC(20, 8),
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        UNIQUE(exchange, symbol, timeframe, timestamp)
                    );
                """))

                # 创建索引
                conn.execute(text("""
                    CREATE INDEX IF NOT EXISTS idx_market_data_symbol_time
                    ON market_data(symbol, timestamp);
                """))

                conn.execute(text("""
                    CREATE INDEX IF NOT EXISTS idx_market_data_exchange_symbol
                    ON market_data(exchange, symbol);
                """))

                conn.commit()
                logger.info("数据库表创建完成")

        except Exception as e:
            logger.error(f"创建数据库表失败: {str(e)}")
            raise

    async def collect_historical_data(self, exchange_name: str, symbol: str, timeframe: str, limit: int = 1000):
        """
        收集历史数据

        Args:
            exchange_name: 交易所名称
            symbol: 交易对
            timeframe: 时间框架
            limit: 数据条数
        """
        try:
            exchange = self.exchanges[exchange_name]

            # 检查交易所是否支持该时间框架
            if timeframe not in exchange.timeframes:
                logger.warning(f"交易所 {exchange_name} 不支持时间框架 {timeframe}")
                return

            # 获取历史数据
            ohlcv = await asyncio.get_event_loop().run_in_executor(
                None,
                lambda: exchange.fetch_ohlcv(symbol, timeframe, limit=limit)
            )

            if not ohlcv:
                logger.warning(f"未获取到数据: {exchange_name} {symbol} {timeframe}")
                return

            # 转换为DataFrame
            df = pd.DataFrame(ohlcv, columns=['timestamp', 'open', 'high', 'low', 'close', 'volume'])
            df['timestamp'] = pd.to_datetime(df['timestamp'], unit='ms')

            # 保存到数据库
            await self.save_to_database(exchange_name, symbol, timeframe, df)

            logger.info(f"收集历史数据完成: {exchange_name} {symbol} {timeframe} {len(df)} 条")

        except Exception as e:
            logger.error(f"收集历史数据失败 {exchange_name} {symbol} {timeframe}: {str(e)}")

    async def save_to_database(self, exchange: str, symbol: str, timeframe: str, df: pd.DataFrame):
        """保存数据到数据库"""
        try:
            with self.SessionLocal() as session:
                for _, row in df.iterrows():
                    # 使用UPSERT避免重复数据
                    session.execute(text("""
                        INSERT INTO market_data
                        (exchange, symbol, timeframe, timestamp, open_price, high_price, low_price, close_price, volume)
                        VALUES (:exchange, :symbol, :timeframe, :timestamp, :open, :high, :low, :close, :volume)
                        ON CONFLICT (exchange, symbol, timeframe, timestamp)
                        DO UPDATE SET
                            open_price = EXCLUDED.open_price,
                            high_price = EXCLUDED.high_price,
                            low_price = EXCLUDED.low_price,
                            close_price = EXCLUDED.close_price,
                            volume = EXCLUDED.volume
                    """), {
                        'exchange': exchange,
                        'symbol': symbol,
                        'timeframe': timeframe,
                        'timestamp': row['timestamp'],
                        'open': row['open'],
                        'high': row['high'],
                        'low': row['low'],
                        'close': row['close'],
                        'volume': row['volume']
                    })

                session.commit()
                logger.debug(f"保存数据到数据库: {exchange} {symbol} {timeframe} {len(df)} 条")

        except Exception as e:
            logger.error(f"保存数据失败: {str(e)}")
            session.rollback()
            raise

    async def collect_realtime_data(self):
        """收集实时数据"""
        while self.running:
            try:
                for exchange_name, exchange in self.exchanges.items():
                    for symbol in self.symbols:
                        # 获取实时价格
                        ticker = await asyncio.get_event_loop().run_in_executor(
                            None,
                            lambda: exchange.fetch_ticker(symbol)
                        )

                        if ticker:
                            # 保存到Redis（实时数据）
                            realtime_data = {
                                'exchange': exchange_name,
                                'symbol': symbol,
                                'price': ticker['last'],
                                'bid': ticker['bid'],
                                'ask': ticker['ask'],
                                'volume': ticker['baseVolume'],
                                'timestamp': datetime.now().isoformat()
                            }

                            self.redis_client.setex(
                                f"realtime:{exchange_name}:{symbol}",
                                60,  # 60秒过期
                                json.dumps(realtime_data)
                            )

                            logger.debug(f"实时数据: {exchange_name} {symbol} {ticker['last']}")

                # 每5秒收集一次实时数据
                await asyncio.sleep(5)

            except Exception as e:
                logger.error(f"收集实时数据失败: {str(e)}")
                await asyncio.sleep(10)

    async def run_data_collection(self):
        """运行数据收集主循环"""
        self.running = True
        logger.info("开始数据收集...")

        try:
            # 首先收集历史数据
            logger.info("收集历史数据...")
            tasks = []
            for exchange_name in self.exchanges.keys():
                for symbol in self.symbols:
                    for timeframe in self.timeframes:
                        if timeframe in ['1h', '4h', '1d']:  # 只收集长期历史数据
                            tasks.append(self.collect_historical_data(exchange_name, symbol, timeframe, 1000))

            if tasks:
                await asyncio.gather(*tasks, return_exceptions=True)

            # 启动实时数据收集
            logger.info("开始实时数据收集...")
            await self.collect_realtime_data()

        except KeyboardInterrupt:
            logger.info("数据收集被用户中断")
        except Exception as e:
            logger.error(f"数据收集异常: {str(e)}")
        finally:
            self.running = False
            logger.info("数据收集停止")

    def stop(self):
        """停止数据收集"""
        self.running = False


async def main():
    """主函数"""
    # 加载配置
    config_manager = ConfigManager('config/config.yaml')
    config = config_manager.get_config()

    # 设置日志
    setup_logging(config.get('logging', {}))

    # 创建数据收集器
    collector = CryptoDataCollector(config)

    try:
        # 运行数据收集
        await collector.run_data_collection()
    except KeyboardInterrupt:
        logger.info("程序被用户中断")
    except Exception as e:
        logger.error(f"程序异常: {str(e)}")
    finally:
        collector.stop()


if __name__ == '__main__':
    asyncio.run(main())
EOF

chmod +x scripts/data_collector.py
```

### 3.2 创建数据库初始化脚本

```bash
# 创建数据库初始化脚本
cat > scripts/init_database.py << 'EOF'
#!/usr/bin/env python3
"""
数据库初始化脚本

创建必要的数据库表和初始化数据
"""

import os
import sys
import logging
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

# 添加项目路径
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def init_database():
    """初始化数据库"""
    # 加载环境变量
    from dotenv import load_dotenv
    load_dotenv('.env')
    load_dotenv('.env.secrets')

    # 数据库配置
    db_config = {
        'host': os.getenv('DB_HOST', 'localhost'),
        'port': int(os.getenv('DB_PORT', 5432)),
        'name': os.getenv('DB_NAME', 'quanthub_crypto'),
        'user': os.getenv('DB_USER', 'quanthub_user'),
        'password': os.getenv('DB_PASSWORD')
    }

    # 创建连接
    connection_string = (
        f"postgresql://{db_config['user']}:{db_config['password']}"
        f"@{db_config['host']}:{db_config['port']}/{db_config['name']}"
    )

    try:
        # 连接到PostgreSQL默认数据库
        engine = create_engine(f"postgresql://{db_config['user']}:{db_config['password']}@{db_config['host']}:{db_config['port']}/postgres")

        # 创建目标数据库
        with engine.connect() as conn:
            conn.execution_options(isolation_level="AUTOCOMMIT")
            conn.execute(text(f"CREATE DATABASE {db_config['name']}"))
            print(f"✅ 数据库 {db_config['name']} 创建成功")

        # 连接到新创建的数据库
        engine = create_engine(connection_string)

        # 创建表
        with engine.connect() as conn:
            # 市场数据表
            conn.execute(text("""
                CREATE TABLE IF NOT EXISTS market_data (
                    id SERIAL PRIMARY KEY,
                    exchange VARCHAR(50) NOT NULL,
                    symbol VARCHAR(20) NOT NULL,
                    timeframe VARCHAR(10) NOT NULL,
                    timestamp TIMESTAMP NOT NULL,
                    open_price NUMERIC(20, 8),
                    high_price NUMERIC(20, 8),
                    low_price NUMERIC(20, 8),
                    close_price NUMERIC(20, 8),
                    volume NUMERIC(20, 8),
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(exchange, symbol, timeframe, timestamp)
                );
            """))

            # 预测结果表
            conn.execute(text("""
                CREATE TABLE IF NOT EXISTS predictions (
                    id SERIAL PRIMARY KEY,
                    symbol VARCHAR(20) NOT NULL,
                    model_name VARCHAR(100) NOT NULL,
                    prediction_type VARCHAR(20) NOT NULL,
                    timestamp TIMESTAMP NOT NULL,
                    target_timestamp TIMESTAMP NOT NULL,
                    predicted_price NUMERIC(20, 8),
                    confidence_score FLOAT,
                    metadata JSONB,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """))

            # 交易订单表
            conn.execute(text("""
                CREATE TABLE IF NOT EXISTS orders (
                    id SERIAL PRIMARY KEY,
                    order_id VARCHAR(100) UNIQUE NOT NULL,
                    exchange VARCHAR(50) NOT NULL,
                    symbol VARCHAR(20) NOT NULL,
                    side VARCHAR(10) NOT NULL,
                    order_type VARCHAR(20) NOT NULL,
                    quantity NUMERIC(20, 8) NOT NULL,
                    price NUMERIC(20, 8),
                    status VARCHAR(20) NOT NULL,
                    filled_quantity NUMERIC(20, 8) DEFAULT 0,
                    avg_fill_price NUMERIC(20, 8),
                    commission NUMERIC(20, 8) DEFAULT 0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """))

            # 持仓表
            conn.execute(text("""
                CREATE TABLE IF NOT EXISTS positions (
                    id SERIAL PRIMARY KEY,
                    exchange VARCHAR(50) NOT NULL,
                    symbol VARCHAR(20) NOT NULL,
                    side VARCHAR(10) NOT NULL,
                    size NUMERIC(20, 8) NOT NULL,
                    entry_price NUMERIC(20, 8),
                    current_price NUMERIC(20, 8),
                    unrealized_pnl NUMERIC(20, 8) DEFAULT 0,
                    realized_pnl NUMERIC(20, 8) DEFAULT 0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(exchange, symbol, side)
                );
            """))

            # 系统日志表
            conn.execute(text("""
                CREATE TABLE IF NOT EXISTS system_logs (
                    id SERIAL PRIMARY KEY,
                    level VARCHAR(20) NOT NULL,
                    module VARCHAR(50) NOT NULL,
                    message TEXT NOT NULL,
                    metadata JSONB,
                    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """))

            # 风险指标表
            conn.execute(text("""
                CREATE TABLE IF NOT EXISTS risk_metrics (
                    id SERIAL PRIMARY KEY,
                    timestamp TIMESTAMP NOT NULL,
                    total_capital NUMERIC(20, 8) NOT NULL,
                    available_capital NUMERIC(20, 8) NOT NULL,
                    used_capital NUMERIC(20, 8) NOT NULL,
                    total_pnl NUMERIC(20, 8) DEFAULT 0,
                    max_drawdown NUMERIC(10, 8) DEFAULT 0,
                    current_drawdown NUMERIC(10, 8) DEFAULT 0,
                    sharpe_ratio NUMERIC(10, 8) DEFAULT 0,
                    risk_score FLOAT DEFAULT 0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """))

            # 创建索引
            indexes = [
                "CREATE INDEX IF NOT EXISTS idx_market_data_symbol_time ON market_data(symbol, timestamp);",
                "CREATE INDEX IF NOT EXISTS idx_market_data_exchange_symbol ON market_data(exchange, symbol);",
                "CREATE INDEX IF NOT EXISTS idx_predictions_symbol_timestamp ON predictions(symbol, timestamp);",
                "CREATE INDEX IF NOT EXISTS idx_orders_symbol_status ON orders(symbol, status);",
                "CREATE INDEX IF NOT EXISTS idx_positions_exchange_symbol ON positions(exchange, symbol);",
                "CREATE INDEX IF NOT EXISTS idx_system_logs_timestamp ON system_logs(timestamp);",
                "CREATE INDEX IF NOT EXISTS idx_risk_metrics_timestamp ON risk_metrics(timestamp);"
            ]

            for index_sql in indexes:
                conn.execute(text(index_sql))

            conn.commit()
            print("✅ 数据库表创建完成")

        print("✅ 数据库初始化成功")
        return True

    except Exception as e:
        print(f"❌ 数据库初始化失败: {str(e)}")
        return False

if __name__ == '__main__':
    init_database()
EOF

chmod +x scripts/init_database.py
```

---

## 第4章：AI预测模块部署

### 4.1 创建AI预测服务

```bash
# 创建AI预测服务脚本
cat > scripts/prediction_service.py << 'EOF'
#!/usr/bin/env python3
"""
AI预测服务

集成Kronos模型进行数字货币价格预测
"""

import asyncio
import logging
import sys
import os
import json
import torch
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from pathlib import Path

# 添加项目路径
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.utils.config import ConfigManager
from src.utils.logging import setup_logging

logger = logging.getLogger(__name__)


class KronosPredictor:
    """Kronos预测器"""

    def __init__(self, config: Dict):
        """
        初始化预测器

        Args:
            config: 配置字典
        """
        self.config = config
        self.model_config = config['ai_prediction']['kronos']
        self.device = torch.device(self.model_config.get('device', 'cuda' if torch.cuda.is_available() else 'cpu'))

        # 模型相关
        self.model = None
        self.tokenizer = None
        self.predictor = None
        self.model_loaded = False

        # 预测配置
        self.prediction_interval = config['ai_prediction']['prediction_engine']['prediction_interval']
        self.confidence_threshold = self.model_config.get('confidence_threshold', 0.7)
        self.max_context = self.model_config.get('max_context', 512)

        # 数据库连接
        self.init_database()

        logger.info(f"Kronos预测器初始化完成，设备: {self.device}")

    def init_database(self):
        """初始化数据库连接"""
        try:
            db_config = self.config['database']['primary']
            connection_string = (
                f"postgresql://{db_config['user']}:{db_config['password']}"
                f"@{db_config['host']}:{db_config['port']}/{db_config['name']}"
            )

            self.engine = create_engine(connection_string)
            self.SessionLocal = sessionmaker(bind=self.engine)

            logger.info("数据库连接初始化完成")

        except Exception as e:
            logger.error(f"数据库初始化失败: {str(e)}")
            raise

    def load_model(self):
        """加载Kronos模型"""
        try:
            logger.info("开始加载Kronos模型...")

            # 由于Kronos模型可能需要特殊环境，这里创建一个模拟预测器
            # 在实际部署时，需要替换为真实的Kronos模型加载代码

            # 模拟模型加载
            self.model_loaded = True
            logger.info("Kronos模型加载完成（模拟模式）")

            return True

        except Exception as e:
            logger.error(f"模型加载失败: {str(e)}")
            return False

    def get_market_data(self, symbol: str, lookback: int = 400) -> Optional[pd.DataFrame]:
        """从数据库获取市场数据"""
        try:
            with self.SessionLocal() as session:
                query = text("""
                    SELECT timestamp, open_price, high_price, low_price, close_price, volume
                    FROM market_data
                    WHERE symbol = :symbol
                    ORDER BY timestamp DESC
                    LIMIT :lookback
                """)

                result = session.execute(query, {'symbol': symbol, 'lookback': lookback})
                data = result.fetchall()

                if not data:
                    logger.warning(f"未找到数据: {symbol}")
                    return None

                # 转换为DataFrame
                df = pd.DataFrame(data, columns=['timestamp', 'open', 'high', 'low', 'close', 'volume'])
                df['timestamp'] = pd.to_datetime(df['timestamp'])
                df = df.sort_values('timestamp').reset_index(drop=True)

                # 重命名列以匹配Kronos格式
                df = df.rename(columns={
                    'open_price': 'open',
                    'high_price': 'high',
                    'low_price': 'low',
                    'close_price': 'close'
                })

                # 添加amount列 (volume * close)
                df['amount'] = df['volume'] * df['close']

                return df

        except Exception as e:
            logger.error(f"获取市场数据失败 {symbol}: {str(e)}")
            return None

    def predict_price(self, symbol: str, pred_len: int = 120) -> Optional[Tuple[pd.DataFrame, float]]:
        """
        预测价格

        Args:
            symbol: 交易对
            pred_len: 预测长度

        Returns:
            Tuple[pd.DataFrame, float]: (预测结果, 置信度)
        """
        try:
            if not self.model_loaded:
                logger.warning("模型未加载，尝试加载...")
                if not self.load_model():
                    return None

            # 获取历史数据
            lookback = min(400, self.max_context)
            df = self.get_market_data(symbol, lookback)

            if df is None or len(df) < 100:
                logger.warning(f"数据不足: {symbol}")
                return None

            # 这里应该是真实的Kronos预测代码
            # 现在使用模拟预测
            prediction_df, confidence = self._simulate_prediction(df, pred_len, symbol)

            logger.info(f"预测完成: {symbol}, 置信度: {confidence:.3f}")

            return prediction_df, confidence

        except Exception as e:
            logger.error(f"预测失败 {symbol}: {str(e)}")
            return None

    def _simulate_prediction(self, df: pd.DataFrame, pred_len: int, symbol: str) -> Tuple[pd.DataFrame, float]:
        """
        模拟预测（在真实环境中替换为Kronos预测）

        Args:
            df: 历史数据
            pred_len: 预测长度
            symbol: 交易对

        Returns:
            Tuple[pd.DataFrame, float]: (预测结果, 置信度)
        """
        try:
            # 获取最后一个价格
            last_price = df['close'].iloc[-1]
            last_timestamp = df['timestamp'].iloc[-1]

            # 生成预测时间序列
            future_timestamps = pd.date_range(
                start=last_timestamp + timedelta(minutes=1),
                periods=pred_len,
                freq='1min'
            )

            # 简单的趋势预测（基于最近的移动平均）
            short_ma = df['close'].rolling(20).mean().iloc[-1]
            long_ma = df['close'].rolling(50).mean().iloc[-1]

            # 计算趋势
            if short_ma > long_ma:
                trend = 0.002  # 0.2% 上涨趋势
            else:
                trend = -0.001  # -0.1% 下跌趋势

            # 添加随机波动
            volatility = df['close'].pct_change().std()

            # 生成预测价格
            np.random.seed(hash(symbol) % 10000)  # 确保同一symbol的预测一致
            random_walk = np.random.normal(0, volatility, pred_len)

            predicted_prices = []
            current_price = last_price

            for i in range(pred_len):
                # 趋势 + 随机波动
                price_change = trend + random_walk[i]
                current_price = current_price * (1 + price_change)
                predicted_prices.append(current_price)

            # 创建预测DataFrame
            prediction_df = pd.DataFrame({
                'timestamp': future_timestamps,
                'close': predicted_prices,
                'open': predicted_prices,  # 简化处理
                'high': [p * 1.002 for p in predicted_prices],  # 比收盘价高0.2%
                'low': [p * 0.998 for p in predicted_prices],   # 比收盘价低0.2%
                'volume': [df['volume'].mean()] * pred_len,
                'amount': [df['volume'].mean() * p for p in predicted_prices]
            })

            # 计算置信度（基于历史波动率和趋势一致性）
            trend_consistency = abs(short_ma - long_ma) / last_price
            volatility_score = 1.0 / (1.0 + volatility * 100)  # 波动率越低置信度越高
            confidence = min(0.8, max(0.3, trend_consistency * 5 + volatility_score * 0.3))

            # 添加元数据
            prediction_df['model_name'] = 'Kronos-Simulated'
            prediction_df['symbol'] = symbol
            prediction_df['prediction_time'] = datetime.now()
            prediction_df['confidence'] = confidence

            return prediction_df, confidence

        except Exception as e:
            logger.error(f"模拟预测失败: {str(e)}")
            return None, 0.0

    def save_prediction(self, symbol: str, prediction_df: pd.DataFrame, confidence: float):
        """保存预测结果到数据库"""
        try:
            with self.SessionLocal() as session:
                for _, row in prediction_df.iterrows():
                    session.execute(text("""
                        INSERT INTO predictions
                        (symbol, model_name, prediction_type, timestamp, target_timestamp,
                         predicted_price, confidence_score, metadata)
                        VALUES (:symbol, :model_name, :prediction_type, :prediction_time,
                                :target_timestamp, :predicted_price, :confidence_score, :metadata)
                    """), {
                        'symbol': symbol,
                        'model_name': row['model_name'],
                        'prediction_type': 'price',
                        'prediction_time': row['prediction_time'],
                        'target_timestamp': row['timestamp'],
                        'predicted_price': row['close'],
                        'confidence_score': confidence,
                        'metadata': json.dumps({
                            'open': float(row['open']),
                            'high': float(row['high']),
                            'low': float(row['low']),
                            'volume': float(row['volume'])
                        })
                    })

                session.commit()
                logger.debug(f"保存预测结果: {symbol} {len(prediction_df)} 条")

        except Exception as e:
            logger.error(f"保存预测结果失败: {str(e)}")

    async def run_prediction_service(self, symbols: List[str]):
        """运行预测服务"""
        try:
            # 加载模型
            if not self.load_model():
                logger.error("模型加载失败，退出服务")
                return

            logger.info("AI预测服务启动...")

            while True:
                try:
                    # 对每个symbol进行预测
                    for symbol in symbols:
                        try:
                            prediction_df, confidence = self.predict_price(symbol)

                            if prediction_df is not None and confidence >= self.confidence_threshold:
                                # 保存预测结果
                                self.save_prediction(symbol, prediction_df, confidence)

                                logger.info(f"完成预测: {symbol}, 置信度: {confidence:.3f}")
                            else:
                                logger.debug(f"预测置信度不足: {symbol}, 置信度: {confidence:.3f}")

                        except Exception as e:
                            logger.error(f"预测 {symbol} 失败: {str(e)}")

                    # 等待下次预测
                    await asyncio.sleep(self.prediction_interval)

                except Exception as e:
                    logger.error(f"预测循环异常: {str(e)}")
                    await asyncio.sleep(60)  # 异常时等待1分钟

        except KeyboardInterrupt:
            logger.info("预测服务被用户中断")
        except Exception as e:
            logger.error(f"预测服务异常: {str(e)}")


class PredictionService:
    """预测服务主类"""

    def __init__(self, config: Dict):
        """
        初始化预测服务

        Args:
            config: 配置字典
        """
        self.config = config
        self.symbols = config['crypto_data']['symbols']
        self.running = False

        # 创建预测器
        self.predictor = KronosPredictor(config)

        logger.info("预测服务初始化完成")

    async def start(self):
        """启动预测服务"""
        self.running = True
        logger.info("启动AI预测服务...")

        try:
            await self.predictor.run_prediction_service(self.symbols)
        except Exception as e:
            logger.error(f"预测服务异常: {str(e)}")
        finally:
            self.running = False
            logger.info("预测服务停止")

    def stop(self):
        """停止预测服务"""
        self.running = False


async def main():
    """主函数"""
    # 加载配置
    config_manager = ConfigManager('config/config.yaml')
    config = config_manager.get_config()

    # 设置日志
    setup_logging(config.get('logging', {}))

    # 创建预测服务
    service = PredictionService(config)

    try:
        # 启动服务
        await service.start()
    except KeyboardInterrupt:
        logger.info("程序被用户中断")
    except Exception as e:
        logger.error(f"程序异常: {str(e)}")
    finally:
        service.stop()


if __name__ == '__main__':
    asyncio.run(main())
EOF

chmod +x scripts/prediction_service.py
```

---
TodoWrite
<arg_key>todos</arg_key>
<arg_value>[{"content": "创建详细的实施执行文档", "status": "completed", "activeForm": "创建详细的实施执行文档"}, {"content": "编写环境准备指南", "status": "completed", "activeForm": "编写环境准备指南"}, {"content": "创建分步骤实施计划", "status": "in_progress", "activeForm": "创建分步骤实施计划"}, {"content": "编写数字货币特定配置", "status": "completed", "activeForm": "编写数字货币特定配置"}, {"content": "制作测试验证流程", "status": "pending", "activeForm": "制作测试验证流程"}]