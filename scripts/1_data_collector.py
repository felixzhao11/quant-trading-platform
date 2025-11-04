#!/usr/bin/env python3
"""
数字货币数据收集器

实时收集来自多个交易所的数字货币数据
"""

import asyncio
import logging
import sys
import os
import json
import time
from datetime import datetime, timedelta
from typing import Dict, List, Optional
import pandas as pd
import ccxt
import redis
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

# 添加项目路径
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

try:
    from src.utils.config import ConfigManager
    from src.utils.logging import setup_logging
except ImportError:
    # 如果utils模块不存在，使用基础配置
    class ConfigManager:
        def __init__(self, config_path):
            self.config_path = config_path

        def get_config(self):
            import yaml
            with open(self.config_path, 'r', encoding='utf-8') as f:
                return yaml.safe_load(f)

    def setup_logging(config):
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )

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
        self.symbols = config.get('crypto_data', {}).get('symbols', ['BTC/USDT', 'ETH/USDT'])
        self.timeframes = config.get('crypto_data', {}).get('timeframes', ['1m', '5m'])
        self.running = False
        self.collection_interval = 60  # 60秒收集一次实时数据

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
            db_config = self.config.get('database', {}).get('primary', {})
            connection_string = (
                f"postgresql://{db_config.get('user', 'quanthub_user')}:"
                f"{db_config.get('password', '')}@"
                f"{db_config.get('host', 'localhost')}:"
                f"{db_config.get('port', 5432)}/"
                f"{db_config.get('name', 'quanthub_crypto')}"
            )

            self.engine = create_engine(connection_string)
            self.SessionLocal = sessionmaker(bind=self.engine)

            logger.info("数据库连接初始化完成")

        except Exception as e:
            logger.error(f"数据库初始化失败: {str(e)}")
            # 不抛出异常，允许在数据库不可用时继续运行

    def init_redis(self):
        """初始化Redis连接"""
        try:
            redis_config = self.config.get('database', {}).get('redis', {})
            self.redis_client = redis.Redis(
                host=redis_config.get('host', 'localhost'),
                port=redis_config.get('port', 6379),
                db=redis_config.get('db', 0),
                password=redis_config.get('password'),
                decode_responses=True
            )

            # 测试连接
            self.redis_client.ping()
            logger.info("Redis连接初始化完成")

        except Exception as e:
            logger.warning(f"Redis初始化失败: {str(e)}")
            self.redis_client = None

    def init_exchanges(self):
        """初始化交易所连接"""
        try:
            exchanges_config = self.config.get('crypto_data', {}).get('exchanges', {})

            for exchange_name, exchange_config in exchanges_config.items():
                try:
                    if exchange_name == 'binance':
                        # 检查是否提供了有效的API密钥
                        api_key = exchange_config.get('api_key', '')
                        secret_key = exchange_config.get('secret_key', '')

                        if api_key and secret_key and len(api_key) == 64:
                            # 尝试使用API密钥
                            try:
                                test_exchange = ccxt.binance({
                                    'apiKey': api_key,
                                    'secret': secret_key,
                                    'sandbox': exchange_config.get('testnet', True),
                                    'enableRateLimit': True,
                                    'timeout': 30000,
                                    'options': {'defaultType': 'spot'},
                                })
                                # 测试API密钥是否有效
                                test_exchange.fetch_balance()
                                self.exchanges[exchange_name] = test_exchange
                                logger.info(f"使用API密钥连接到 {exchange_name}")
                                continue
                            except Exception as api_error:
                                logger.warning(f"API密钥无效，使用公共模式: {str(api_error)}")

                        # 使用公共API模式（不需要API密钥）
                        self.exchanges[exchange_name] = ccxt.binance({
                            'sandbox': exchange_config.get('testnet', True),
                            'enableRateLimit': True,
                            'timeout': 30000,
                            'options': {
                                'defaultType': 'spot',
                            },
                        })
                        logger.info(f"使用公共API模式连接到 {exchange_name}")
                    elif exchange_name == 'okx':
                        self.exchanges[exchange_name] = ccxt.okx({
                            'apiKey': exchange_config.get('api_key', ''),
                            'secret': exchange_config.get('secret_key', ''),
                            'password': exchange_config.get('passphrase', ''),
                            'sandbox': exchange_config.get('sandbox', True),
                            'enableRateLimit': True,
                            'timeout': 30000,
                        })

                    logger.info(f"交易所 {exchange_name} 初始化完成")

                except Exception as e:
                    logger.error(f"交易所 {exchange_name} 初始化失败: {str(e)}")

        except Exception as e:
            logger.error(f"交易所初始化失败: {str(e)}")

    def get_historical_data(self, exchange_name: str, symbol: str, timeframe: str, limit: int = 1000):
        """
        获取历史数据

        Args:
            exchange_name: 交易所名称
            symbol: 交易对
            timeframe: 时间框架
            limit: 数据条数
        """
        try:
            if exchange_name not in self.exchanges:
                logger.warning(f"交易所 {exchange_name} 未初始化")
                return None

            exchange = self.exchanges[exchange_name]

            # 检查交易所是否支持该交易对
            if not exchange.has['fetchOHLCV']:
                logger.warning(f"交易所 {exchange_name} 不支持获取OHLCV数据")
                return None

            # 获取历史数据
            ohlcv = exchange.fetch_ohlcv(symbol, timeframe, limit=limit)

            if not ohlcv:
                logger.warning(f"未获取到数据: {exchange_name} {symbol} {timeframe}")
                return None

            # 转换为DataFrame
            df = pd.DataFrame(ohlcv, columns=['timestamp', 'open', 'high', 'low', 'close', 'volume'])
            df['timestamp'] = pd.to_datetime(df['timestamp'], unit='ms')

            # 添加amount列 (volume * close)
            df['amount'] = df['volume'] * df['close']

            logger.info(f"获取历史数据: {exchange_name} {symbol} {timeframe} {len(df)} 条")

            return df

        except Exception as e:
            logger.error(f"获取历史数据失败 {exchange_name} {symbol} {timeframe}: {str(e)}")
            return None

    def save_to_database(self, exchange: str, symbol: str, timeframe: str, df: pd.DataFrame):
        """保存数据到数据库"""
        try:
            with self.SessionLocal() as session:
                saved_count = 0
                for _, row in df.iterrows():
                    try:
                        # 使用UPSERT避免重复数据
                        session.execute(text("""
                            INSERT INTO market_data
                            (exchange, symbol, timeframe, timestamp, open_price, high_price, low_price, close_price, volume, amount)
                            VALUES (:exchange, :symbol, :timeframe, :timestamp, :open, :high, :low, :close, :volume, :amount)
                            ON CONFLICT (exchange, symbol, timeframe, timestamp)
                            DO UPDATE SET
                                open_price = EXCLUDED.open_price,
                                high_price = EXCLUDED.high_price,
                                low_price = EXCLUDED.low_price,
                                close_price = EXCLUDED.close_price,
                                volume = EXCLUDED.volume,
                                amount = EXCLUDED.amount
                        """), {
                            'exchange': exchange,
                            'symbol': symbol,
                            'timeframe': timeframe,
                            'timestamp': row['timestamp'],
                            'open': float(row['open']),
                            'high': float(row['high']),
                            'low': float(row['low']),
                            'close': float(row['close']),
                            'volume': float(row['volume']),
                            'amount': float(row['amount'])
                        })
                        saved_count += 1

                    except Exception as e:
                        logger.error(f"保存单条数据失败: {str(e)}")

                session.commit()
                logger.debug(f"保存数据到数据库: {exchange} {symbol} {timeframe} {saved_count} 条")

        except Exception as e:
            logger.error(f"保存数据失败: {str(e)}")

    def get_realtime_data(self, exchange_name: str, symbol: str):
        """获取实时数据"""
        try:
            if exchange_name not in self.exchanges:
                return None

            exchange = self.exchanges[exchange_name]

            # 获取实时价格
            ticker = exchange.fetch_ticker(symbol)

            if ticker:
                realtime_data = {
                    'exchange': exchange_name,
                    'symbol': symbol,
                    'price': ticker.get('last'),
                    'bid': ticker.get('bid'),
                    'ask': ticker.get('ask'),
                    'volume': ticker.get('baseVolume'),
                    'quote_volume': ticker.get('quoteVolume'),
                    'high': ticker.get('high'),
                    'low': ticker.get('low'),
                    'change': ticker.get('change'),
                    'percentage': ticker.get('percentage'),
                    'timestamp': datetime.now().isoformat()
                }

                return realtime_data

        except Exception as e:
            logger.error(f"获取实时数据失败 {exchange_name} {symbol}: {str(e)}")
            return None

    def save_realtime_to_redis(self, realtime_data: Dict):
        """保存实时数据到Redis"""
        try:
            if not self.redis_client:
                return

            key = f"realtime:{realtime_data['exchange']}:{realtime_data['symbol']}"
            self.redis_client.setex(
                key,
                60,  # 60秒过期
                json.dumps(realtime_data)
            )

            # 同时保存到实时数据列表
            list_key = "realtime_data_list"
            self.redis_client.lpush(list_key, json.dumps(realtime_data))
            self.redis_client.ltrim(list_key, 0, 1000)  # 只保留最新1000条

        except Exception as e:
            logger.error(f"保存实时数据到Redis失败: {str(e)}")

    async def collect_historical_data(self):
        """收集历史数据"""
        logger.info("开始收集历史数据...")

        tasks = []
        for exchange_name in self.exchanges.keys():
            for symbol in self.symbols:
                for timeframe in self.timeframes:
                    if timeframe in ['5m', '1h', '4h', '1d']:  # 收集中长期历史数据，排除1m
                        tasks.append(self._collect_historical_data_for_symbol(exchange_name, symbol, timeframe))

        # 并行执行
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)

        logger.info("历史数据收集完成")

    async def _collect_historical_data_for_symbol(self, exchange_name: str, symbol: str, timeframe: str):
        """为特定交易对收集历史数据"""
        try:
            df = self.get_historical_data(exchange_name, symbol, timeframe, 1000)
            if df is not None and not df.empty:
                self.save_to_database(exchange_name, symbol, timeframe, df)
                logger.info(f"历史数据收集完成: {exchange_name} {symbol} {timeframe}")
        except Exception as e:
            logger.error(f"收集历史数据失败 {exchange_name} {symbol} {timeframe}: {str(e)}")

    async def collect_realtime_data(self):
        """收集实时数据"""
        while self.running:
            try:
                start_time = time.time()

                for exchange_name, exchange in self.exchanges.items():
                    for symbol in self.symbols:
                        try:
                            # 获取实时数据
                            realtime_data = self.get_realtime_data(exchange_name, symbol)

                            if realtime_data:
                                # 保存到Redis
                                self.save_realtime_to_redis(realtime_data)

                                # 每分钟都保存到数据库作为1m数据
                                await self._save_realtime_to_database(realtime_data)

                                logger.debug(f"实时数据: {exchange_name} {symbol} ${realtime_data.get('price', 'N/A')}")

                        except Exception as e:
                            logger.error(f"处理实时数据失败 {exchange_name} {symbol}: {str(e)}")

                # 计算剩余等待时间
                elapsed = time.time() - start_time
                wait_time = max(0, self.collection_interval - elapsed)

                if wait_time > 0:
                    await asyncio.sleep(wait_time)

            except Exception as e:
                logger.error(f"实时数据收集循环异常: {str(e)}")
                await asyncio.sleep(10)

    async def _save_realtime_to_database(self, realtime_data: Dict):
        """将实时数据保存到数据库"""
        try:
            with self.SessionLocal() as session:
                # 转换为1分钟K线格式
                timestamp = datetime.fromisoformat(realtime_data['timestamp'].replace('Z', '+00:00'))

                session.execute(text("""
                    INSERT INTO market_data
                    (exchange, symbol, timeframe, timestamp, open_price, high_price, low_price, close_price, volume, amount)
                    VALUES (:exchange, :symbol, :timeframe, :timestamp, :open, :high, :low, :close, :volume, :amount)
                    ON CONFLICT (exchange, symbol, timeframe, timestamp)
                    DO UPDATE SET
                        open_price = EXCLUDED.open_price,
                        high_price = EXCLUDED.high_price,
                        low_price = EXCLUDED.low_price,
                        close_price = EXCLUDED.close_price,
                        volume = EXCLUDED.volume,
                        amount = EXCLUDED.amount
                """), {
                    'exchange': realtime_data['exchange'],
                    'symbol': realtime_data['symbol'],
                    'timeframe': '1m',
                    'timestamp': timestamp,
                    'open': realtime_data.get('price', 0),
                    'high': realtime_data.get('high', realtime_data.get('price', 0)),
                    'low': realtime_data.get('low', realtime_data.get('price', 0)),
                    'close': realtime_data.get('price', 0),
                    'volume': realtime_data.get('volume', 0),
                    'amount': realtime_data.get('quote_volume', 0)
                })

                session.commit()

        except Exception as e:
            logger.error(f"保存实时数据到数据库失败: {str(e)}")

    async def run_data_collection(self):
        """运行数据收集主循环"""
        self.running = True
        logger.info("开始数据收集服务...")

        try:
            # 首先收集历史数据
            await self.collect_historical_data()

            # 启动实时数据收集
            logger.info("开始实时数据收集...")
            await self.collect_realtime_data()

        except KeyboardInterrupt:
            logger.info("数据收集被用户中断")
        except Exception as e:
            logger.error(f"数据收集异常: {str(e)}")
        finally:
            self.running = False
            logger.info("数据收集服务停止")

    def stop(self):
        """停止数据收集"""
        self.running = False


