# ⚡ QuantHub 数字货币交易平台快速启动指南

## 🎯 5分钟快速体验

### 步骤1: 环境检查 (2分钟)
```bash
# 检查Python版本
python3 --version  # 需要3.10+

# 检查Docker
docker --version

# 如果没有安装，请参考实施指南第0章
```

### 步骤2: 项目准备 (1分钟)
```bash
# 创建项目目录
mkdir -p ~/quanthub && cd ~/quanthub

# 复制项目文件
cp -r /c/Users/felix/Desktop/quant-trading-platform/* .

# 创建虚拟环境
python3 -m venv venv && source venv/bin/activate
```

### 步骤3: 配置API密钥 (1分钟)
```bash
# 创建API密钥文件
cat > .env.secrets << 'EOF'
# Binance API (推荐使用测试网)
BINANCE_API_KEY=f5VLOfPPWJmL84L4AwJ2H7ReX2XNViOka7FuEks5MgdlkvMw1Q0YtO1Rtw82d7tb
BINANCE_SECRET_KEY=xM7PwzyakF9EYNMXU5Qs0l7nfQJNyPJAWO86sBGM6U1rsnlDbTtpJ267n3oFxJNY
BINANCE_TESTNET=true

# 数据库密码
DB_PASSWORD=quanthub123
REDIS_PASSWORD=redis123
EOF

# 获取Binance测试网API密钥
echo "请访问 https://testnet.binance.vision/ 获取测试网API密钥"
echo "然后编辑 .env.secrets 文件，填入您的API密钥"
```

### 步骤4: 启动系统 (1分钟)
```bash
# 安装基础依赖
pip install numpy pandas ccxt python-dotenv sqlalchemy psycopg2-binary redis

# 启动数据库和基础服务
docker-compose up -d postgres redis

# 初始化数据库
python scripts/init_database.py

#   数据库表结构

#   1. market_data - 市场数据
#   2. predictions - AI预测结果
#   3. orders - 交易订单
#   4. positions - 持仓信息
#   5. system_logs - 系统日志
#   6. risk_metrics - 风险指标
#   7. strategies - 策略配置
#   8. performance_metrics - 性能指标

# 启动数据收集器
 # 前台运行（可看到日志输出）
  python scripts/data_collector.py
  # 后台运行
python scripts/data_collector.py &
```

### 步骤5: 验证运行
```bash
# 检查数据收集状态
curl http://localhost:8000/health 2>/dev/null || echo "服务启动中，请稍等..."

# 查看日志
tail -f logs/quanthub.log
```

## 🚀 完整部署流程

### Phase 1: 基础环境搭建 (预计30分钟)

#### 1.1 系统要求确认
```bash
# 运行系统检查脚本
curl -sSL https://raw.githubusercontent.com/your-org/quanthub/main/scripts/check_system.sh | bash
```

#### 1.2 安装依赖软件
```bash
# Ubuntu/Debian
sudo apt update && sudo apt install -y git python3 python3-venv python3-pip nodejs npm docker.io docker-compose

# CentOS/RHEL
sudo yum update && sudo yum install -y git python3 python3-pip nodejs npm docker docker-compose

# 验证安装
python3 --version && docker --version && node --version
```

#### 1.3 创建项目环境
```bash
# 创建并进入项目目录
mkdir -p ~/quanthub && cd ~/quanthub

# 克隆项目（如果已推送到仓库）
git clone https://github.com/your-org/quanthub-crypto.git .

# 或者复制本地文件
cp -r /c/Users/felix/Desktop/quant-trading-platform/* .

# 创建Python虚拟环境
python3 -m venv venv
source venv/bin/activate  # Linux/Mac
# venv\Scripts\activate  # Windows

# 升级pip
pip install --upgrade pip
```

### Phase 2: 交易所API配置 (预计15分钟)

#### 2.1 获取API密钥

**Binance测试网（推荐初学者）:**
1. 访问: https://testnet.binance.vision/
2. 注册账户并登录
3. 创建API密钥
4. 记录API Key和Secret Key

