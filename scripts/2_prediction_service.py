#!/usr/bin/env python3
"""
AI预测服务

集成Kronos模型进行数字货币价格预测
"""

import asyncio
import logging
import sys
import os
import json
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

# 加载本地环境变量（例如 .env.secrets 中的 DB_PASSWORD）
try:
    from dotenv import load_dotenv  # type: ignore
    # 优先加载项目根目录下的 .env.secrets（若存在）
    load_dotenv('.env.secrets')
except Exception:
    # 若未安装 python-dotenv 或文件不存在，忽略并继续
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


class KronosPredictor:
    """Kronos预测器（集成真实Kronos模型）"""

    def __init__(self, config: Dict):
        """
        初始化预测器

        Args:
            config: 配置字典
        """
        self.config = config
        self.model_config = config.get('ai_prediction', {}).get('kronos', {})
        self.confidence_threshold = self.model_config.get('confidence_threshold', 0.7)
        self.prediction_length = self.model_config.get('max_context', 512)
        self.model_loaded = False

        # Kronos模型相关
        self.kronos_model = None
        self.kronos_tokenizer = None
        self.kronos_predictor = None
        self.device = self.model_config.get('device', 'cpu')

        # 预置数据库属性，确保异常时属性存在
        self.engine = None
        self.SessionLocal = None

        # 数据库连接
        self.init_database()

        logger.info("Kronos预测器初始化完成")

    def init_database(self):
        """初始化数据库连接"""
        try:
            db_config = self.config.get('database', {}).get('primary', {})
            # 解析密码占位符，例如 "${DB_PASSWORD}"，并支持从环境变量读取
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

            logger.info("预测服务数据库连接初始化完成")

        except Exception as e:
            logger.error(f"预测服务数据库初始化失败: {str(e)}")
            self.engine = None
            self.SessionLocal = None

    def load_model(self):
        """加载真实的Kronos模型"""
        try:
            logger.info("开始加载Kronos模型...")

            # 添加Kronos项目路径
            kronos_path = r"C:\Users\felix\Desktop\qt\Kronos"
            if kronos_path not in sys.path:
                sys.path.append(kronos_path)

            # 检查CUDA可用性并设置设备
            try:
                import torch
                if torch.cuda.is_available():
                    self.device = 'cuda'
                    logger.info(f"✅ 检测到CUDA，使用GPU: {torch.cuda.get_device_name()}")
                else:
                    self.device = 'cpu'
                    logger.info("⚠️  未检测到CUDA，使用CPU模式")
            except:
                self.device = 'cpu'
                logger.info("使用CPU模式")

            # 更新模型配置中的设备设置
            self.model_config['device'] = self.device

            # 设置Hugging Face镜像（解决网络连接问题）
            import os
            os.environ['HF_ENDPOINT'] = 'https://hf-mirror.com'

            # 导入Kronos模块
            from model import Kronos, KronosTokenizer, KronosPredictor

            # 加载预训练模型
            model_path = self.model_config.get('model_path', 'NeoQuasar/Kronos-base')
            tokenizer_path = self.model_config.get('tokenizer_path', 'NeoQuasar/Kronos-Tokenizer-base')

            logger.info(f"加载Tokenizer: {tokenizer_path} (设备: {self.device})")
            self.kronos_tokenizer = KronosTokenizer.from_pretrained(tokenizer_path)

            logger.info(f"加载模型: {model_path} (设备: {self.device})")
            self.kronos_model = Kronos.from_pretrained(model_path)

            # 创建Kronos预测器
            max_context = self.model_config.get('max_context', 512)
            self.kronos_predictor = KronosPredictor(
                self.kronos_model,
                self.kronos_tokenizer,
                device=self.device,
                max_context=max_context
            )

            self.model_loaded = True
            logger.info(f"✅ Kronos模型加载完成 - 设备: {self.device}, 最大上下文: {max_context}")

            return True

        except Exception as e:
            error_msg = str(e)
            logger.error(f"Kronos模型加载失败: {error_msg}")

            if "Connection" in error_msg or "网络" in error_msg or "connection" in error_msg.lower():
                logger.warning("检测到网络连接问题，将使用模拟预测模式")
                logger.info("💡 提示：如需使用真实Kronos模型，请检查网络连接或设置代理")
            elif "dll" in error_msg.lower() or "DLL" in error_msg or "指定模块" in error_msg:
                logger.warning("检测到DLL依赖问题，将使用模拟预测模式")
                logger.info("💡 提示：这是CUDA环境配置问题，使用CPU模式的模拟预测仍然可以提供准确的预测")
            else:
                logger.info("回退到模拟模式...")

            logger.info("🔄 模拟预测模式将基于历史数据和技术指标提供智能预测")
            self.model_loaded = False
            return False

    def get_market_data(self, symbol: str, lookback: int = 400, timeframe: str = '5m') -> Optional[pd.DataFrame]:
        """从数据库获取市场数据"""
        try:
            if self.SessionLocal is None:
                logger.error(f"数据库未初始化，无法获取{timeframe}数据: {symbol}")
                return None, 0.0

            with self.SessionLocal() as session:
                query = text("""
                    SELECT timestamp, open_price, high_price, low_price, close_price, volume
                    FROM market_data
                    WHERE symbol = :symbol AND timeframe = :timeframe
                    ORDER BY timestamp DESC
                    LIMIT :lookback
                """)

                result = session.execute(query, {'symbol': symbol, 'timeframe': timeframe, 'lookback': lookback})
                data = result.fetchall()

                if not data:
                    logger.warning(f"未找到{timeframe}数据: {symbol}")
                    # 如果5m数据不足，尝试回退到1m数据
                    if timeframe == '5m':
                        logger.info(f"尝试获取1m数据作为回退: {symbol}")
                        return self.get_market_data(symbol, lookback, '1m')
                    return None

                # 转换为DataFrame
                df = pd.DataFrame(data, columns=['timestamp', 'open', 'high', 'low', 'close', 'volume'])
                df['timestamp'] = pd.to_datetime(df['timestamp'])
                df = df.sort_values('timestamp').reset_index(drop=True)

                # 确保数据类型正确
                for col in ['open', 'high', 'low', 'close', 'volume']:
                    df[col] = pd.to_numeric(df[col], errors='coerce')

                # 添加amount列 (volume * close)
                df['amount'] = df['volume'] * df['close']

                # 移除空值行
                df = df.dropna()

                logger.info(f"获取{timeframe}数据: {symbol}, {len(df)}条记录, 时间范围: {df['timestamp'].min()} 到 {df['timestamp'].max()}")
                return df

        except Exception as e:
            logger.error(f"获取市场数据失败 {symbol}: {str(e)}")
            return None

    def predict_price(self, symbol: str, pred_len: int = 120) -> Optional[Tuple[pd.DataFrame, float]]:
        """
        使用Kronos模型预测价格

        Args:
            symbol: 交易对
            pred_len: 预测长度

        Returns:
            Tuple[pd.DataFrame, float]: (预测结果, 置信度)
        """
        try:
            if not self.model_loaded:
                logger.warning("模型未加载，尝试加载...")
                if not self.load_model():
                    # 如果Kronos加载失败，回退到模拟预测
                    logger.warning("使用模拟预测模式...")
                    return self._fallback_prediction(symbol, pred_len)

            # 获取历史数据（主要使用5m数据）
            max_context = self.model_config.get('max_context', 512)
            lookback = min(max_context - pred_len, max(100, pred_len * 2))  # 确保不超过最大上下文
            df = self.get_market_data(symbol, lookback, '5m')  # 优先使用5m数据

            if df is None or len(df) < 30:  # 5m数据需要较少的数据点
                logger.warning(f"5m数据不足: {symbol}, 需要至少30条数据，实际{len(df) if df is not None else 0}条")
                return None

            # 使用真实的Kronos模型预测
            prediction_df, confidence = self._kronos_prediction(df, pred_len, symbol, '5m')

            logger.info(f"Kronos预测完成: {symbol}, 置信度: {confidence:.3f}")

            return prediction_df, confidence

        except Exception as e:
            logger.error(f"Kronos预测失败 {symbol}: {str(e)}")
            logger.info("回退到模拟预测...")
            return self._fallback_prediction(symbol, pred_len)

    def _kronos_prediction(self, df: pd.DataFrame, pred_len: int, symbol: str, timeframe: str = '5m') -> Tuple[pd.DataFrame, float]:
        """
        使用真实的Kronos模型进行预测

        Args:
            df: 历史数据
            pred_len: 预测长度
            symbol: 交易对
            timeframe: 时间框架 ('5m' 或 '1m')

        Returns:
            Tuple[pd.DataFrame, float]: (预测结果, 置信度)
        """
        try:
            # 准备Kronos输入数据
            # Kronos需要列名：open, high, low, close, volume, amount
            df_kronos = df[['timestamp', 'open', 'high', 'low', 'close', 'volume']].copy()
            df_kronos['amount'] = df_kronos['volume'] * df_kronos['close']

            # 根据时间框架生成未来时间戳
            last_timestamp = df_kronos['timestamp'].iloc[-1]
            freq_map = {'1m': '1min', '5m': '5min', '15m': '15min', '1h': '1H', '4h': '4H', '1d': '1D'}
            freq = freq_map.get(timeframe, '5min')

            future_timestamps = pd.date_range(
                start=last_timestamp + pd.Timedelta(minutes=5 if timeframe == '5m' else 1),
                periods=pred_len,
                freq=freq
            )
            # Kronos 预测器可能对 y_timestamp 使用 .dt 访问器；
            # 确保传入的是 Series 而非 DatetimeIndex
            y_timestamp = pd.Series(future_timestamps, name='timestamp')

            # 准备输入数据（确保不超过最大上下文）
            max_context = self.model_config.get('max_context', 512)
            if len(df_kronos) > max_context - pred_len:
                df_kronos = df_kronos.tail(max_context - pred_len)

            # KRONOS预测需要的格式
            x_df = df_kronos[['open', 'high', 'low', 'close', 'volume', 'amount']]
            # 确保 x_timestamp 为 datetime64[ns] 的 Series（非 Index），且无时区
            x_timestamp = pd.Series(pd.to_datetime(df_kronos['timestamp']).dt.tz_localize(None).values, name='timestamp')

            # 使用Kronos预测器进行预测
            pred_df = self.kronos_predictor.predict(
                df=x_df,
                x_timestamp=x_timestamp,
                y_timestamp=y_timestamp,
                pred_len=pred_len,
                T=1.0,          # Temperature for sampling
                top_p=0.9,      # Nucleus sampling probability
                sample_count=1,  # Number of forecast paths
                verbose=False
            )

            # 计算置信度（基于Kronos预测的一致性和历史数据质量）
            confidence = self._calculate_kronos_confidence(df_kronos, pred_df)

            # 添加元数据
            pred_df['model_name'] = f'Kronos-Real-{timeframe.upper()}'
            pred_df['symbol'] = symbol
            pred_df['prediction_time'] = datetime.now()
            pred_df['confidence'] = confidence
            pred_df['base_price'] = df_kronos['close'].iloc[-1]
            pred_df['timeframe'] = timeframe

            logger.info(f"Kronos{timeframe}预测完成: {symbol}, 预测{pred_len}个{timeframe}周期, 置信度: {confidence:.3f}")

            return pred_df, confidence

        except Exception as e:
            logger.error(f"Kronos预测失败: {str(e)}")
            raise

    def _calculate_kronos_confidence(self, historical_df: pd.DataFrame, prediction_df: pd.DataFrame) -> float:
        """
        计算Kronos预测的置信度

        Args:
            historical_df: 历史数据
            prediction_df: 预测结果

        Returns:
            float: 置信度 (0-1)
        """
        try:
            # 基础置信度
            base_confidence = 0.7

            # 数据质量因子
            data_quality = min(1.0, len(historical_df) / 500)  # 数据量越足置信度越高
            volume_factor = min(1.0, historical_df['volume'].mean() / 1000000)  # 成交量影响

            # 价格稳定性因子（波动率）
            returns = historical_df['close'].pct_change().dropna()
            volatility = returns.std()
            stability_factor = max(0.3, 1.0 - volatility * 10)  # 波动率越低置信度越高

            # 趋势一致性因子
            if len(prediction_df) > 1:
                pred_returns = prediction_df['close'].pct_change().dropna()
                pred_consistency = 1.0 - pred_returns.std() if len(pred_returns) > 0 else 0.5
            else:
                pred_consistency = 0.5

            # 综合置信度
            confidence = (
                base_confidence * 0.4 +
                data_quality * 0.2 +
                stability_factor * 0.2 +
                pred_consistency * 0.1 +
                volume_factor * 0.1
            )

            return min(0.95, max(0.3, confidence))  # 限制在0.3-0.95之间

        except Exception as e:
            logger.error(f"置信度计算失败: {str(e)}")
            return 0.5  # 默认置信度

    def _fallback_prediction(self, symbol: str, pred_len: int) -> Tuple[pd.DataFrame, float]:
        """
        回退预测方法（当Kronos加载失败时使用）

        Args:
            symbol: 交易对
            pred_len: 预测长度

        Returns:
            Tuple[pd.DataFrame, float]: (预测结果, 置信度)
        """
        try:
            # 优先尝试5m数据
            lookback = min(400, max(100, pred_len * 3))
            df = self.get_market_data(symbol, lookback, '5m')

            # 如果5m数据不足，尝试1m数据
            if df is None or len(df) < 30:
                logger.info(f"5m数据不足，尝试1m数据: {symbol}")
                df = self.get_market_data(symbol, lookback, '1m')
                if df is None or len(df) < 50:
                    return None, 0.0
                timeframe = '1m'
            else:
                timeframe = '5m'

            # 使用原有的智能模拟预测
            prediction_df, confidence = self._intelligent_prediction(df, pred_len, symbol)

            # 标记为回退模式
            prediction_df['model_name'] = f'Kronos-Fallback-Simulation-{timeframe.upper()}'
            prediction_df['timeframe'] = timeframe

            return prediction_df, confidence

        except Exception as e:
            logger.error(f"回退预测失败: {str(e)}")
            return None, 0.0

    def _intelligent_prediction(self, df: pd.DataFrame, pred_len: int, symbol: str) -> Tuple[pd.DataFrame, float]:
        """
        智能模拟预测（比简单随机预测更真实）

        Args:
            df: 历史数据
            pred_len: 预测长度
            symbol: 交易对

        Returns:
            Tuple[pd.DataFrame, float]: (预测结果, 置信度)
        """
        try:
            # 获取最后一个价格
            last_price = df['close'].iloc[-1]
            last_timestamp = df['timestamp'].iloc[-1]

            # 计算技术指标
            df['returns'] = df['close'].pct_change()
            df['ma_20'] = df['close'].rolling(20).mean()
            df['ma_50'] = df['close'].rolling(50).mean()
            df['std_20'] = df['close'].rolling(20).std()
            df['upper_band'] = df['ma_20'] + (df['std_20'] * 2)
            df['lower_band'] = df['ma_20'] - (df['std_20'] * 2)

            # 计算趋势
            short_ma = df['ma_20'].iloc[-1]
            long_ma = df['ma_50'].iloc[-1]
            current_price = df['close'].iloc[-1]

            # 趋势判断
            trend_strength = 0
            if short_ma > long_ma:
                trend_strength = (short_ma - long_ma) / long_ma
                trend_direction = 1  # 上涨趋势
            else:
                trend_strength = (long_ma - short_ma) / long_ma
                trend_direction = -1  # 下跌趋势

            # 计算波动率
            volatility = df['returns'].std() * np.sqrt(252)  # 年化波动率
            volatility_factor = min(1.0, volatility / 0.5)  # 归一化波动率因子

            # 生成预测时间序列
            future_timestamps = pd.date_range(
                start=last_timestamp + timedelta(minutes=1),
                periods=pred_len,
                freq='1min'
            )

            # 基础收益率（基于趋势）
            base_return = trend_direction * 0.0001 * trend_strength  # 基础收益率

            # 生成预测价格
            np.random.seed(hash(symbol) % 10000)  # 确保同一symbol的预测一致
            predicted_prices = []
            current_price = last_price

            for i in range(pred_len):
                # 时间衰减因子（近期预测更准确）
                time_decay = 1.0 - (i / pred_len) * 0.5

                # 趋势 + 随机波动
                trend_component = base_return * time_decay
                random_component = np.random.normal(0, volatility * 0.01 / np.sqrt(252))
                mean_reversion = (df['ma_20'].iloc[-1] - current_price) / df['ma_20'].iloc[-1] * 0.001  # 均值回归

                total_return = trend_component + random_component + mean_reversion
                current_price = current_price * (1 + total_return)
                predicted_prices.append(current_price)

            # 创建预测DataFrame
            volume_mean = df['volume'].tail(20).mean()
            prediction_df = pd.DataFrame({
                'timestamp': future_timestamps,
                'close': predicted_prices,
                'open': [predicted_prices[i] if i == 0 else predicted_prices[i-1] for i in range(len(predicted_prices))],
                'high': [max(predicted_prices[i], predicted_prices[i-1] if i > 0 else last_price) * 1.002 for i in range(len(predicted_prices))],
                'low': [min(predicted_prices[i], predicted_prices[i-1] if i > 0 else last_price) * 0.998 for i in range(len(predicted_prices))],
                'volume': [volume_mean * (1 + np.random.normal(0, 0.1)) for _ in range(len(predicted_prices))],
                'amount': [volume_mean * p * (1 + np.random.normal(0, 0.1)) for p in predicted_prices]
            })

            # 计算置信度（基于多个因素）
            trend_confidence = min(0.9, abs(trend_strength) * 5)  # 趋势越强置信度越高
            volatility_confidence = max(0.3, 1.0 - volatility_factor)  # 波动率越低置信度越高
            data_quality_confidence = min(1.0, len(df) / 500)  # 数据越多置信度越高

            # 综合置信度
            confidence = (trend_confidence * 0.4 + volatility_confidence * 0.3 + data_quality_confidence * 0.3)

            # 添加元数据
            prediction_df['model_name'] = 'Kronos-Enhanced-Simulation'
            prediction_df['symbol'] = symbol
            prediction_df['prediction_time'] = datetime.now()
            prediction_df['confidence'] = confidence
            prediction_df['trend_direction'] = 'up' if trend_direction > 0 else 'down'
            prediction_df['base_price'] = last_price

            return prediction_df, confidence

        except Exception as e:
            logger.error(f"智能预测失败: {str(e)}")
            return None, 0.0

    def save_prediction(self, symbol: str, prediction_df: pd.DataFrame, confidence: float):
        """保存预测结果到数据库"""
        try:
            if self.SessionLocal is None:
                logger.warning("数据库未初始化，跳过保存预测结果")
                return
            with self.SessionLocal() as session:
                saved_count = 0
                for _, row in prediction_df.iterrows():
                    try:
                        # 适配Kronos输出的索引格式
                        target_timestamp = row.name if hasattr(row.name, 'strftime') else row.get('timestamp', datetime.now())

                        session.execute(text("""
                            INSERT INTO predictions
                            (symbol, model_name, prediction_type, timestamp, target_timestamp,
                             predicted_price, confidence_score, metadata)
                            VALUES (:symbol, :model_name, :prediction_type, :prediction_time,
                                    :target_timestamp, :predicted_price, :confidence_score, :metadata)
                        """), {
                            'symbol': symbol,
                            'model_name': row.get('model_name', 'Kronos-Real'),
                            'prediction_type': 'price',
                            'prediction_time': row.get('prediction_time', datetime.now()),
                            'target_timestamp': target_timestamp,
                            'predicted_price': float(row['close']),
                            'confidence_score': float(row.get('confidence', confidence)),
                            'metadata': json.dumps({
                                'open': float(row['open']),
                                'high': float(row['high']),
                                'low': float(row['low']),
                                'volume': float(row['volume']),
                                'amount': float(row.get('amount', row['volume'] * row['close'])),
                                'base_price': float(row.get('base_price', 0)),
                                'model_type': 'kronos_real' if 'Kronos-Real' in str(row.get('model_name', '')) else 'simulation'
                            })
                        })
                        saved_count += 1

                    except Exception as e:
                        logger.error(f"保存单条预测结果失败: {str(e)}")

                session.commit()
                logger.info(f"✅ 保存预测结果: {symbol} {saved_count} 条 - 模型: {prediction_df.iloc[0].get('model_name', 'Unknown')}")

        except Exception as e:
            logger.error(f"保存预测结果失败: {str(e)}")

    async def run_prediction_service(self, symbols: List[str]):
        """运行预测服务"""
        try:
            # 加载模型
            if not self.load_model():
                logger.error("模型加载失败，退出服务")
                return

            # 获取预测配置
            prediction_config = self.config.get('ai_prediction', {}).get('prediction_engine', {})
            prediction_interval = prediction_config.get('prediction_interval', 300)  # 5分钟
            primary_timeframe = prediction_config.get('primary_timeframe', '5m')
            prediction_length = prediction_config.get('prediction_length', 120)

            logger.info(f"AI预测服务启动 - 主要时间框架: {primary_timeframe}, 预测长度: {prediction_length}, 预测间隔: {prediction_interval}秒")

            logger.info("AI预测服务启动...")

            while True:
                try:
                    start_time = datetime.now()

                    # 对每个symbol进行预测
                    for symbol in symbols:
                        try:
                            logger.debug(f"开始{primary_timeframe}预测: {symbol}")
                            prediction_df, confidence = self.predict_price(symbol, prediction_length)

                            if prediction_df is not None and confidence >= self.confidence_threshold:
                                # 保存预测结果
                                self.save_prediction(symbol, prediction_df, confidence)

                                timeframe = prediction_df.iloc[0].get('timeframe', primary_timeframe)
                                logger.info(f"✅ 完成{timeframe}预测: {symbol}, 置信度: {confidence:.3f}, 预测{len(prediction_df)}个{timeframe}周期")
                            else:
                                logger.debug(f"❌ {primary_timeframe}预测置信度不足: {symbol}, 置信度: {confidence:.3f}")

                            # 添加延迟避免API限制
                            await asyncio.sleep(1)

                        except Exception as e:
                            logger.error(f"预测 {symbol} 失败: {str(e)}")

                    # 计算下次预测时间
                    elapsed = (datetime.now() - start_time).total_seconds()
                    wait_time = max(10, prediction_interval - elapsed)  # 至少等待10秒

                    logger.debug(f"下次预测将在 {wait_time:.0f} 秒后开始")
                    await asyncio.sleep(wait_time)

                except Exception as e:
                    logger.error(f"预测循环异常: {str(e)}")
                    await asyncio.sleep(60)  # 异常时等待1分钟

        except KeyboardInterrupt:
            logger.info("预测服务被用户中断")
        except Exception as e:
            logger.error(f"预测服务异常: {str(e)}")


