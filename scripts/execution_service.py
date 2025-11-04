#!/usr/bin/env python3
"""
交易执行服务

自动化交易执行和订单管理
"""

import asyncio
import logging
import sys
import os
import json
import uuid
import time
from datetime import datetime, timedelta
from typing import Dict, List, Optional
from dataclasses import dataclass
from enum import Enum
import pandas as pd
import numpy as np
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


class OrderSide(Enum):
    """订单方向"""
    BUY = "BUY"
    SELL = "SELL"


class OrderType(Enum):
    """订单类型"""
    MARKET = "MARKET"
    LIMIT = "LIMIT"
    STOP = "STOP"


class OrderStatus(Enum):
    """订单状态"""
    PENDING = "PENDING"
    SUBMITTED = "SUBMITTED"
    PARTIAL_FILLED = "PARTIAL_FILLED"
    FILLED = "FILLED"
    CANCELLED = "CANCELLED"
    REJECTED = "REJECTED"


@dataclass
class Order:
    """订单数据类"""
    order_id: str
    symbol: str
    side: OrderSide
    order_type: OrderType
    quantity: float
    price: Optional[float] = None
    status: OrderStatus = OrderStatus.PENDING
    filled_quantity: float = 0.0
    avg_fill_price: float = 0.0
    commission: float = 0.0
    created_time: datetime = None
    updated_time: datetime = None
    metadata: Dict = None

    def __post_init__(self):
        if self.created_time is None:
            self.created_time = datetime.now()
        if self.updated_time is None:
            self.updated_time = datetime.now()
        if self.metadata is None:
            self.metadata = {}

    def to_dict(self) -> Dict:
        """转换为字典"""
        return {
            'order_id': self.order_id,
            'symbol': self.symbol,
            'side': self.side.value,
            'type': self.order_type.value,
            'quantity': self.quantity,
            'price': self.price,
            'status': self.status.value,
            'filled_quantity': self.filled_quantity,
            'avg_fill_price': self.avg_fill_price,
            'commission': self.commission,
            'created_time': self.created_time.isoformat(),
            'updated_time': self.updated_time.isoformat()
        }