**Binance主网（实盘交易）:**
1. 访问: https://www.binance.com/
2. 注册并完成KYC
3. 进入API管理页面
4. 创建新的API密钥
5. 设置权限（需要现货交易权限）
6. 配置IP白名单（强烈推荐）

#### 2.2 配置API密钥
```bash
# 编辑API密钥文件
nano .env.secrets

# 填入以下内容：
BINANCE_API_KEY=your_api_key_here
BINANCE_SECRET_KEY=your_secret_key_here
BINANCE_TESTNET=true  # 测试网设为true，主网设为false

# 其他配置
DB_PASSWORD=your_secure_password
REDIS_PASSWORD=your_redis_password
JWT_SECRET=your_jwt_secret_minimum_32_characters
```

#### 2.3 测试API连接
```bash
# 创建API测试脚本
cat > test_api.py << 'EOF'
import ccxt
import os
from dotenv import load_dotenv

load_dotenv('.env.secrets')

def test_binance_api():
    try:
        exchange = ccxt.binance({
            'apiKey': os.getenv('BINANCE_API_KEY'),
            'secret': os.getenv('BINANCE_SECRET_KEY'),
            'sandbox': os.getenv('BINANCE_TESTNET', 'true').lower() == 'true',
            'enableRateLimit': True,
        })

        # 测试连接
        balance = exchange.fetch_balance()
        print("✅ API连接成功")
        print(f"账户余额: {balance['USDT']['free'] if 'USDT' in balance else '0'} USDT")

        # 测试获取价格
        ticker = exchange.fetch_ticker('BTC/USDT')
        print(f"BTC/USDT 价格: ${ticker['last']:.2f}")

        return True

    except Exception as e:
        print(f"❌ API连接失败: {str(e)}")
        return False

if __name__ == '__main__':
    test_binance_api()
EOF

# 运行测试
python test_api.py
```

### Phase 3: 数据库和存储配置 (预计20分钟)

#### 3.1 启动数据库服务
```bash
# 使用Docker启动PostgreSQL和Redis
docker-compose up -d postgres redis

# 检查服务状态
docker-compose ps

# 查看日志
docker-compose logs postgres
docker-compose logs redis
```

#### 3.2 初始化数据库
```bash
# 运行数据库初始化脚本
python scripts/init_database.py

# 验证数据库连接
python -c "
import psycopg2
import os
from dotenv import load_dotenv

load_dotenv('.env.secrets')
try:
    conn = psycopg2.connect(
        host='localhost',
        port=5432,
        database='quanthub_crypto',
        user='quanthub_user',
        password=os.getenv('DB_PASSWORD')
    )
    print('✅ 数据库连接成功')
    conn.close()
except Exception as e:
    print(f'❌ 数据库连接失败: {e}')
"
```

#### 3.3 配置Redis
```bash
# 测试Redis连接
python -c "
import redis
import os
from dotenv import load_dotenv

load_dotenv('.env.secrets')
try:
    r = redis.Redis(
        host='localhost',
        port=6379,
        password=os.getenv('REDIS_PASSWORD'),
        decode_responses=True
    )
    r.ping()
    print('✅ Redis连接成功')
except Exception as e:
    print(f'❌ Redis连接失败: {e}')
"
```

### Phase 4: 数据收集系统 (预计15分钟)

#### 4.1 安装数据收集依赖
```bash
# 安装交易所库
pip install ccxt pandas-ta

# 安装数据库驱动
pip install psycopg2-binary redis sqlalchemy

# 安装数据处理库
pip install numpy pandas matplotlib
```

