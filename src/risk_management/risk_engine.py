"""
风险引擎

集成原有的风控框架，提供统一的风险管理接口。
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Tuple, Any
from datetime import datetime, timedelta
import logging
from dataclasses import dataclass
from enum import Enum

# 导入原有风控模块
from CapitalRiskMonitor import CapitalRiskMonitor
from PositionRiskMonitor import PositionRiskMonitor
from MarketRiskMonitor import MarketRiskMonitor
from maximumdrawdown import DrawdownMonitor, VolatilityMonitor, SharpeRatioMonitor
from RiskBudgetAllocation import RiskBudgetAllocator
from RBA import RiskBasedAllocator
from PositionData import PositionManager as OriginalPositionManager
from RealTimeRiskMonitorMulti_levelMonitoring import RealTimeRiskMonitor
from ResidualRiskManagement import ResidualRiskManager

logger = logging.getLogger(__name__)


class RiskLevel(Enum):
    """风险等级枚举"""
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


@dataclass
class RiskMetrics:
    """风险指标数据类"""
    total_capital: float
    current_drawdown: float
    volatility: float
    sharpe_ratio: float
    var: float
    concentration_risk: float
    leverage_ratio: float
    risk_score: float
    timestamp: datetime
    risk_level: RiskLevel


@dataclass
class RiskDecision:
    """风险决策数据类"""
    action: str  # 'HOLD', 'REDUCE', 'CLOSE', 'STOP'
    reason: str
    target_positions: Dict[str, float]
    urgency: int  # 1-5, 5最紧急
    timestamp: datetime


class RiskEngine:
    """风险引擎主类"""

    def __init__(self, config: Dict):
        """
        初始化风险引擎

        Args:
            config: 风险配置字典
        """
        self.config = config
        self.risk_limits = config.get('risk_limits', {})
        self.alert_thresholds = config.get('alert_thresholds', {})

        # 初始化各个监控器
        self._init_monitors()

        # 风险决策历史
        self.decision_history: List[RiskDecision] = []

        logger.info("风险引擎初始化完成")

    def _init_monitors(self):
        """初始化各个监控器"""
        try:
            # 资金风险监控器
            self.capital_monitor = CapitalRiskMonitor(
                initial_capital=self.config.get('initial_capital', 1000000),
                alert_threshold=self.alert_thresholds.get('capital', 0.1)
            )

            # 持仓风险监控器
            self.position_monitor = PositionRiskMonitor(
                max_single_position=self.risk_limits.get('max_single_position', 0.2),
                max_sector_exposure=self.risk_limits.get('max_sector_exposure', 0.4),
                leverage_limit=self.risk_limits.get('leverage_limit', 2.0)
            )

            # 市场风险监控器
            self.market_monitor = MarketRiskMonitor(
                volatility_threshold=self.alert_thresholds.get('volatility', 2.5),
                correlation_threshold=self.risk_limits.get('correlation', 0.8)
            )

            # 回撤监控器
            self.drawdown_monitor = DrawdownMonitor(
                warning_threshold=self.alert_thresholds.get('drawdown_warning', 0.14),
                stop_threshold=self.risk_limits.get('max_drawdown', 0.2)
            )

            # 风险预算分配器
            self.budget_allocator = RiskBudgetAllocator(
                total_risk_budget=self.risk_limits.get('total_risk_budget', 0.15),
                min_volatility=self.config.get('min_volatility', 0.05)
            )

            # 策略风险分配器
            self.strategy_allocator = RiskBasedAllocator(
                rebalance_threshold=self.config.get('rebalance_threshold', 0.05),
                transaction_cost_rate=self.config.get('transaction_cost', 0.001)
            )

            # 仓位管理器
            self.position_manager = OriginalPositionManager(
                config=self.config.get('position_config', {})
            )

            # 实时监控器
            self.realtime_monitor = RealTimeRiskMonitor(
                monitoring_levels=self.config.get('monitoring_levels', 4)
            )

            # 残差风险管理器
            self.residual_manager = ResidualRiskManager(
                max_residual_risk=self.risk_limits.get('max_residual_risk', 0.05)
            )

            logger.info("所有监控器初始化成功")

        except Exception as e:
            logger.error(f"监控器初始化失败: {str(e)}")
            raise

    def evaluate_risk(self,
                      portfolio_data: Dict,
                      market_data: Dict,
                      predictions: Optional[Dict] = None) -> RiskMetrics:
        """
        综合风险评估

        Args:
            portfolio_data: 投资组合数据
            market_data: 市场数据
            predictions: AI预测结果（可选）

        Returns:
            RiskMetrics: 综合风险指标
        """
        try:
            # 更新各个监控器
            capital_metrics = self.capital_monitor.update(portfolio_data)
            position_metrics = self.position_monitor.update(portfolio_data)
            market_metrics = self.market_monitor.update(market_data)
            drawdown_metrics = self.drawdown_monitor.update(portfolio_data)

            # 计算综合风险评分
            risk_score = self._calculate_risk_score(
                capital_metrics, position_metrics, market_metrics, drawdown_metrics
            )

            # 确定风险等级
            risk_level = self._determine_risk_level(risk_score)

            # 创建风险指标对象
            risk_metrics = RiskMetrics(
                total_capital=capital_metrics.get('total_capital', 0),
                current_drawdown=drawdown_metrics.get('current_drawdown', 0),
                volatility=market_metrics.get('volatility', 0),
                sharpe_ratio=capital_metrics.get('sharpe_ratio', 0),
                var=capital_metrics.get('var', 0),
                concentration_risk=position_metrics.get('concentration_risk', 0),
                leverage_ratio=position_metrics.get('leverage_ratio', 0),
                risk_score=risk_score,
                timestamp=datetime.now(),
                risk_level=risk_level
            )

            logger.info(f"风险评估完成，风险等级: {risk_level.value}, 评分: {risk_score:.2f}")

            return risk_metrics

        except Exception as e:
            logger.error(f"风险评估失败: {str(e)}")
            raise

    def make_risk_decision(self,
                          risk_metrics: RiskMetrics,
                          current_positions: Dict[str, float],
                          predictions: Optional[Dict] = None) -> RiskDecision:
        """
        基于风险指标做出决策

        Args:
            risk_metrics: 风险指标
            current_positions: 当前持仓
            predictions: AI预测结果

        Returns:
            RiskDecision: 风险决策
        """
        try:
            action = "HOLD"
            reason = "风险水平正常"
            urgency = 1
            target_positions = current_positions.copy()

            # 根据风险等级制定决策
            if risk_metrics.risk_level == RiskLevel.CRITICAL:
                action = "STOP"
                reason = f"风险等级达到临界水平(评分: {risk_metrics.risk_score:.2f})"
                urgency = 5
                target_positions = {symbol: 0 for symbol in current_positions}

            elif risk_metrics.risk_level == RiskLevel.HIGH:
                if risk_metrics.current_drawdown > self.risk_limits.get('max_drawdown', 0.2) * 0.8:
                    action = "REDUCE"
                    reason = f"回撤接近上限({risk_metrics.current_drawdown:.2%})"
                    urgency = 4
                    target_positions = self._calculate_reduction_positions(
                        current_positions, reduction_ratio=0.5
                    )
                elif risk_metrics.concentration_risk > self.risk_limits.get('max_concentration', 0.3):
                    action = "REDUCE"
                    reason = f"集中度过高({risk_metrics.concentration_risk:.2%})"
                    urgency = 3
                    target_positions = self._calculate_diversification_positions(
                        current_positions, portfolio_data={}
                    )

            elif risk_metrics.risk_level == RiskLevel.MEDIUM:
                # 中等风险，考虑预测结果
                if predictions:
                    action = "ADJUST"
                    reason = "基于预测结果调整仓位"
                    urgency = 2
                    target_positions = self._adjust_positions_by_prediction(
                        current_positions, predictions
                    )

            # 创建决策对象
            decision = RiskDecision(
                action=action,
                reason=reason,
                target_positions=target_positions,
                urgency=urgency,
                timestamp=datetime.now()
            )

            # 记录决策历史
            self.decision_history.append(decision)

            logger.info(f"风险决策: {action}, 原因: {reason}, 紧急程度: {urgency}")

            return decision

        except Exception as e:
            logger.error(f"风险决策失败: {str(e)}")
            # 返回保守决策
            return RiskDecision(
                action="HOLD",
                reason="风险评估异常，保持现状",
                target_positions=current_positions,
                urgency=1,
                timestamp=datetime.now()
            )

    def _calculate_risk_score(self,
                             capital_metrics: Dict,
                             position_metrics: Dict,
                             market_metrics: Dict,
                             drawdown_metrics: Dict) -> float:
        """
        计算综合风险评分

        Args:
            capital_metrics: 资金指标
            position_metrics: 持仓指标
            market_metrics: 市场指标
            drawdown_metrics: 回撤指标

        Returns:
            float: 风险评分 (0-10)
        """
        score = 0.0

        # 回撤评分 (0-3分)
        current_dd = drawdown_metrics.get('current_drawdown', 0)
        if current_dd > 0.2:
            score += 3.0
        elif current_dd > 0.15:
            score += 2.0
        elif current_dd > 0.1:
            score += 1.0

        # 波动率评分 (0-2分)
        volatility = market_metrics.get('volatility', 0)
        if volatility > 0.3:
            score += 2.0
        elif volatility > 0.2:
            score += 1.0

        # 集中度评分 (0-2分)
        concentration = position_metrics.get('concentration_risk', 0)
        if concentration > 0.5:
            score += 2.0
        elif concentration > 0.3:
            score += 1.0

        # 杠杆评分 (0-2分)
        leverage = position_metrics.get('leverage_ratio', 0)
        if leverage > 2.0:
            score += 2.0
        elif leverage > 1.5:
            score += 1.0

        # 市场风险评分 (0-1分)
        if market_metrics.get('market_stress', False):
            score += 1.0

        return min(score, 10.0)

    def _determine_risk_level(self, risk_score: float) -> RiskLevel:
        """
        根据风险评分确定风险等级

        Args:
            risk_score: 风险评分

        Returns:
            RiskLevel: 风险等级
        """
        if risk_score >= 7.0:
            return RiskLevel.CRITICAL
        elif risk_score >= 5.0:
            return RiskLevel.HIGH
        elif risk_score >= 3.0:
            return RiskLevel.MEDIUM
        else:
            return RiskLevel.LOW

    def _calculate_reduction_positions(self,
                                      current_positions: Dict[str, float],
                                      reduction_ratio: float) -> Dict[str, float]:
        """
        计算减仓目标仓位

        Args:
            current_positions: 当前仓位
            reduction_ratio: 减仓比例

        Returns:
            Dict[str, float]: 目标仓位
        """
        return {symbol: position * (1 - reduction_ratio)
                for symbol, position in current_positions.items()}

    def _calculate_diversification_positions(self,
                                           current_positions: Dict[str, float],
                                           portfolio_data: Dict) -> Dict[str, float]:
        """
        计算分散化目标仓位

        Args:
            current_positions: 当前仓位
            portfolio_data: 投资组合数据

        Returns:
            Dict[str, float]: 目标仓位
        """
        # 简化实现：等权重分配
        if not current_positions:
            return {}

        total_value = sum(current_positions.values())
        equal_weight = total_value / len(current_positions)

        return {symbol: equal_weight for symbol in current_positions}

    def _adjust_positions_by_prediction(self,
                                       current_positions: Dict[str, float],
                                       predictions: Dict) -> Dict[str, float]:
        """
        基于预测结果调整仓位

        Args:
            current_positions: 当前仓位
            predictions: 预测结果

        Returns:
            Dict[str, float]: 调整后的仓位
        """
        adjusted_positions = current_positions.copy()

        for symbol, (pred_df, confidence) in predictions.items():
            if symbol in current_positions and confidence > 0.7:
                # 根据预测置信度调整仓位
                adjustment_factor = 1.0 + (confidence - 0.7) * 0.5  # 最多增加15%
                adjusted_positions[symbol] *= adjustment_factor

        return adjusted_positions

    def get_risk_summary(self) -> Dict:
        """
        获取风险摘要

        Returns:
            Dict: 风险摘要
        """
        return {
            'monitors': {
                'capital': self.capital_monitor.get_summary(),
                'position': self.position_monitor.get_summary(),
                'market': self.market_monitor.get_summary(),
                'drawdown': self.drawdown_monitor.get_summary()
            },
            'recent_decisions': [
                {
                    'action': d.action,
                    'reason': d.reason,
                    'urgency': d.urgency,
                    'timestamp': d.timestamp.isoformat()
                }
                for d in self.decision_history[-10:]  # 最近10个决策
            ],
            'alert_status': self.realtime_monitor.get_alert_status()
        }