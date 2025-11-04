#!/usr/bin/env python3
"""
QuantHub 企业级量化交易平台主程序

整合AI预测、风险管理和执行引擎的完整交易系统。
"""

import asyncio
import argparse
import logging
import signal
import sys
from pathlib import Path
from typing import Dict, Any

import yaml
from loguru import logger

# 添加项目根目录到Python路径
sys.path.append(str(Path(__file__).parent.parent))

from src.ai_prediction import PredictionEngine
from src.risk_management import RiskEngine
from src.execution import ExecutionEngine
from src.management import StrategyManager
from src.utils.config import ConfigManager
from src.utils.logging import setup_logging


class QuantHub:
    """QuantHub 主程序类"""

    def __init__(self, config_path: str):
        """
        初始化QuantHub

        Args:
            config_path: 配置文件路径
        """
        self.config_path = config_path
        self.config = None
        self.is_running = False

        # 核心组件
        self.prediction_engine = None
        self.risk_engine = None
        self.execution_engine = None
        self.strategy_manager = None

        # 配置管理器
        self.config_manager = None

        logger.info("QuantHub 初始化中...")

    async def initialize(self):
        """初始化所有组件"""
        try:
            # 加载配置
            self.config_manager = ConfigManager(self.config_path)
            self.config = self.config_manager.get_config()

            # 设置日志
            setup_logging(self.config.get('logging', {}))
            logger.info("配置加载完成")

            # 初始化AI预测引擎
            await self._init_prediction_engine()

            # 初始化风险引擎
            await self._init_risk_engine()

            # 初始化执行引擎
            await self._init_execution_engine()

            # 初始化策略管理器
            await self._init_strategy_manager()

            logger.info("所有组件初始化完成")

        except Exception as e:
            logger.error(f"初始化失败: {str(e)}")
            raise

    async def _init_prediction_engine(self):
        """初始化AI预测引擎"""
        try:
            config = self.config.get('ai_prediction', {})
            self.prediction_engine = PredictionEngine(config)
            await self.prediction_engine.start()
            logger.info("AI预测引擎初始化完成")

        except Exception as e:
            logger.error(f"AI预测引擎初始化失败: {str(e)}")
            raise

    async def _init_risk_engine(self):
        """初始化风险引擎"""
        try:
            config = self.config.get('risk_management', {})
            self.risk_engine = RiskEngine(config)
            logger.info("风险引擎初始化完成")

        except Exception as e:
            logger.error(f"风险引擎初始化失败: {str(e)}")
            raise

    async def _init_execution_engine(self):
        """初始化执行引擎"""
        try:
            config = self.config.get('execution', {})
            self.execution_engine = ExecutionEngine(config)
            await self.execution_engine.start()
            logger.info("执行引擎初始化完成")

        except Exception as e:
            logger.error(f"执行引擎初始化失败: {str(e)}")
            raise

    async def _init_strategy_manager(self):
        """初始化策略管理器"""
        try:
            config = self.config.get('strategy_management', {})
            self.strategy_manager = StrategyManager(
                prediction_engine=self.prediction_engine,
                risk_engine=self.risk_engine,
                execution_engine=self.execution_engine,
                config=config
            )
            await self.strategy_manager.start()
            logger.info("策略管理器初始化完成")

        except Exception as e:
            logger.error(f"策略管理器初始化失败: {str(e)}")
            raise

    async def start(self):
        """启动QuantHub系统"""
        try:
            self.is_running = True
            logger.info("QuantHub 系统启动")

            # 启动主循环
            await self._main_loop()

        except Exception as e:
            logger.error(f"系统启动失败: {str(e)}")
            await self.stop()
            raise

    async def stop(self):
        """停止QuantHub系统"""
        try:
            self.is_running = False
            logger.info("QuantHub 系统停止中...")

            # 停止各个组件
            if self.strategy_manager:
                await self.strategy_manager.stop()

            if self.execution_engine:
                await self.execution_engine.stop()

            if self.prediction_engine:
                await self.prediction_engine.stop()

            logger.info("QuantHub 系统已停止")

        except Exception as e:
            logger.error(f"系统停止失败: {str(e)}")

    async def _main_loop(self):
        """主循环"""
        try:
            while self.is_running:
                # 定期执行系统检查
                await self._system_health_check()

                # 等待下一个循环
                await asyncio.sleep(60)  # 每分钟检查一次

        except asyncio.CancelledError:
            logger.info("主循环被取消")
        except Exception as e:
            logger.error(f"主循环异常: {str(e)}")
            raise

    async def _system_health_check(self):
        """系统健康检查"""
        try:
            # 检查各个组件状态
            health_status = {
                'prediction_engine': await self._check_prediction_engine(),
                'risk_engine': await self._check_risk_engine(),
                'execution_engine': await self._check_execution_engine(),
                'strategy_manager': await self._check_strategy_manager()
            }

            # 记录健康状态
            logger.info(f"系统健康检查: {health_status}")

            # 如果有组件不健康，触发告警
            unhealthy_components = [
                name for name, status in health_status.items() if not status
            ]

            if unhealthy_components:
                logger.warning(f"组件不健康: {unhealthy_components}")
                await self._trigger_health_alert(unhealthy_components)

        except Exception as e:
            logger.error(f"健康检查失败: {str(e)}")

    async def _check_prediction_engine(self) -> bool:
        """检查AI预测引擎"""
        try:
            if self.prediction_engine is None:
                return False

            # 检查预测引擎是否响应
            return await self.prediction_engine.health_check()

        except Exception as e:
            logger.error(f"AI预测引擎检查失败: {str(e)}")
            return False

    async def _check_risk_engine(self) -> bool:
        """检查风险引擎"""
        try:
            if self.risk_engine is None:
                return False

            # 检查风险引擎是否正常
            return self.risk_engine.is_healthy()

        except Exception as e:
            logger.error(f"风险引擎检查失败: {str(e)}")
            return False

    async def _check_execution_engine(self) -> bool:
        """检查执行引擎"""
        try:
            if self.execution_engine is None:
                return False

            # 检查执行引擎是否响应
            return self.execution_engine.is_running

        except Exception as e:
            logger.error(f"执行引擎检查失败: {str(e)}")
            return False

    async def _check_strategy_manager(self) -> bool:
        """检查策略管理器"""
        try:
            if self.strategy_manager is None:
                return False

            # 检查策略管理器是否正常
            return self.strategy_manager.is_healthy()

        except Exception as e:
            logger.error(f"策略管理器检查失败: {str(e)}")
            return False

    async def _trigger_health_alert(self, unhealthy_components: list):
        """触发健康告警"""
        try:
            alert_message = f"系统组件不健康: {', '.join(unhealthy_components)}"
            logger.error(alert_message)

            # 这里可以添加告警通知逻辑
            # 例如：发送邮件、短信、Slack通知等

        except Exception as e:
            logger.error(f"健康告警失败: {str(e)}")

    def get_system_status(self) -> Dict[str, Any]:
        """获取系统状态"""
        return {
            'is_running': self.is_running,
            'config_loaded': self.config is not None,
            'components': {
                'prediction_engine': self.prediction_engine is not None,
                'risk_engine': self.risk_engine is not None,
                'execution_engine': self.execution_engine is not None,
                'strategy_manager': self.strategy_manager is not None
            }
        }


async def main():
    """主函数"""
    parser = argparse.ArgumentParser(description='QuantHub 企业级量化交易平台')
    parser.add_argument('--config', '-c', required=True,
                       help='配置文件路径')
    parser.add_argument('--mode', '-m', choices=['development', 'production'],
                       default='development', help='运行模式')
    parser.add_argument('--log-level', choices=['DEBUG', 'INFO', 'WARNING', 'ERROR'],
                       default='INFO', help='日志级别')

    args = parser.parse_args()

    # 设置日志级别
    logger.remove()
    logger.add(sys.stderr, level=args.log_level)

    # 创建QuantHub实例
    quanthub = QuantHub(args.config)

    # 信号处理
    def signal_handler(signum, frame):
        logger.info(f"收到信号 {signum}，准备退出...")
        quanthub.is_running = False

    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)

    try:
        # 初始化并启动系统
        await quanthub.initialize()
        await quanthub.start()

    except KeyboardInterrupt:
        logger.info("用户中断，正在退出...")
    except Exception as e:
        logger.error(f"系统异常: {str(e)}")
        return 1
    finally:
        # 确保系统正确停止
        await quanthub.stop()

    return 0


if __name__ == '__main__':
    sys.exit(asyncio.run(main()))