#!/usr/bin/env python3
"""
数据库初始化脚本

创建必要的数据库表和初始化数据
"""

import os
import sys
import logging
import psycopg2
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from datetime import datetime
from dotenv import load_dotenv

# 添加项目路径
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def load_environment():
    """加载环境变量"""
    # 尝试加载环境变量文件
    if os.path.exists('.env'):
        load_dotenv('.env')

    if os.path.exists('.env.secrets'):
        load_dotenv('.env.secrets')

    # 设置默认值
    os.environ.setdefault('DB_HOST', 'localhost')
    os.environ.setdefault('DB_PORT', '5432')
    os.environ.setdefault('DB_NAME', 'quanthub_crypto')
    os.environ.setdefault('DB_USER', 'quanthub_user')

def get_db_config():
    """获取数据库配置"""
    return {
        'host': os.getenv('DB_HOST', 'localhost'),
        'port': int(os.getenv('DB_PORT', 5432)),
        'name': os.getenv('DB_NAME', 'quanthub_crypto'),
        'user': os.getenv('DB_USER', 'quanthub_user'),
        'password': os.getenv('DB_PASSWORD')
    }

def create_database():
    """创建数据库"""
    db_config = get_db_config()
    print("检查数据库配置...")
    print(f"主机: {db_config['host']}")
    print(f"端口: {db_config['port']}") 
    print(f"名称: {db_config['name']}")
    print(f"用户: {db_config['user']}")
    print(f"密码: {db_config['password']}")

    try:
        # 连接到PostgreSQL默认数据库
        connection_string = (
            f"postgresql://{db_config['user']}:{db_config['password']}"
            f"@{db_config['host']}:{db_config['port']}/postgres"
        )

        engine = create_engine(connection_string)

        with engine.connect() as conn:
            conn.execution_options(isolation_level="AUTOCOMMIT")

            # 检查数据库是否已存在
            result = conn.execute(text(
                "SELECT 1 FROM pg_database WHERE datname = :db_name"
            ), {'db_name': db_config['name']})

            if result.fetchone():
                print(f"✅ 数据库 {db_config['name']} 已存在")
            else:
                # 创建数据库
                conn.execute(text(f"CREATE DATABASE {db_config['name']}"))
                print(f"✅ 数据库 {db_config['name']} 创建成功")

    except Exception as e:
        print(f"❌ 创建数据库失败: {str(e)}")
        raise