class ExecutionEngine:
    """交易执行引擎"""

    def __init__(self, config: Dict):
        """
        初始化执行引擎

        Args:
            config: 配置字典
        """
        self.config = config
        self.execution_config = config.get('execution', {})
        self.exchange_config = config.get('crypto_data', {}).get('exchanges', {})

        # 订单管理
        self.active_orders: Dict[str, Order] = {}
        self.completed_orders: Dict[str, Order] = {}

        # 模拟模式
        self.simulation_mode = os.getenv('SIMULATION_MODE', 'true').lower() == 'true'
        self.trading_enabled = os.getenv('TRADING_ENABLED', 'false').lower() == 'true'

        # 初始化数据库连接
        self.init_database()

        # 初始化交易所连接
        self.init_exchanges()

        logger.info(f"交易执行引擎初始化完成 (模拟模式: {self.simulation_mode})")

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

            logger.info("执行引擎数据库连接初始化完成")

        except Exception as e:
            logger.warning(f"执行引擎数据库初始化失败: {str(e)}")

    def init_exchanges(self):
        """初始化交易所连接"""
        try:
            import ccxt

            # 这里可以初始化真实的交易所连接
            # 由于是模拟模式，暂时跳过
            if not self.simulation_mode:
                logger.warning("真实交易功能暂未实现，使用模拟模式")

        except Exception as e:
            logger.warning(f"交易所初始化失败: {str(e)}")

    def get_market_price(self, symbol: str) -> Optional[float]:
        """获取市场价格"""
        try:
            if self.simulation_mode:
                # 模拟市场价格
                mock_prices = {
                    'BTC/USDT': 43000.0 + np.random.normal(0, 1000),
                    'ETH/USDT': 2200.0 + np.random.normal(0, 100),
                    'BNB/USDT': 300.0 + np.random.normal(0, 20),
                    'ADA/USDT': 0.5 + np.random.normal(0, 0.05),
                    'SOL/USDT': 100.0 + np.random.normal(0, 10),
                    'DOT/USDT': 7.0 + np.random.normal(0, 1)
                }
                return mock_prices.get(symbol, 100.0)
            else:
                # 真实市场价格获取逻辑
                pass  # 待实现
                return None

        except Exception as e:
            logger.error(f"获取市场价格失败 {symbol}: {str(e)}")
            return None

    def submit_order(self, order: Order) -> bool:
        """提交订单"""
        try:
            if not self.trading_enabled and not self.simulation_mode:
                logger.warning("交易未启用，跳过订单提交")
                return False

            # 添加到活跃订单
            self.active_orders[order.order_id] = order
            order.status = OrderStatus.SUBMITTED
            order.updated_time = datetime.now()

            # 保存到数据库
            self.save_order(order)

            if self.simulation_mode:
                # 模拟订单执行
                self.simulate_order_execution(order)
            else:
                # 真实订单执行逻辑
                logger.warning("真实交易功能暂未实现")
                order.status = OrderStatus.REJECTED
                order.updated_time = datetime.now()
                self.save_order(order)

            logger.info(f"订单已提交: {order.order_id} {order.side.value} {order.quantity} {order.symbol}")
            return True

        except Exception as e:
            logger.error(f"订单提交失败: {str(e)}")
            return False

    def simulate_order_execution(self, order: Order):
        """模拟订单执行"""
        try:
            # 获取市场价格
            market_price = self.get_market_price(order.symbol)
            if market_price is None:
                order.status = OrderStatus.REJECTED
                logger.error(f"无法获取市场价格，订单被拒绝: {order.order_id}")
                return

            # 模拟执行延迟
            execution_delay = np.random.uniform(0.1, 2.0)  # 0.1-2秒延迟

            def execute_after_delay():
                time.sleep(execution_delay)

                # 计算执行价格
                if order.order_type == OrderType.MARKET:
                    # 市价单，使用市场价格
                    fill_price = market_price
                elif order.order_type == OrderType.LIMIT:
                    # 限价单，检查是否可以成交
                    if order.side == OrderSide.BUY and order.price >= market_price:
                        fill_price = market_price
                    elif order.side == OrderSide.SELL and order.price <= market_price:
                        fill_price = market_price
                    else:
                        # 限价单未成交
                        order.status = OrderStatus.CANCELLED
                        order.updated_time = datetime.now()
                        self.save_order(order)
                        logger.info(f"限价单未成交，已取消: {order.order_id}")
                        return

                # 模拟滑点
                slippage = np.random.normal(0, 0.001)  # 0.1% 标准差的滑点
                fill_price = fill_price * (1 + slippage)

                # 模拟佣金
                commission_rate = 0.001  # 0.1% 佣金
                commission = order.quantity * fill_price * commission_rate

                # 更新订单状态
                order.status = OrderStatus.FILLED
                order.filled_quantity = order.quantity
                order.avg_fill_price = fill_price
                order.commission = commission
                order.updated_time = datetime.now()
                order.metadata['slippage'] = slippage
                order.metadata['execution_delay'] = execution_delay

                # 移动到已完成订单
                self.completed_orders[order.order_id] = order
                del self.active_orders[order.order_id]

                # 保存到数据库
                self.save_order(order)

                logger.info(f"订单执行完成: {order.order_id} - 价格: ${fill_price:.2f}, 数量: {order.quantity}")

            # 异步执行
            import threading
            thread = threading.Thread(target=execute_after_delay)
            thread.daemon = True
            thread.start()

        except Exception as e:
            logger.error(f"模拟订单执行失败: {str(e)}")
            order.status = OrderStatus.REJECTED
            order.updated_time = datetime.now()
            self.save_order(order)

    def cancel_order(self, order_id: str) -> bool:
        """取消订单"""
        try:
            if order_id in self.active_orders:
                order = self.active_orders[order_id]
                order.status = OrderStatus.CANCELLED
                order.updated_time = datetime.now()

                # 移动到已完成订单
                self.completed_orders[order_id] = order
                del self.active_orders[order_id]

                # 保存到数据库
                self.save_order(order)

                logger.info(f"订单已取消: {order_id}")
                return True
            else:
                logger.warning(f"订单不存在或已完成: {order_id}")
                return False

        except Exception as e:
            logger.error(f"取消订单失败: {str(e)}")
            return False

    def save_order(self, order: Order):
        """保存订单到数据库"""
        try:
            with self.SessionLocal() as session:
                session.execute(text("""
                    INSERT INTO orders
                    (order_id, exchange, symbol, side, order_type, quantity, price,
                     status, filled_quantity, avg_fill_price, commission,
                     created_at, updated_at)
                    VALUES (:order_id, :exchange, :symbol, :side, :order_type, :quantity, :price,
                            :status, :filled_quantity, :avg_fill_price, :commission,
                            :created_at, :updated_at)
                    ON CONFLICT (order_id) DO UPDATE SET
                        status = EXCLUDED.status,
                        filled_quantity = EXCLUDED.filled_quantity,
                        avg_fill_price = EXCLUDED.avg_fill_price,
                        commission = EXCLUDED.commission,
                        updated_at = EXCLUDED.updated_at
                """), {
                    'order_id': order.order_id,
                    'exchange': 'simulation',
                    'symbol': order.symbol,
                    'side': order.side.value,
                    'order_type': order.order_type.value,
                    'quantity': order.quantity,
                    'price': order.price,
                    'status': order.status.value,
                    'filled_quantity': order.filled_quantity,
                    'avg_fill_price': order.avg_fill_price,
                    'commission': order.commission,
                    'created_at': order.created_time,
                    'updated_at': order.updated_time
                })

                session.commit()

        except Exception as e:
            logger.error(f"保存订单失败: {str(e)}")

    def get_active_orders(self) -> List[Order]:
        """获取活跃订单"""
        return list(self.active_orders.values())

    def get_completed_orders(self, limit: int = 100) -> List[Order]:
        """获取已完成订单"""
        return list(self.completed_orders.values())[-limit:]

    def create_order(self, symbol: str, side: str, order_type: str, quantity: float, price: float = None) -> str:
        """创建订单"""
        try:
            order_id = str(uuid.uuid4())
            order = Order(
                order_id=order_id,
                symbol=symbol,
                side=OrderSide(side.upper()),
                order_type=OrderType(order_type.upper()),
                quantity=quantity,
                price=price
            )

            if self.submit_order(order):
                return order_id
            else:
                return None

        except Exception as e:
            logger.error(f"创建订单失败: {str(e)}")
            return None

    async def execute_trading_signals(self, symbols: List[str]):
        """执行交易信号"""
        while True:
            try:
                # 这里应该有交易信号生成逻辑
                # 现在只是模拟一些简单的交易

                if self.trading_enabled or self.simulation_mode:
                    for symbol in symbols:
                        # 模拟简单的交易信号
                        if np.random.random() < 0.01:  # 1%概率生成交易信号
                            signal_type = np.random.choice(['BUY', 'SELL'])
                            quantity = np.random.uniform(0.001, 0.01)  # 0.001-0.01 BTC

                            logger.info(f"生成交易信号: {signal_type} {quantity} {symbol}")

                            # 创建订单
                            order_id = self.create_order(
                                symbol=symbol,
                                side=signal_type,
                                order_type='MARKET',
                                quantity=quantity
                            )

                            if order_id:
                                logger.info(f"交易信号已执行: {order_id}")

                # 等待下次检查
                await asyncio.sleep(30)  # 30秒检查一次

            except Exception as e:
                logger.error(f"交易信号执行异常: {str(e)}")
                await asyncio.sleep(60)

    async def run_execution_service(self, symbols: List[str]):
        """运行执行服务"""
        logger.info("启动交易执行服务...")

        # 启动交易信号执行
        await self.execute_trading_signals(symbols)