#### 4.2 启动数据收集器
```bash
# 测试数据收集
python scripts/data_collector.py &
DATA_COLLECTOR_PID=$!

# 等待10秒
sleep 10

# 检查数据是否正常收集
python -c "
import psycopg2
import os
from dotenv import load_dotenv
import pandas as pd

load_dotenv('.env.secrets')
try:
    conn = psycopg2.connect(
        host='localhost',
        port=5432,
        database='quanthub_crypto',
        user='quanthub_user',
        password=os.getenv('DB_PASSWORD')
    )

    df = pd.read_sql('SELECT COUNT(*) as count FROM market_data', conn)
    print(f'✅ 已收集 {df.iloc[0][\"count\"]} 条市场数据')

    if df.iloc[0]['count'] > 0:
        latest = pd.read_sql('SELECT * FROM market_data ORDER BY timestamp DESC LIMIT 1', conn)
        print(f'最新数据: {latest.iloc[0][\"symbol\"]} - ${latest.iloc[0][\"close_price\"]}')

    conn.close()
except Exception as e:
    print(f'❌ 数据检查失败: {e}')
"

# 停止测试进程
kill $DATA_COLLECTOR_PID 2>/dev/null || true
```

#### 4.3 验证实时数据
```bash
# 启动实时数据收集（后台运行）
nohup python scripts/data_collector.py > logs/data_collector.log 2>&1 &

# 检查日志
tail -f logs/data_collector.log
```

### Phase 5: AI预测系统 (预计25分钟)

#### 5.1 安装AI依赖
```bash
# 安装PyTorch（根据系统选择）
# CPU版本
pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cpu

# GPU版本（如果有NVIDIA GPU）
pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu118

# 安装其他AI依赖
pip install transformers einops huggingface_hub

# 安装模拟的Kronos模块
mkdir -p src/ai_prediction/kronos
```

#### 5.2 创建模拟Kronos模块
```bash
# 创建模拟Kronos模块用于测试
cat > src/ai_prediction/kronos_mock.py << 'EOF'
"""
模拟Kronos模块
用于测试和演示，实际部署时需要替换为真实的Kronos模型
"""

import torch
import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Tuple
import logging

logger = logging.getLogger(__name__)

class MockKronosModel:
    """模拟Kronos模型"""

    def __init__(self):
        self.model_loaded = True

    def predict(self, data: pd.DataFrame, pred_len: int = 120) -> Tuple[pd.DataFrame, float]:
        """模拟预测"""
        try:
            last_price = data['close'].iloc[-1]

            # 生成预测时间序列
            future_timestamps = pd.date_range(
                start=data['timestamp'].iloc[-1] + pd.Timedelta(minutes=1),
                periods=pred_len,
                freq='1min'
            )

            # 简单的随机游走预测
            np.random.seed(42)  # 确保结果一致
            returns = np.random.normal(0, 0.002, pred_len)  # 0.2% 日内波动率

            predicted_prices = [last_price]
            for ret in returns:
                predicted_prices.append(predicted_prices[-1] * (1 + ret))

            predicted_prices = predicted_prices[1:]  # 移除初始价格

            prediction_df = pd.DataFrame({
                'timestamp': future_timestamps,
                'close': predicted_prices,
                'confidence': np.random.uniform(0.6, 0.8, pred_len)
            })

            return prediction_df, 0.7  # 返回预测结果和平均置信度

        except Exception as e:
            logger.error(f"模拟预测失败: {str(e)}")
            return None, 0.0

class KronosPredictor:
    """Kronos预测器（模拟版）"""

    def __init__(self, config: Dict):
        self.config = config
        self.model = MockKronosModel()
        self.confidence_threshold = config.get('confidence_threshold', 0.7)

    def predict(self, data: pd.DataFrame, **kwargs) -> Tuple[pd.DataFrame, float]:
        """预测接口"""
        return self.model.predict(data, kwargs.get('pred_len', 120))
EOF
```

