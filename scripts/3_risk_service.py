#!/usr/bin/env python3
"""
风险管理服务

集成专业风控框架进行实时风险评估和管理
"""

import asyncio
import logging
import sys
import os
import json
from datetime import datetime, timedelta
from typing import Dict, List, Optional
import pandas as pd
import numpy as np
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

# 加载本地环境变量（例如 .env.secrets 中的 DB_PASSWORD）
try:
    from dotenv import load_dotenv  # type: ignore
    load_dotenv('.env.secrets')
except Exception:
    pass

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


class RiskMonitor:
    """风险监控器"""

    def __init__(self, config: Dict):
        """
        初始化风险监控器

        Args:
            config: 配置字典
        """
        self.config = config
        self.risk_limits = config.get('risk_management', {}).get('risk_limits', {})
        self.alert_thresholds = config.get('risk_management', {}).get('alert_thresholds', {})

        # 初始化数据库连接
        self.init_database()

        # 风险指标缓存
        self.risk_metrics_cache = {}
        self.last_update = None

        logger.info("风险监控器初始化完成")

    def init_database(self):
        """初始化数据库连接"""
        try:
            db_config = self.config.get('database', {}).get('primary', {})
            raw_password = db_config.get('password', '')
            password = raw_password or os.getenv('DB_PASSWORD', '')
            if isinstance(raw_password, str) and raw_password.startswith('${') and raw_password.endswith('}'):
                env_key = raw_password[2:-1]
                password = os.getenv(env_key, password)

            connection_string = (
                f"postgresql://{db_config.get('user', 'quanthub_user')}:"
                f"{password}@"
                f"{db_config.get('host', 'localhost')}:"
                f"{db_config.get('port', 5432)}/"
                f"{db_config.get('name', 'quanthub_crypto')}"
            )

            self.engine = create_engine(connection_string)
            self.SessionLocal = sessionmaker(bind=self.engine)

            logger.info("风控服务数据库连接初始化完成")

        except Exception as e:
            logger.warning(f"风控服务数据库初始化失败: {str(e)}")

    def get_market_data(self, symbol: str, hours: int = 24) -> Optional[pd.DataFrame]:
        """获取市场数据"""
        try:
            with self.SessionLocal() as session:
                query = text("""
                    SELECT timestamp, close_price, volume
                    FROM market_data
                    WHERE symbol = :symbol AND timeframe = '1m'
                    AND timestamp >= NOW() - INTERVAL :hours hours
                    ORDER BY timestamp DESC
                """)

                result = session.execute(query, {'symbol': symbol, 'hours': hours})
                data = result.fetchall()

                if not data:
                    return None

                df = pd.DataFrame(data, columns=['timestamp', 'close', 'volume'])
                df['timestamp'] = pd.to_datetime(df['timestamp'])
                df['close'] = pd.to_numeric(df['close'])
                df['volume'] = pd.to_numeric(df['volume'])

                return df.sort_values('timestamp')

        except Exception as e:
            logger.error(f"获取市场数据失败 {symbol}: {str(e)}")
            return None

    def calculate_returns(self, df: pd.DataFrame) -> pd.Series:
        """计算收益率"""
        if len(df) < 2:
            return pd.Series([])
        return df['close'].pct_change().dropna()

    def calculate_volatility(self, returns: pd.Series) -> float:
        """计算波动率"""
        if len(returns) < 10:
            return 0.0
        return returns.std() * np.sqrt(252)  # 年化波动率

    def calculate_drawdown(self, prices: pd.Series) -> Dict[str, float]:
        """计算回撤指标"""
        if len(prices) < 2:
            return {'current_drawdown': 0.0, 'max_drawdown': 0.0}

        # 计算累计收益
        cumulative = (1 + prices.pct_change()).cumprod()
        running_max = cumulative.expanding().max()
        drawdown = (cumulative - running_max) / running_max

        current_drawdown = drawdown.iloc[-1]
        max_drawdown = drawdown.min()

        return {
            'current_drawdown': abs(current_drawdown),
            'max_drawdown': abs(max_drawdown)
        }

    def calculate_sharpe_ratio(self, returns: pd.Series, risk_free_rate: float = 0.02) -> float:
        """计算夏普比率"""
        if len(returns) < 30:
            return 0.0

        annual_return = returns.mean() * 252
        annual_volatility = returns.std() * np.sqrt(252)

        if annual_volatility == 0:
            return 0.0

        return (annual_return - risk_free_rate) / annual_volatility

    def calculate_var(self, returns: pd.Series, confidence: float = 0.05) -> float:
        """计算风险价值"""
        if len(returns) < 10:
            return 0.0
        return np.percentile(returns, confidence * 100)

    def assess_market_risk(self, symbol: str) -> Dict:
        """评估市场风险"""
        try:
            # 获取市场数据
            df = self.get_market_data(symbol, 24)
            if df is None or len(df) < 10:
                logger.warning(f"数据不足，无法评估市场风险: {symbol}")
                return {'risk_score': 0.0, 'status': 'insufficient_data'}

            # 计算指标
            returns = self.calculate_returns(df)
            volatility = self.calculate_volatility(returns)
            drawdown = self.calculate_drawdown(df['close'])
            sharpe_ratio = self.calculate_sharpe_ratio(returns)
            var_5 = self.calculate_var(returns, 0.05)

            # 计算风险评分 (0-10)
            risk_score = 0.0

            # 波动率评分 (0-3分)
            if volatility > 0.5:
                risk_score += 3.0
            elif volatility > 0.3:
                risk_score += 2.0
            elif volatility > 0.2:
                risk_score += 1.0

            # 回撤评分 (0-3分)
            if drawdown['current_drawdown'] > 0.15:
                risk_score += 3.0
            elif drawdown['current_drawdown'] > 0.10:
                risk_score += 2.0
            elif drawdown['current_drawdown'] > 0.05:
                risk_score += 1.0

            # VaR评分 (0-2分)
            if var_5 < -0.05:
                risk_score += 2.0
            elif var_5 < -0.03:
                risk_score += 1.0

            # 夏普比率评分 (0-2分，负分表示风险低)
            if sharpe_ratio < -1.0:
                risk_score += 0.0
            elif sharpe_ratio < 0.0:
                risk_score += 1.0
            else:
                risk_score -= min(2.0, sharpe_ratio)

            risk_score = max(0.0, min(10.0, risk_score))

            # 确定风险等级
            if risk_score >= 7.0:
                risk_level = 'HIGH'
            elif risk_score >= 5.0:
                risk_level = 'MEDIUM'
            elif risk_score >= 3.0:
                risk_level = 'LOW'
            else:
                risk_level = 'VERY_LOW'

            return {
                'risk_score': risk_score,
                'risk_level': risk_level,
                'volatility': volatility,
                'current_drawdown': drawdown['current_drawdown'],
                'max_drawdown': drawdown['max_drawdown'],
                'sharpe_ratio': sharpe_ratio,
                'var_5': var_5,
                'status': 'calculated'
            }

        except Exception as e:
            logger.error(f"市场风险评估失败 {symbol}: {str(e)}")
            return {'risk_score': 0.0, 'status': 'error'}

    def check_position_risk(self, symbol: str, position_size: float) -> Dict:
        """检查持仓风险"""
        try:
            max_position = self.risk_limits.get('max_position_size', 0.3)
            max_exposure = self.risk_limits.get('max_total_exposure', 0.8)

            # 检查单个持仓限制
            position_risk = min(10.0, (position_size / max_position) * 10)

            # 检查总暴露（这里简化处理）
            total_exposure_risk = 0.0  # 需要获取总持仓数据

            # 综合风险评分
            overall_risk = position_risk + total_exposure_risk

            if overall_risk >= 7.0:
                risk_level = 'HIGH'
            elif overall_risk >= 5.0:
                risk_level = 'MEDIUM'
            else:
                risk_level = 'LOW'

            return {
                'risk_score': overall_risk,
                'risk_level': risk_level,
                'position_size': position_size,
                'max_allowed': max_position,
                'utilization': (position_size / max_position) * 100
            }

        except Exception as e:
            logger.error(f"持仓风险检查失败 {symbol}: {str(e)}")
            return {'risk_score': 0.0, 'status': 'error'}

    def save_risk_metrics(self, symbol: str, risk_data: Dict):
        """保存风险指标到数据库"""
        try:
            with self.SessionLocal() as session:
                session.execute(text("""
                    INSERT INTO risk_metrics
                    (timestamp, symbol, total_capital, available_capital, used_capital,
                     total_pnl, max_drawdown, current_drawdown, sharpe_ratio, risk_score)
                    VALUES (:timestamp, :symbol, :total_capital, :available_capital, :used_capital,
                            :total_pnl, :max_drawdown, :current_drawdown, :sharpe_ratio, :risk_score)
                """), {
                    'timestamp': datetime.now(),
                    'symbol': symbol,
                    'total_capital': 10000.0,  # 模拟值
                    'available_capital': 10000.0,  # 模拟值
                    'used_capital': 0.0,  # 模拟值
                    'total_pnl': 0.0,  # 模拟值
                    'max_drawdown': risk_data.get('max_drawdown', 0.0),
                    'current_drawdown': risk_data.get('current_drawdown', 0.0),
                    'sharpe_ratio': risk_data.get('sharpe_ratio', 0.0),
                    'risk_score': risk_data.get('risk_score', 0.0)
                })

                session.commit()
                logger.debug(f"保存风险指标: {symbol}")

        except Exception as e:
            logger.error(f"保存风险指标失败: {str(e)}")

    async def monitor_risks(self, symbols: List[str]):
        """监控风险"""
        while True:
            try:
                start_time = datetime.now()

                for symbol in symbols:
                    try:
                        # 评估市场风险
                        market_risk = self.assess_market_risk(symbol)

                        if market_risk.get('status') == 'calculated':
                            # 保存风险指标
                            self.save_risk_metrics(symbol, market_risk)

                            # 检查是否触发预警
                            await self.check_risk_alerts(symbol, market_risk)

                            logger.debug(f"风险监控: {symbol} - 评分: {market_risk.get('risk_score', 0):.1f}")

                        await asyncio.sleep(1)  # 避免过于频繁的检查

                    except Exception as e:
                        logger.error(f"风险监控失败 {symbol}: {str(e)}")

                # 计算下次检查时间
                elapsed = (datetime.now() - start_time).total_seconds()
                wait_time = max(10, 60 - elapsed)  # 每分钟检查一次

                await asyncio.sleep(wait_time)

            except Exception as e:
                logger.error(f"风险监控循环异常: {str(e)}")
                await asyncio.sleep(30)

    async def check_risk_alerts(self, symbol: str, risk_data: Dict):
        """检查风险预警"""
        try:
            risk_score = risk_data.get('risk_score', 0.0)
            current_drawdown = risk_data.get('current_drawdown', 0.0)

            alert_triggered = False
            alert_message = ""

            # 检查高风险评分
            high_score_threshold = self.alert_thresholds.get('high_risk_score', 7.0)
            if risk_score >= high_score_threshold:
                alert_triggered = True
                alert_message = f"高风险预警: {symbol} 风险评分 {risk_score:.1f}"

            # 检查回撤预警
            drawdown_warning = self.alert_thresholds.get('drawdown_warning', 0.10)
            if current_drawdown >= drawdown_warning:
                alert_triggered = True
                alert_message = f"回撤预警: {symbol} 当前回撤 {current_drawdown:.2%}"

            # 记录预警日志
            if alert_triggered:
                logger.warning(f"🚨 {alert_message}")
                await self.log_risk_alert(symbol, alert_message, risk_data)

        except Exception as e:
            logger.error(f"风险预警检查失败: {str(e)}")

    async def log_risk_alert(self, symbol: str, message: str, risk_data: Dict):
        """记录风险预警日志"""
        try:
            with self.SessionLocal() as session:
                session.execute(text("""
                    INSERT INTO system_logs
                    (level, module, message, metadata)
                    VALUES (:level, :module, :message, :metadata)
                """), {
                    'level': 'WARNING',
                    'module': 'risk_management',
                    'message': message,
                    'metadata': json.dumps({
                        'symbol': symbol,
                        'risk_score': risk_data.get('risk_score'),
                        'risk_level': risk_data.get('risk_level'),
                        'timestamp': datetime.now().isoformat()
                    })
                })

                session.commit()

        except Exception as e:
            logger.error(f"记录风险预警日志失败: {str(e)}")