class DataCollectorService:
    """数据收集服务主类"""

    def __init__(self, config: Dict):
        """
        初始化数据收集服务

        Args:
            config: 配置字典
        """
        self.config = config
        self.collector = None

    async def start(self):
        """启动数据收集服务"""
        try:
            self.collector = CryptoDataCollector(self.config)
            await self.collector.run_data_collection()
        except Exception as e:
            logger.error(f"数据收集服务启动失败: {str(e)}")

    def stop(self):
        """停止数据收集服务"""
        if self.collector:
            self.collector.stop()


def load_config():
    """加载配置"""
    try:
        import os
        from dotenv import load_dotenv

        # 加载环境变量
        load_dotenv('.env')
        load_dotenv('.env.secrets')

        # 读取配置文件
        config_manager = ConfigManager('config/config.yaml')
        config = config_manager.get_config()

        # 替换环境变量
        def replace_env_vars(obj):
            if isinstance(obj, dict):
                return {k: replace_env_vars(v) for k, v in obj.items()}
            elif isinstance(obj, list):
                return [replace_env_vars(item) for item in obj]
            elif isinstance(obj, str) and obj.startswith('${') and obj.endswith('}'):
                env_var = obj[2:-1]
                return os.getenv(env_var, obj)
            else:
                return obj

        return replace_env_vars(config)

    except Exception as e:
        logger.error(f"加载配置失败: {str(e)}")
        # 返回默认配置
        return {
            'crypto_data': {
                'symbols': ['BTC/USDT', 'ETH/USDT'],
                'timeframes': ['1m', '5m', '1h'],
                'exchanges': {
                    'binance': {
                        'testnet': True
                    }
                }
            },
            'database': {
                'primary': {
                    'host': 'localhost',
                    'port': 5432,
                    'name': 'quanthub_crypto',
                    'user': 'quanthub_user',
                    'password': os.getenv('DB_PASSWORD', 'quanthub123')
                },
                'redis': {
                    'host': 'localhost',
                    'port': 6379,
                    'db': 0,
                    'password': os.getenv('REDIS_PASSWORD', 'redis_password')
                }
            }
        }


async def main():
    """主函数"""
    # 加载配置
    config = load_config()

    # 设置日志
    setup_logging(config.get('logging', {}))

    logger.info("启动数字货币数据收集服务...")

    # 创建数据收集服务
    service = DataCollectorService(config)

    try:
        # 启动服务
        await service.start()
    except KeyboardInterrupt:
        logger.info("程序被用户中断")
    except Exception as e:
        logger.error(f"程序异常: {str(e)}")
        import traceback
        traceback.print_exc()
    finally:
        service.stop()
        logger.info("数据收集服务已停止")


if __name__ == '__main__':
    # 确保日志目录存在
    os.makedirs('logs/app', exist_ok=True)

    # 运行主程序
    asyncio.run(main())