#### 5.3 启动AI预测服务
```bash
# 启动预测服务
nohup python scripts/prediction_service.py > logs/prediction_service.log 2>&1 &

# 检查预测服务日志
tail -f logs/prediction_service.log

# 等待几分钟，然后检查预测结果
sleep 300  # 等待5分钟

python -c "
import psycopg2
import os
from dotenv import load_dotenv

load_dotenv('.env.secrets')
try:
    conn = psycopg2.connect(
        host='localhost',
        port=5432,
        database='quanthub_crypto',
        user='quanthub_user',
        password=os.getenv('DB_PASSWORD')
    )

    import pandas as pd
    df = pd.read_sql('SELECT COUNT(*) as count FROM predictions', conn)
    print(f'✅ 已生成 {df.iloc[0][\"count\"]} 个预测')

    if df.iloc[0]['count'] > 0:
        latest = pd.read_sql('SELECT * FROM predictions ORDER BY created_at DESC LIMIT 1', conn)
        print(f'最新预测: {latest.iloc[0][\"symbol\"]} - ${latest.iloc[0][\"predicted_price\"]:.2f} (置信度: {latest.iloc[0][\"confidence_score\"]:.2f})')

    conn.close()
except Exception as e:
    print(f'❌ 预测检查失败: {e}')
"
```

### Phase 6: 风控和执行系统 (预计20分钟)

#### 6.1 创建风控和执行脚本
```bash
# 创建风控服务脚本
cat > scripts/risk_service.py << 'EOF'
#!/usr/bin/env python3
"""
风险管理服务（模拟版）
"""

import asyncio
import logging
import sys
import os
from datetime import datetime
from typing import Dict

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.utils.config import ConfigManager
from src.utils.logging import setup_logging

logger = logging.getLogger(__name__)

class RiskService:
    """风控服务"""

    def __init__(self, config: Dict):
        self.config = config
        self.running = False

    async def start(self):
        """启动风控服务"""
        self.running = True
        logger.info("风控服务启动...")

        while self.running:
            try:
                # 模拟风险检查
                await self.check_risk()
                await asyncio.sleep(60)  # 每分钟检查一次
            except Exception as e:
                logger.error(f"风控检查异常: {str(e)}")
                await asyncio.sleep(10)

    async def check_risk(self):
        """模拟风险检查"""
        # 这里应该有真实的风险评估逻辑
        logger.debug("执行风险检查")

    def stop(self):
        """停止风控服务"""
        self.running = False

async def main():
    config_manager = ConfigManager('config/config.yaml')
    config = config_manager.get_config()
    setup_logging(config.get('logging', {}))

    service = RiskService(config)
    try:
        await service.start()
    except KeyboardInterrupt:
        logger.info("风控服务被用户中断")
    finally:
        service.stop()

if __name__ == '__main__':
    asyncio.run(main())
EOF

# 创建执行服务脚本
cat > scripts/execution_service.py << 'EOF'
#!/usr/bin/env python3
"""
交易执行服务（模拟版）
"""

import asyncio
import logging
import sys
import os
from datetime import datetime
from typing import Dict

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.utils.config import ConfigManager
from src.utils.logging import setup_logging

logger = logging.getLogger(__name__)

class ExecutionService:
    """执行服务"""

    def __init__(self, config: Dict):
        self.config = config
        self.running = False

    async def start(self):
        """启动执行服务"""
        self.running = True
        logger.info("执行服务启动（模拟模式）...")

        while self.running:
            try:
                # 模拟交易执行
                await self.execute_trades()
                await asyncio.sleep(30)  # 每30秒检查一次
            except Exception as e:
                logger.error(f"交易执行异常: {str(e)}")
                await asyncio.sleep(10)

    async def execute_trades(self):
        """模拟交易执行"""
        # 这里应该有真实的交易执行逻辑
        logger.debug("检查交易信号")

    def stop(self):
        """停止执行服务"""
        self.running = False

async def main():
    config_manager = ConfigManager('config/config.yaml')
    config = config_manager.get_config()
    setup_logging(config.get('logging', {}))

    service = ExecutionService(config)
    try:
        await service.start()
    except KeyboardInterrupt:
        logger.info("执行服务被用户中断")
    finally:
        service.stop()

if __name__ == '__main__':
    asyncio.run(main())
EOF

chmod +x scripts/risk_service.py scripts/execution_service.py
```