def create_tables():
    """创建数据库表"""
    db_config = get_db_config()

    # 连接到目标数据库
    connection_string = (
        f"postgresql://{db_config['user']}:{db_config['password']}"
        f"@{db_config['host']}:{db_config['port']}/{db_config['name']}"
    )

    try:
        engine = create_engine(connection_string)

        with engine.connect() as conn:
            # 1. 创建市场数据表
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
                    amount NUMERIC(20, 8),
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(exchange, symbol, timeframe, timestamp)
                );
            """))

            # 2. 创建预测结果表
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

            # 3. 创建交易订单表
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

            # 4. 创建持仓表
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

            # 5. 创建系统日志表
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

            # 6. 创建风险指标表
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

            # 7. 创建策略配置表
            conn.execute(text("""
                CREATE TABLE IF NOT EXISTS strategies (
                    id SERIAL PRIMARY KEY,
                    name VARCHAR(100) UNIQUE NOT NULL,
                    description TEXT,
                    config JSONB NOT NULL,
                    is_active BOOLEAN DEFAULT true,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """))

            # 8. 创建性能指标表
            conn.execute(text("""
                CREATE TABLE IF NOT EXISTS performance_metrics (
                    id SERIAL PRIMARY KEY,
                    strategy_id INTEGER REFERENCES strategies(id),
                    symbol VARCHAR(20),
                    date DATE NOT NULL,
                    total_return NUMERIC(10, 8) DEFAULT 0,
                    daily_return NUMERIC(10, 8) DEFAULT 0,
                    volatility NUMERIC(10, 8) DEFAULT 0,
                    max_drawdown NUMERIC(10, 8) DEFAULT 0,
                    sharpe_ratio NUMERIC(10, 8) DEFAULT 0,
                    win_rate NUMERIC(5, 4) DEFAULT 0,
                    profit_factor NUMERIC(10, 8) DEFAULT 0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """))

            print("✅ 数据库表创建完成")

    except Exception as e:
        print(f"❌ 创建数据库表失败: {str(e)}")
        raise

def create_indexes():
    """创建索引"""
    db_config = get_db_config()
    connection_string = (
        f"postgresql://{db_config['user']}:{db_config['password']}"
        f"@{db_config['host']}:{db_config['port']}/{db_config['name']}"
    )

    try:
        engine = create_engine(connection_string)

        with engine.connect() as conn:
            # 定义要创建的索引
            indexes = [
                # 市场数据索引
                "CREATE INDEX IF NOT EXISTS idx_market_data_symbol_time ON market_data(symbol, timestamp);",
                "CREATE INDEX IF NOT EXISTS idx_market_data_exchange_symbol ON market_data(exchange, symbol);",
                "CREATE INDEX IF NOT EXISTS idx_market_data_timestamp ON market_data(timestamp);",

                # 预测结果索引
                "CREATE INDEX IF NOT EXISTS idx_predictions_symbol_timestamp ON predictions(symbol, timestamp);",
                "CREATE INDEX IF NOT EXISTS idx_predictions_confidence ON predictions(confidence_score);",
                "CREATE INDEX IF NOT EXISTS idx_predictions_model ON predictions(model_name);",

                # 订单索引
                "CREATE INDEX IF NOT EXISTS idx_orders_symbol_status ON orders(symbol, status);",
                "CREATE INDEX IF NOT EXISTS idx_orders_timestamp ON orders(created_at);",
                "CREATE INDEX IF NOT EXISTS idx_orders_exchange ON orders(exchange);",

                # 持仓索引
                "CREATE INDEX IF NOT EXISTS idx_positions_exchange_symbol ON positions(exchange, symbol);",
                "CREATE INDEX IF NOT EXISTS idx_positions_updated ON positions(updated_at);",

                # 系统日志索引
                "CREATE INDEX IF NOT EXISTS idx_system_logs_timestamp ON system_logs(timestamp);",
                "CREATE INDEX IF NOT EXISTS idx_system_logs_level ON system_logs(level);",
                "CREATE INDEX IF NOT EXISTS idx_system_logs_module ON system_logs(module);",

                # 风险指标索引
                "CREATE INDEX IF NOT EXISTS idx_risk_metrics_timestamp ON risk_metrics(timestamp);",

                # 策略配置索引
                "CREATE INDEX IF NOT EXISTS idx_strategies_active ON strategies(is_active);",

                # 性能指标索引
                "CREATE INDEX IF NOT EXISTS idx_performance_strategy_date ON performance_metrics(strategy_id, date);",
                "CREATE INDEX IF NOT EXISTS idx_performance_symbol_date ON performance_metrics(symbol, date);"
            ]

            for index_sql in indexes:
                try:
                    conn.execute(text(index_sql))
                except Exception as e:
                    print(f"创建索引警告: {str(e)}")

            conn.commit()
            print("✅ 数据库索引创建完成")

    except Exception as e:
        print(f"❌ 创建索引失败: {str(e)}")
        # 索引创建失败不应该中断整个初始化过程

def insert_initial_data():
    """插入初始数据"""
    db_config = get_db_config()
    connection_string = (
        f"postgresql://{db_config['user']}:{db_config['password']}"
        f"@{db_config['host']}:{db_config['port']}/{db_config['name']}"
    )

    try:
        engine = create_engine(connection_string)

        with engine.connect() as conn:
            # 插入默认策略配置
            strategies = [
                {
                    'name': 'default_momentum',
                    'description': '默认动量策略',
                    'config': {
                        'lookback_period': 20,
                        'entry_threshold': 0.02,
                        'exit_threshold': -0.01,
                        'position_size': 0.1
                    }
                },
                {
                    'name': 'ai_prediction_based',
                    'description': '基于AI预测的策略',
                    'config': {
                        'confidence_threshold': 0.7,
                        'prediction_horizon': 120,
                        'risk_adjusted_size': True
                    }
                }
            ]

            for strategy in strategies:
                try:
                    conn.execute(text("""
                        INSERT INTO strategies (name, description, config)
                        VALUES (:name, :description, :config::jsonb)
                        ON CONFLICT (name) DO NOTHING
                    """), strategy)
                except Exception as e:
                    print(f"插入策略数据警告: {str(e)}")

            # 插入初始风险指标
            try:
                conn.execute(text("""
                    INSERT INTO risk_metrics
                    (timestamp, total_capital, available_capital, used_capital)
                    VALUES (:timestamp, :total_capital, :available_capital, :used_capital)
                """), {
                    'timestamp': datetime.now(),
                    'total_capital': 10000.0,
                    'available_capital': 10000.0,
                    'used_capital': 0.0
                })
            except Exception as e:
                print(f"插入风险指标警告: {str(e)}")

            conn.commit()
            print("✅ 初始数据插入完成")

    except Exception as e:
        print(f"❌ 插入初始数据失败: {str(e)}")
        # 初始数据失败不应该中断整个初始化过程

def verify_database():
    """验证数据库"""
    db_config = get_db_config()
    connection_string = (
        f"postgresql://{db_config['user']}:{db_config['password']}"
        f"@{db_config['host']}:{db_config['port']}/{db_config['name']}"
    )

    try:
        engine = create_engine(connection_string)

        with engine.connect() as conn:
            # 检查表是否创建成功
            result = conn.execute(text("""
                SELECT table_name
                FROM information_schema.tables
                WHERE table_schema = 'public'
                ORDER BY table_name
            """))

            tables = [row[0] for row in result.fetchall()]
            expected_tables = [
                'market_data', 'predictions', 'orders', 'positions',
                'system_logs', 'risk_metrics', 'strategies', 'performance_metrics'
            ]

            print("📊 数据库表验证:")
            for table in expected_tables:
                if table in tables:
                    print(f"  ✅ {table}")
                else:
                    print(f"  ❌ {table} (缺失)")

            # 检查索引数量
            index_result = conn.execute(text("""
                SELECT COUNT(*) as index_count
                FROM pg_indexes
                WHERE schemaname = 'public'
                AND indexname LIKE 'idx_%'
            """))

            index_count = index_result.fetchone()[0]
            print(f"📈 创建索引数量: {index_count}")

            print("✅ 数据库验证完成")

    except Exception as e:
        print(f"❌ 数据库验证失败: {str(e)}")

def main():
    """主函数"""
    print("🚀 开始初始化 QuantHub 数据库...")
    print("=" * 50)

    try:
        # 加载环境变量
        load_environment()

        # 检查必需的环境变量
        if not os.getenv('DB_PASSWORD'):
            print("❌ 错误: 未设置 DB_PASSWORD 环境变量")
            print("请检查 .env.secrets 文件")
            return False

        # 执行初始化步骤
        print("📦 1. 创建数据库...")
        create_database()

        print("📋 2. 创建数据表...")
        create_tables()

        print("🔍 3. 创建索引...")
        create_indexes()

        print("💾 4. 插入初始数据...")
        insert_initial_data()

        print("✅ 5. 验证数据库...")
        verify_database()

        print("\n🎉 数据库初始化成功！")
        print("=" * 50)
        print("📊 数据库信息:")
        print(f"   主机: {os.getenv('DB_HOST', 'localhost')}")
        print(f"   端口: {os.getenv('DB_PORT', '5432')}")
        print(f"   名称: {os.getenv('DB_NAME', 'quanthub_crypto')}")
        print(f"   用户: {os.getenv('DB_USER', 'quanthub_user')}")
        print("")
        print("🔗 连接字符串示例:")
        print(f"   postgresql://{os.getenv('DB_USER', 'quanthub_user')}:<password>@{os.getenv('DB_HOST', 'localhost')}:{os.getenv('DB_PORT', '5432')}/{os.getenv('DB_NAME', 'quanthub_crypto')}")

        return True

    except Exception as e:
        print(f"\n❌ 数据库初始化失败: {str(e)}")
        print("\n🔧 故障排除建议:")
        print("   1. 检查 PostgreSQL 是否运行: docker ps")
        print("   2. 检查环境变量配置: cat .env.secrets")
        print("   3. 检查网络连接: telnet localhost 5432")
        print("   4. 查看详细日志: docker-compose logs postgres")

        return False

if __name__ == '__main__':
    success = main()
    sys.exit(0 if success else 1)