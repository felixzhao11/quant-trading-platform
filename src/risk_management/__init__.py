"""
风险管理模块

集成专业的风险控制系统，提供实时监控、风险预算和智能减仓功能。
"""

from .risk_engine import RiskEngine
from .monitor_manager import MonitorManager
from .budget_allocator import BudgetAllocator
from .position_manager import PositionManager
from .alert_system import AlertSystem

__all__ = [
    'RiskEngine',
    'MonitorManager',
    'BudgetAllocator',
    'PositionManager',
    'AlertSystem'
]

__version__ = '1.0.0'
__author__ = 'QuantHub Team'