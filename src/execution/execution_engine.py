"""
执行引擎

高性能订单执行引擎，支持多种券商接口和智能执行策略。
"""

import asyncio
import uuid
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Callable
from dataclasses import dataclass, field
from enum import Enum
import logging
import pandas as pd
import numpy as np
from concurrent.futures import ThreadPoolExecutor
import time

logger = logging.getLogger(__name__)


class OrderType(Enum):
    """订单类型"""
    MARKET = "MARKET"
    LIMIT = "LIMIT"
    STOP = "STOP"
    STOP_LIMIT = "STOP_LIMIT"


class OrderSide(Enum):
    """订单方向"""
    BUY = "BUY"
    SELL = "SELL"


class OrderStatus(Enum):
    """订单状态"""
    PENDING = "PENDING"
    SUBMITTED = "SUBMITTED"
    PARTIAL_FILLED = "PARTIAL_FILLED"
    FILLED = "FILLED"
    CANCELLED = "CANCELLED"
    REJECTED = "REJECTED"
    EXPIRED = "EXPIRED"


@dataclass
class Order:
    """订单数据类"""
    symbol: str
    side: OrderSide
    order_type: OrderType
    quantity: float
    price: Optional[float] = None
    stop_price: Optional[float] = None
    time_in_force: str = "GTC"  # Good Till Cancelled
    order_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    parent_id: Optional[str] = None
    status: OrderStatus = OrderStatus.PENDING
    filled_quantity: float = 0.0
    avg_fill_price: float = 0.0
    created_time: datetime = field(default_factory=datetime.now)
    updated_time: datetime = field(default_factory=datetime.now)
    commission: float = 0.0
    slippage: float = 0.0
    metadata: Dict[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        if self.order_type == OrderType.LIMIT and self.price is None:
            raise ValueError("限价单必须指定价格")
        if self.order_type in [OrderType.STOP, OrderType.STOP_LIMIT] and self.stop_price is None:
            raise ValueError("止损单必须指定止损价格")

    @property
    def remaining_quantity(self) -> float:
        """剩余数量"""
        return self.quantity - self.filled_quantity

    @property
    def is_complete(self) -> bool:
        """是否完全成交"""
        return self.status == OrderStatus.FILLED

    @property
    def is_active(self) -> bool:
        """是否活跃"""
        return self.status in [OrderStatus.PENDING, OrderStatus.SUBMITTED, OrderStatus.PARTIAL_FILLED]

    def to_dict(self) -> Dict:
        """转换为字典"""
        return {
            'order_id': self.order_id,
            'symbol': self.symbol,
            'side': self.side.value,
            'type': self.order_type.value,
            'quantity': self.quantity,
            'price': self.price,
            'stop_price': self.stop_price,
            'status': self.status.value,
            'filled_quantity': self.filled_quantity,
            'avg_fill_price': self.avg_fill_price,
            'commission': self.commission,
            'slippage': self.slippage,
            'created_time': self.created_time.isoformat(),
            'updated_time': self.updated_time.isoformat()
        }


@dataclass
class ExecutionReport:
    """执行报告"""
    order_id: str
    symbol: str
    side: OrderSide
    quantity: float
    price: float
    timestamp: datetime
    commission: float
    slippage: float
    execution_id: str = field(default_factory=lambda: str(uuid.uuid4()))


class ExecutionEngine:
    """执行引擎"""

    def __init__(self, config: Dict):
        """
        初始化执行引擎

        Args:
            config: 配置字典
        """
        self.config = config
        self.max_concurrent_orders = config.get('max_concurrent_orders', 100)
        self.order_timeout = config.get('order_timeout', 30)  # 秒
        self.retry_attempts = config.get('retry_attempts', 3)

        # 订单管理
        self.active_orders: Dict[str, Order] = {}
        self.completed_orders: Dict[str, Order] = {}
        self.execution_reports: List[ExecutionReport] = []

        # 执行器
        self.executor = ThreadPoolExecutor(max_workers=10)
        self.is_running = False

        # 事件回调
        self.order_callbacks: Dict[str, List[Callable]] = {
            'on_order_submitted': [],
            'on_order_filled': [],
            'on_order_cancelled': [],
            'on_order_rejected': []
        }

        logger.info("执行引擎初始化完成")

    async def start(self):
        """启动执行引擎"""
        self.is_running = True
        logger.info("执行引擎已启动")

    async def stop(self):
        """停止执行引擎"""
        self.is_running = False

        # 取消所有活跃订单
        for order in list(self.active_orders.values()):
            await self.cancel_order(order.order_id)

        self.executor.shutdown(wait=True)
        logger.info("执行引擎已停止")

    def submit_order(self, order: Order) -> bool:
        """
        提交订单

        Args:
            order: 订单对象

        Returns:
            bool: 是否提交成功
        """
        try:
            # 检查并发订单限制
            if len(self.active_orders) >= self.max_concurrent_orders:
                logger.warning(f"活跃订单数量已达上限: {self.max_concurrent_orders}")
                return False

            # 添加到活跃订单
            self.active_orders[order.order_id] = order
            order.status = OrderStatus.SUBMITTED
            order.updated_time = datetime.now()

            # 异步执行订单
            asyncio.create_task(self._execute_order(order))

            # 触发回调
            await self._trigger_callbacks('on_order_submitted', order)

            logger.info(f"订单已提交: {order.order_id} {order.side.value} {order.quantity} {order.symbol}")
            return True

        except Exception as e:
            logger.error(f"订单提交失败: {str(e)}")
            return False

    async def cancel_order(self, order_id: str) -> bool:
        """
        取消订单

        Args:
            order_id: 订单ID

        Returns:
            bool: 是否取消成功
        """
        try:
            if order_id not in self.active_orders:
                logger.warning(f"订单不存在: {order_id}")
                return False

            order = self.active_orders[order_id]
            order.status = OrderStatus.CANCELLED
            order.updated_time = datetime.now()

            # 移动到已完成订单
            self.completed_orders[order_id] = order
            del self.active_orders[order_id]

            # 触发回调
            await self._trigger_callbacks('on_order_cancelled', order)

            logger.info(f"订单已取消: {order_id}")
            return True

        except Exception as e:
            logger.error(f"取消订单失败: {str(e)}")
            return False

    async def _execute_order(self, order: Order):
        """
        执行订单

        Args:
            order: 订单对象
        """
        try:
            start_time = time.time()

            # 根据订单类型执行不同的策略
            if order.order_type == OrderType.MARKET:
                await self._execute_market_order(order)
            elif order.order_type == OrderType.LIMIT:
                await self._execute_limit_order(order)
            elif order.order_type == OrderType.STOP:
                await self._execute_stop_order(order)
            elif order.order_type == OrderType.STOP_LIMIT:
                await self._execute_stop_limit_order(order)

            execution_time = time.time() - start_time
            logger.info(f"订单执行完成: {order.order_id}, 耗时: {execution_time:.3f}s")

        except Exception as e:
            logger.error(f"订单执行失败: {order.order_id}, 错误: {str(e)}")
            order.status = OrderStatus.REJECTED
            order.updated_time = datetime.now()
            await self._trigger_callbacks('on_order_rejected', order)

    async def _execute_market_order(self, order: Order):
        """执行市价单"""
        # 模拟立即成交
        await asyncio.sleep(0.1)  # 模拟网络延迟

        # 获取市场价格（这里需要实际的市场数据接口）
        market_price = await self._get_market_price(order.symbol)

        if market_price is None:
            raise ValueError("无法获取市场价格")

        # 计算滑点
        slippage = self._calculate_slippage(order, market_price)
        fill_price = market_price * (1 + slippage if order.side == OrderSide.BUY else 1 - slippage)

        # 计算佣金
        commission = self._calculate_commission(order.quantity, fill_price)

        # 更新订单状态
        order.status = OrderStatus.FILLED
        order.filled_quantity = order.quantity
        order.avg_fill_price = fill_price
        order.commission = commission
        order.slippage = slippage
        order.updated_time = datetime.now()

        # 移动到已完成订单
        self.completed_orders[order.order_id] = order
        del self.active_orders[order.order_id]

        # 创建执行报告
        report = ExecutionReport(
            order_id=order.order_id,
            symbol=order.symbol,
            side=order.side,
            quantity=order.quantity,
            price=fill_price,
            timestamp=datetime.now(),
            commission=commission,
            slippage=slippage
        )
        self.execution_reports.append(report)

        # 触发回调
        await self._trigger_callbacks('on_order_filled', order)

    async def _execute_limit_order(self, order: Order):
        """执行限价单"""
        timeout = time.time() + self.order_timeout

        while time.time() < timeout and order.status == OrderStatus.SUBMITTED:
            # 获取当前市场价格
            market_price = await self._get_market_price(order.symbol)

            if market_price is None:
                await asyncio.sleep(0.1)
                continue

            # 检查是否可以成交
            can_fill = False
            if order.side == OrderSide.BUY and market_price <= order.price:
                can_fill = True
            elif order.side == OrderSide.SELL and market_price >= order.price:
                can_fill = True

            if can_fill:
                # 成交
                slippage = self._calculate_slippage(order, order.price)
                fill_price = order.price * (1 + slippage if order.side == OrderSide.BUY else 1 - slippage)
                commission = self._calculate_commission(order.quantity, fill_price)

                order.status = OrderStatus.FILLED
                order.filled_quantity = order.quantity
                order.avg_fill_price = fill_price
                order.commission = commission
                order.slippage = slippage
                order.updated_time = datetime.now()

                self.completed_orders[order.order_id] = order
                del self.active_orders[order.order_id]

                report = ExecutionReport(
                    order_id=order.order_id,
                    symbol=order.symbol,
                    side=order.side,
                    quantity=order.quantity,
                    price=fill_price,
                    timestamp=datetime.now(),
                    commission=commission,
                    slippage=slippage
                )
                self.execution_reports.append(report)

                await self._trigger_callbacks('on_order_filled', order)
                break

            await asyncio.sleep(0.1)

        # 超时未成交
        if order.status == OrderStatus.SUBMITTED:
            order.status = OrderStatus.EXPIRED
            order.updated_time = datetime.now()
            self.completed_orders[order.order_id] = order
            del self.active_orders[order.order_id]

    async def _execute_stop_order(self, order: Order):
        """执行止损单"""
        # 等待触发价格
        timeout = time.time() + self.order_timeout * 10  # 止损单超时时间更长

        while time.time() < timeout and order.status == OrderStatus.SUBMITTED:
            market_price = await self._get_market_price(order.symbol)

            if market_price is None:
                await asyncio.sleep(0.1)
                continue

            # 检查是否触发
            triggered = False
            if order.side == OrderSide.BUY and market_price >= order.stop_price:
                triggered = True
            elif order.side == OrderSide.SELL and market_price <= order.stop_price:
                triggered = True

            if triggered:
                # 触发后转为市价单
                order.order_type = OrderType.MARKET
                await self._execute_market_order(order)
                break

            await asyncio.sleep(0.1)

        # 超时未触发
        if order.status == OrderStatus.SUBMITTED:
            order.status = OrderStatus.EXPIRED
            order.updated_time = datetime.now()
            self.completed_orders[order.order_id] = order
            del self.active_orders[order.order_id]

    async def _execute_stop_limit_order(self, order: Order):
        """执行止损限价单"""
        # 先等待触发价格，然后转为限价单
        timeout = time.time() + self.order_timeout * 10

        while time.time() < timeout and order.status == OrderStatus.SUBMITTED:
            market_price = await self._get_market_price(order.symbol)

            if market_price is None:
                await asyncio.sleep(0.1)
                continue

            # 检查是否触发
            triggered = False
            if order.side == OrderSide.BUY and market_price >= order.stop_price:
                triggered = True
            elif order.side == OrderSide.SELL and market_price <= order.stop_price:
                triggered = True

            if triggered:
                # 转为限价单
                order.order_type = OrderType.LIMIT
                await self._execute_limit_order(order)
                break

            await asyncio.sleep(0.1)

        # 超时未触发
        if order.status == OrderStatus.SUBMITTED:
            order.status = OrderStatus.EXPIRED
            order.updated_time = datetime.now()
            self.completed_orders[order.order_id] = order
            del self.active_orders[order.order_id]

    async def _get_market_price(self, symbol: str) -> Optional[float]:
        """
        获取市场价格

        Args:
            symbol: 交易标的

        Returns:
            Optional[float]: 市场价格
        """
        # 这里需要实现实际的市场数据接口
        # 暂时返回模拟价格
        import random
        return 100.0 + random.uniform(-1, 1)

    def _calculate_slippage(self, order: Order, price: float) -> float:
        """
        计算滑点

        Args:
            order: 订单
            price: 价格

        Returns:
            float: 滑点比例
        """
        # 简化的滑点计算
        base_slippage = self.config.get('base_slippage', 0.0001)  # 1bp
        volume_factor = min(order.quantity / 10000, 0.001)  # 数量影响
        return base_slippage + volume_factor

    def _calculate_commission(self, quantity: float, price: float) -> float:
        """
        计算佣金

        Args:
            quantity: 数量
            price: 价格

        Returns:
            float: 佣金
        """
        notional = quantity * price
        commission_rate = self.config.get('commission_rate', 0.0003)  # 3bp
        return notional * commission_rate

    async def _trigger_callbacks(self, event_type: str, order: Order):
        """触发事件回调"""
        callbacks = self.order_callbacks.get(event_type, [])
        for callback in callbacks:
            try:
                if asyncio.iscoroutinefunction(callback):
                    await callback(order)
                else:
                    callback(order)
            except Exception as e:
                logger.error(f"回调执行失败: {event_type}, {str(e)}")

    def register_callback(self, event_type: str, callback: Callable):
        """
        注册事件回调

        Args:
            event_type: 事件类型
            callback: 回调函数
        """
        if event_type not in self.order_callbacks:
            self.order_callbacks[event_type] = []
        self.order_callbacks[event_type].append(callback)

    def get_order_status(self, order_id: str) -> Optional[Order]:
        """
        获取订单状态

        Args:
            order_id: 订单ID

        Returns:
            Optional[Order]: 订单对象
        """
        if order_id in self.active_orders:
            return self.active_orders[order_id]
        elif order_id in self.completed_orders:
            return self.completed_orders[order_id]
        return None

    def get_active_orders(self) -> List[Order]:
        """获取所有活跃订单"""
        return list(self.active_orders.values())

    def get_execution_reports(self, symbol: Optional[str] = None,
                              start_time: Optional[datetime] = None,
                              end_time: Optional[datetime] = None) -> List[ExecutionReport]:
        """
        获取执行报告

        Args:
            symbol: 交易标的过滤
            start_time: 开始时间
            end_time: 结束时间

        Returns:
            List[ExecutionReport]: 执行报告列表
        """
        reports = self.execution_reports

        if symbol:
            reports = [r for r in reports if r.symbol == symbol]

        if start_time:
            reports = [r for r in reports if r.timestamp >= start_time]

        if end_time:
            reports = [r for r in reports if r.timestamp <= end_time]

        return reports

    def get_performance_metrics(self) -> Dict:
        """
        获取性能指标

        Returns:
            Dict: 性能指标
        """
        total_orders = len(self.completed_orders)
        successful_orders = len([o for o in self.completed_orders.values() if o.status == OrderStatus.FILLED])

        if successful_orders == 0:
            return {
                'total_orders': total_orders,
                'success_rate': 0.0,
                'avg_slippage': 0.0,
                'total_commission': 0.0
            }

        filled_orders = [o for o in self.completed_orders.values() if o.status == OrderStatus.FILLED]
        avg_slippage = np.mean([o.slippage for o in filled_orders])
        total_commission = sum([o.commission for o in filled_orders])

        return {
            'total_orders': total_orders,
            'successful_orders': successful_orders,
            'success_rate': successful_orders / total_orders if total_orders > 0 else 0,
            'avg_slippage': avg_slippage,
            'total_commission': total_commission,
            'active_orders': len(self.active_orders)
        }