#### 6.2 启动风控和执行服务
```bash
# 启动风控服务
nohup python scripts/risk_service.py > logs/risk_service.log 2>&1 &
RISK_SERVICE_PID=$!

# 启动执行服务
nohup python scripts/execution_service.py > logs/execution_service.log 2>&1 &
EXECUTION_SERVICE_PID=$!

echo "风控服务PID: $RISK_SERVICE_PID"
echo "执行服务PID: $EXECUTION_SERVICE_PID"
```

### Phase 7: Web界面部署 (预计20分钟)

#### 7.1 安装前端依赖
```bash
# 安装Node.js依赖（如果还没有）
curl -fsSL https://deb.nodesource.com/setup_18.x | sudo -E bash -
sudo apt-get install -y nodejs

# 创建Web界面目录
mkdir -p web-ui/{frontend,backend}

# 创建简单的Web后端
cat > web-ui/backend/app.py << 'EOF'
from flask import Flask, jsonify, render_template
import psycopg2
import os
from dotenv import load_dotenv
import pandas as pd

load_dotenv('.env.secrets')

app = Flask(__name__)

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/health')
def health():
    return jsonify({"status": "healthy", "timestamp": pd.Timestamp.now().isoformat()})

@app.route('/api/market-data')
def market_data():
    try:
        conn = psycopg2.connect(
            host='localhost',
            port=5432,
            database='quanthub_crypto',
            user='quanthub_user',
            password=os.getenv('DB_PASSWORD')
        )

        df = pd.read_sql("""
            SELECT symbol, close_price, timestamp
            FROM market_data
            WHERE timestamp >= NOW() - INTERVAL '1 hour'
            ORDER BY timestamp DESC
            LIMIT 100
        """, conn)

        return jsonify(df.to_dict('records'))
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/predictions')
def predictions():
    try:
        conn = psycopg2.connect(
            host='localhost',
            port=5432,
            database='quanthub_crypto',
            user='quanthub_user',
            password=os.getenv('DB_PASSWORD')
        )

        df = pd.read_sql("""
            SELECT symbol, predicted_price, confidence_score, created_at
            FROM predictions
            ORDER BY created_at DESC
            LIMIT 50
        """, conn)

        return jsonify(df.to_dict('records'))
    except Exception as e:
        return jsonify({"error": str(e)}), 500

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=8000, debug=True)
EOF

# 创建简单的HTML前端
mkdir -p web-ui/backend/templates
cat > web-ui/backend/templates/index.html << 'EOF'
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>QuantHub - 数字货币量化交易平台</title>
    <style>
        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            margin: 0;
            padding: 20px;
            background-color: #f5f5f5;
        }
        .container {
            max-width: 1200px;
            margin: 0 auto;
            background: white;
            padding: 20px;
            border-radius: 8px;
            box-shadow: 0 2px 10px rgba(0,0,0,0.1);
        }
        .header {
            text-align: center;
            margin-bottom: 30px;
        }
        .status {
            display: flex;
            justify-content: space-around;
            margin-bottom: 30px;
        }
        .status-card {
            background: #f8f9fa;
            padding: 20px;
            border-radius: 8px;
            text-align: center;
            min-width: 200px;
        }
        .data-section {
            margin-bottom: 30px;
        }
        .data-table {
            width: 100%;
            border-collapse: collapse;
            margin-top: 10px;
        }
        .data-table th, .data-table td {
            padding: 12px;
            text-align: left;
            border-bottom: 1px solid #ddd;
        }
        .data-table th {
            background-color: #f8f9fa;
            font-weight: 600;
        }
        .positive { color: #28a745; }
        .negative { color: #dc3545; }
        .refresh-btn {
            background: #007bff;
            color: white;
            border: none;
            padding: 10px 20px;
            border-radius: 5px;
            cursor: pointer;
            margin: 10px 0;
        }
        .refresh-btn:hover { background: #0056b3; }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>🚀 QuantHub</h1>
            <p>数字货币量化交易平台</p>
        </div>

        <div class="status">
            <div class="status-card">
                <h3>系统状态</h3>
                <p id="system-status">检查中...</p>
            </div>
            <div class="status-card">
                <h3>数据收集</h3>
                <p id="data-status">运行中</p>
            </div>
            <div class="status-card">
                <h3>AI预测</h3>
                <p id="prediction-status">运行中</p>
            </div>
            <div class="status-card">
                <h3>风险控制</h3>
                <p id="risk-status">运行中</p>
            </div>
        </div>

        <div class="data-section">
            <h2>📊 最新市场数据</h2>
            <button class="refresh-btn" onclick="loadMarketData()">刷新数据</button>
            <table class="data-table" id="market-table">
                <thead>
                    <tr>
                        <th>交易对</th>
                        <th>价格</th>
                        <th>时间</th>
                    </tr>
                </thead>
                <tbody>
                    <tr><td colspan="3">加载中...</td></tr>
                </tbody>
            </table>
        </div>

        <div class="data-section">
            <h2>🤖 AI预测结果</h2>
            <button class="refresh-btn" onclick="loadPredictions()">刷新预测</button>
            <table class="data-table" id="prediction-table">
                <thead>
                    <tr>
                        <th>交易对</th>
                        <th>预测价格</th>
                        <th>置信度</th>
                        <th>生成时间</th>
                    </tr>
                </thead>
                <tbody>
                    <tr><td colspan="4">加载中...</td></tr>
                </tbody>
            </table>
        </div>
    </div>

    <script>
        async function loadMarketData() {
            try {
                const response = await fetch('/api/market-data');
                const data = await response.json();

                const tbody = document.querySelector('#market-table tbody');
                tbody.innerHTML = '';

                data.forEach(item => {
                    const row = tbody.insertRow();
                    row.insertCell(0).textContent = item.symbol;
                    row.insertCell(1).textContent = '$' + parseFloat(item.close_price).toFixed(2);
                    row.insertCell(2).textContent = new Date(item.timestamp).toLocaleString();
                });
            } catch (error) {
                console.error('加载市场数据失败:', error);
            }
        }

        async function loadPredictions() {
            try {
                const response = await fetch('/api/predictions');
                const data = await response.json();

                const tbody = document.querySelector('#prediction-table tbody');
                tbody.innerHTML = '';

                data.forEach(item => {
                    const row = tbody.insertRow();
                    row.insertCell(0).textContent = item.symbol;
                    row.insertCell(1).textContent = '$' + parseFloat(item.predicted_price).toFixed(2);
                    row.insertCell(2).textContent = (item.confidence_score * 100).toFixed(1) + '%';
                    row.insertCell(3).textContent = new Date(item.created_at).toLocaleString();
                });
            } catch (error) {
                console.error('加载预测数据失败:', error);
            }
        }

        async function checkSystemHealth() {
            try {
                const response = await fetch('/api/health');
                const data = await response.json();
                document.getElementById('system-status').textContent = '✅ 正常';
                document.getElementById('system-status').className = 'positive';
            } catch (error) {
                document.getElementById('system-status').textContent = '❌ 异常';
                document.getElementById('system-status').className = 'negative';
            }
        }

        // 页面加载时自动加载数据
        window.onload = function() {
            loadMarketData();
            loadPredictions();
            checkSystemHealth();

            // 每30秒自动刷新数据
            setInterval(() => {
                loadMarketData();
                loadPredictions();
                checkSystemHealth();
            }, 30000);
        };
    </script>
</body>
</html>
EOF

# 安装Flask
pip install flask
```