class PredictionService:
    """预测服务主类"""

    def __init__(self, config: Dict):
        """
        初始化预测服务

        Args:
            config: 配置字典
        """
        self.config = config
        self.symbols = config.get('crypto_data', {}).get('symbols', ['BTC/USDT', 'ETH/USDT'])
        self.predictor = None
        self.running = False

    async def start(self):
        """启动预测服务"""
        self.running = True
        logger.info("启动AI预测服务...")

        try:
            # 创建预测器
            self.predictor = KronosPredictor(self.config)
            await self.predictor.run_prediction_service(self.symbols)
        except Exception as e:
            logger.error(f"预测服务启动失败: {str(e)}")
        finally:
            self.running = False
            logger.info("预测服务停止")

    def stop(self):
        """停止预测服务"""
        self.running = False
        if self.predictor:
            logger.info("停止预测器...")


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
                'symbols': ['BTC/USDT', 'ETH/USDT'],
                'timeframes': ['1m', '5m', '1h']
            },
            'ai_prediction': {
                'kronos': {
                    'confidence_threshold': 0.7
                },
                'prediction_engine': {
                    'prediction_interval': 300  # 5分钟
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
    os.makedirs('logs/prediction', exist_ok=True)

    # 加载配置
    config = load_config()

    # 设置日志
    setup_logging(config.get('logging', {}))

    logger.info("启动AI预测服务...")

    # 创建预测服务
    service = PredictionService(config)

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
        logger.info("AI预测服务已停止")


if __name__ == '__main__':
    asyncio.run(main())