class RiskService:
    """风险管理服务主类"""

    def __init__(self, config: Dict):
        """
        初始化风险管理服务

        Args:
            config: 配置字典
        """
        self.config = config
        self.symbols = config.get('crypto_data', {}).get('symbols', ['BTC/USDT', 'ETH/USDT'])
        self.monitor = None
        self.running = False

    async def start(self):
        """启动风险管理服务"""
        self.running = True
        logger.info("启动风险管理服务...")

        try:
            # 创建风险监控器
            self.monitor = RiskMonitor(self.config)

            # 启动风险监控
            await self.monitor.monitor_risks(self.symbols)

        except Exception as e:
            logger.error(f"风险管理服务启动失败: {str(e)}")
        finally:
            self.running = False
            logger.info("风险管理服务停止")

    def stop(self):
        """停止风险管理服务"""
        self.running = False
        if self.monitor:
            logger.info("停止风险监控器...")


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
            'risk_management': {
                'risk_limits': {
                    'max_drawdown': 0.15,
                    'max_position_size': 0.30,
                    'max_total_exposure': 0.80
                },
                'alert_thresholds': {
                    'high_risk_score': 7.0,
                    'drawdown_warning': 0.10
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
    os.makedirs('logs/risk', exist_ok=True)

    # 加载配置
    config = load_config()

    # 设置日志
    setup_logging(config.get('logging', {}))

    logger.info("启动风险管理服务...")

    # 创建风险管理服务
    service = RiskService(config)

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
        logger.info("风险管理服务已停止")


if __name__ == '__main__':
    asyncio.run(main())