#### 7.2 启动Web界面
```bash
# 启动Web后端
cd web-ui/backend
python app.py &
BACKEND_PID=$!

cd ../..

echo "Web界面已启动:"
echo "📊 前端界面: http://localhost:8000"
echo "🔧 API端点: http://localhost:8000/api/health"

# 保存进程ID
echo $BACKEND_PID > .web_backend.pid
```

### Phase 8: 系统验证和测试 (预计15分钟)

#### 8.1 创建系统检查脚本
```bash
cat > scripts/system_check.py << 'EOF'
#!/usr/bin/env python3
"""
系统健康检查脚本
"""

import subprocess
import time
import requests
import psycopg2
import redis
import os
from dotenv import load_dotenv

load_dotenv('.env.secrets')

def check_service(name, url, process_name=None):
    """检查服务状态"""
    try:
        response = requests.get(url, timeout=5)
        if response.status_code == 200:
            print(f"✅ {name}: 运行正常")
            return True
        else:
            print(f"❌ {name}: HTTP {response.status_code}")
            return False
    except requests.exceptions.RequestException:
        if process_name:
            try:
                result = subprocess.run(['pgrep', '-f', process_name], capture_output=True, text=True)
                if result.returncode == 0:
                    print(f"🟡 {name}: 进程运行但HTTP不可达")
                    return False
                else:
                    print(f"❌ {name}: 进程未运行")
                    return False
            except:
                print(f"❌ {name}: 无法检查进程状态")
                return False
        else:
            print(f"❌ {name}: 连接失败")
            return False

def check_database():
    """检查数据库连接"""
    try:
        conn = psycopg2.connect(
            host='localhost',
            port=5432,
            database='quanthub_crypto',
            user='quanthub_user',
            password=os.getenv('DB_PASSWORD')
        )

        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM market_data")
            count = cur.fetchone()[0]

        conn.close()
        print(f"✅ PostgreSQL: 连接正常，{count}条市场数据")
        return True
    except Exception as e:
        print(f"❌ PostgreSQL: {str(e)}")
        return False

def check_redis():
    """检查Redis连接"""
    try:
        r = redis.Redis(
            host='localhost',
            port=6379,
            password=os.getenv('REDIS_PASSWORD'),
            decode_responses=True
        )
        r.ping()
        print("✅ Redis: 连接正常")
        return True
    except Exception as e:
        print(f"❌ Redis: {str(e)}")
        return False

def main():
    print("🔍 QuantHub 系统健康检查")
    print("=" * 50)

    # 检查Docker服务
    print("\n📦 Docker服务检查:")
    subprocess.run(['docker-compose', 'ps'], cwd=os.getcwd())

    # 检查数据库
    print("\n💾 数据库检查:")
    db_ok = check_database()
    redis_ok = check_redis()

    # 检查应用服务
    print("\n🚀 应用服务检查:")
    services = [
        ("Web界面", "http://localhost:8000/api/health"),
    ]

    service_results = []
    for name, url in services:
        result = check_service(name, url)
        service_results.append(result)

    # 总体状态
    print("\n📊 系统总体状态:")
    all_ok = all([db_ok, redis_ok] + service_results)

    if all_ok:
        print("🎉 所有系统运行正常！")
        print("\n📱 访问地址:")
        print("   Web界面: http://localhost:8000")
        print("   数据库: localhost:5432")
        print("   Redis: localhost:6379")
    else:
        print("⚠️  部分系统存在问题，请检查日志")
        print("\n📝 查看日志命令:")
        print("   tail -f logs/quanthub.log")
        print("   docker-compose logs")

if __name__ == '__main__':
    main()
EOF

chmod +x scripts/system_check.py
```