class ExecutionService:
    """执行服务主类"""

    def __init__(self, config: Dict):
        """
        初始化执行服务

        Args:
            config: 配置字典
        """
        self.config = config
        self.symbols = config.get('crypto_data', {}).get('symbols', ['BTC/USDT', 'ETH/USDT'])
        self.execution_engine = None
        self.running = False

    async def start(self):
        """启动执行服务"""
        self.running = True
        logger.info("启动交易执行服务...")

        try:
            # 创建执行引擎
            self.execution_engine = ExecutionEngine(self.config)
            await self.execution_engine.run_execution_service(self.symbols)

        except Exception as e:
            logger.error(f"执行服务启动失败: {str(e)}")
        finally:
            self.running = False
            logger.info("执行服务停止")

    def stop(self):
        """停止执行服务"""
        self.running = False
        if self.execution_engine:
            logger.info("停止执行引擎...")


def load_config():
    """加载配置"""
    try:
        config_manager = ConfigManager('config/config.yaml')
        return config_manager.get_config()
    except Exception as e:
        logger.error(f"加载配置失败: {str(e)}")
        # 返回默认配置
        return {
            'crypto_data': {
                'symbols': ['BTC/USDT', 'ETH/USDT']
            },
            'execution': {
                'order': {
                    'max_concurrent_orders': 50,
                    'order_timeout': 60
                }
            },
            'database': {
                'primary': {
                    'host': 'localhost',
                    'port': 5432,
                    'name': 'quanthub_crypto',
                    'user': 'quanthub_user'
                }
            }
        }


async def main():
    """主函数"""
    # 确保日志目录存在
    os.makedirs('logs/execution', exist_ok=True)

    # 加载配置
    config = load_config()

    # 设置日志
    setup_logging(config.get('logging', {}))

    logger.info("启动交易执行服务...")
    logger.info(f"模拟模式: {os.getenv('SIMULATION_MODE', 'true')}")
    logger.info(f"交易启用: {os.getenv('TRADING_ENABLED', 'false')}")

    # 创建执行服务
    service = ExecutionService(config)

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
        logger.info("交易执行服务已停止")


if __name__ == '__main__':
    asyncio.run(main())