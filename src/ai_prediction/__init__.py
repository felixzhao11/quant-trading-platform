"""
AI预测模块

集成Kronos深度学习模型，提供高精度价格预测和信号生成功能。
"""

from .prediction_engine import PredictionEngine
from .model_manager import ModelManager
from .signal_generator import SignalGenerator
from .kronos_integration import KronosIntegration

__all__ = [
    'PredictionEngine',
    'ModelManager',
    'SignalGenerator',
    'KronosIntegration'
]

__version__ = '1.0.0'
__author__ = 'QuantHub Team'