#### 8.2 运行系统检查
```bash
# 等待所有服务启动
sleep 60

# 运行系统检查
python scripts/system_check.py

# 如果有问题，查看日志
echo "查看各个服务日志:"
echo "数据收集: tail -f logs/data_collector.log"
echo "AI预测:   tail -f logs/prediction_service.log"
echo "风控服务: tail -f logs/risk_service.log"
echo "执行服务: tail -f logs/execution_service.log"
```

### Phase 9: 访问和使用系统

#### 9.1 访问Web界面
```bash
# 打开浏览器访问
echo "🌐 访问地址:"
echo "主界面: http://localhost:8000"
echo ""

# 如果使用远程服务器，设置端口转发
echo "如果使用远程服务器，请设置SSH端口转发:"
echo "ssh -L 8000:localhost:8000 user@server_ip"
echo "ssh -L 3000:localhost:3000 user@server_ip"
```

#### 9.2 基础操作指南
```bash
# 创建操作指南文档
cat > USER_GUIDE.md << 'EOF'
# 📖 QuantHub 用户指南

## 🎯 快速开始

### 1. 访问系统
- 打开浏览器访问: http://localhost:8000
- 查看系统状态和实时数据

### 2. 监控市场数据
- 在"最新市场数据"部分查看实时价格
- 支持的币种: BTC/USDT, ETH/USDT, BNB/USDT等

### 3. 查看AI预测
- 在"AI预测结果"部分查看预测价格
- 置信度高于70%的预测值得关注

### 4. 系统状态监控
- 查看顶部状态卡片确认各组件正常运行
- 绿色✅表示正常，红色❌表示异常

## ⚙️ 配置管理

### 修改交易对
编辑 `config/config.yaml` 文件中的 `crypto_data.symbols` 部分：

```yaml
crypto_data:
  symbols:
    - "BTC/USDT"
    - "ETH/USDT"
    - "DOGE/USDT"  # 添加新币种
