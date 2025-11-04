"""
执行模块

提供高性能的订单执行和交易管理功能。
"""

from .execution_engine import ExecutionEngine
from .order_manager import OrderManager
from .broker_interface import BrokerInterface
from .slippage_controller import SlippageController

__all__ = [
    'ExecutionEngine',
    'OrderManager',
    'BrokerInterface',
    'SlippageController'
]

__version__ = '1.0.0'
__author__ = 'QuantHub Team'