```

### 修改预测间隔
编辑配置文件中的 `ai_prediction.prediction_engine.prediction_interval`

### 切换到实盘交易
1. 获取Binance主网API密钥
2. 修改 `.env.secrets` 文件中的 `BINANCE_TESTNET=false`
3. 修改配置文件启用实盘交易功能

## 📊 数据查询

### 查看历史数据
```sql
-- 查看最新100条市场数据
SELECT * FROM market_data
ORDER BY timestamp DESC
LIMIT 100;
```

### 查看预测结果
```sql
-- 查看今天的预测
SELECT * FROM predictions
WHERE DATE(created_at) = CURRENT_DATE
ORDER BY created_at DESC;
```

## 🚨 故障排除

### 数据不更新
1. 检查API密钥是否正确
2. 查看数据收集器日志: `tail -f logs/data_collector.log`
3. 重启数据收集器: `python scripts/data_collector.py`

### 预测不生成
1. 检查是否有足够的历史数据
2. 查看预测服务日志: `tail -f logs/prediction_service.log`
3. 重启预测服务: `python scripts/prediction_service.py`

### 系统访问异常
1. 检查端口是否被占用: `netstat -tulpn | grep :8000`
2. 检查防火墙设置
3. 重新启动Web服务: `python web-ui/backend/app.py`

## 📞 技术支持

如遇到问题：
1. 查看系统日志: `logs/` 目录下的日志文件
2. 运行系统检查: `python scripts/system_check.py`
3. 查看Docker状态: `docker-compose ps`
EOF

echo "✅ 用户指南已创建: USER_GUIDE.md"
```

## 🎉 恭喜！您已成功部署QuantHub数字货币量化交易平台

### 📋 部署完成清单

- [x] ✅ 环境搭建完成
- [x] ✅ 数据库配置完成
- [x] ✅ 数据收集系统运行
- [x] ✅ AI预测服务启动
- [x] ✅ 风控系统运行
- [x] ✅ Web界面可访问
- [x] ✅ 系统监控正常

### 🚀 接下来可以做的：

1. **访问系统**: http://localhost:8000
2. **查看数据**: 监控实时市场数据和AI预测
3. **优化配置**: 根据需要调整交易对和参数
4. **测试策略**: 在测试网环境验证交易策略
5. **逐步扩展**: 添加更多功能和分析工具

### ⚠️ 重要提醒：

- 当前使用的是**模拟预测**和**测试网**环境
- 切换到实盘交易前请充分测试
- 定期检查系统日志和运行状态
- 妥善保管API密钥和敏感信息

### 📚 更多资源：

- [完整文档](docs/implementation_guide.md)
- [API文档](docs/api_reference.md)
- [故障排除](docs/troubleshooting.md)

祝您交易顺利！🚀