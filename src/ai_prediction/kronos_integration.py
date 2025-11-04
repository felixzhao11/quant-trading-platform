"""
Kronos模型集成模块

集成Kronos预测模型，提供统一的预测接口。
"""

import torch
import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Tuple
from datetime import datetime, timedelta
import logging
from pathlib import Path

# 导入Kronos相关模块
from model import Kronos, KronosTokenizer, KronosPredictor

logger = logging.getLogger(__name__)


class KronosIntegration:
    """Kronos模型集成类"""

    def __init__(self, config: Dict):
        """
        初始化Kronos集成

        Args:
            config: 配置字典，包含模型路径、设备等配置
        """
        self.config = config
        self.model_path = config.get('model_path', 'NeoQuasar/Kronos-small')
        self.tokenizer_path = config.get('tokenizer_path', 'NeoQuasar/Kronos-Tokenizer-base')
        self.device = config.get('device', 'cuda' if torch.cuda.is_available() else 'cpu')
        self.max_context = config.get('max_context', 512)
        self.confidence_threshold = config.get('confidence_threshold', 0.7)

        self.model = None
        self.tokenizer = None
        self.predictor = None
        self._model_loaded = False

        logger.info(f"Kronos集成初始化完成，设备: {self.device}")

    def load_model(self) -> bool:
        """
        加载Kronos模型

        Returns:
            bool: 是否加载成功
        """
        try:
            logger.info("开始加载Kronos模型...")

            # 加载标记化器
            self.tokenizer = KronosTokenizer.from_pretrained(self.tokenizer_path)
            logger.info("标记化器加载成功")

            # 加载模型
            self.model = Kronos.from_pretrained(self.model_path)
            self.model.to(self.device)
            self.model.eval()
            logger.info("预测模型加载成功")

            # 创建预测器
            self.predictor = KronosPredictor(
                model=self.model,
                tokenizer=self.tokenizer,
                device=self.device,
                max_context=self.max_context
            )
            logger.info("预测器创建成功")

            self._model_loaded = True
            logger.info("Kronos模型加载完成")
            return True

        except Exception as e:
            logger.error(f"模型加载失败: {str(e)}")
            return False

    def predict_single(self,
                      data: pd.DataFrame,
                      lookback: int = 400,
                      pred_len: int = 120,
                      **kwargs) -> Tuple[pd.DataFrame, float]:
        """
        单个资产预测

        Args:
            data: 历史数据 (OHLCV格式)
            lookback: 历史窗口长度
            pred_len: 预测长度
            **kwargs: 其他预测参数

        Returns:
            Tuple[pd.DataFrame, float]: (预测结果, 置信度)
        """
        if not self._model_loaded:
            raise RuntimeError("模型未加载，请先调用load_model()")

        try:
            # 数据验证
            required_columns = ['open', 'high', 'low', 'close', 'volume']
            missing_columns = [col for col in required_columns if col not in data.columns]
            if missing_columns:
                raise ValueError(f"数据缺少必要列: {missing_columns}")

            # 检查数据长度
            if len(data) < lookback:
                raise ValueError(f"数据长度不足，需要至少{lookback}条，实际{len(data)}条")

            # 准备数据
            x_df = data.iloc[-lookback:][required_columns]
            if 'amount' in data.columns:
                x_df['amount'] = data.iloc[-lookback:]['amount']
            else:
                x_df['amount'] = x_df['volume'] * x_df['close']

            # 生成预测时间戳
            last_timestamp = data.index[-1] if isinstance(data.index, pd.DatetimeIndex) else datetime.now()
            if isinstance(last_timestamp, pd.Timestamp):
                y_timestamp = pd.date_range(
                    start=last_timestamp + pd.Timedelta(minutes=1),
                    periods=pred_len,
                    freq='1min'
                )
            else:
                y_timestamp = [last_timestamp + timedelta(minutes=i+1) for i in range(pred_len)]

            # 设置预测参数
            T = kwargs.get('temperature', 1.0)
            top_p = kwargs.get('top_p', 0.9)
            sample_count = kwargs.get('sample_count', 3)

            # 执行预测
            pred_df = self.predictor.predict(
                df=x_df,
                x_timestamp=data.index[-lookback:].tolist(),
                y_timestamp=y_timestamp,
                pred_len=pred_len,
                T=T,
                top_p=top_p,
                sample_count=sample_count
            )

            # 计算置信度
            confidence = self._calculate_confidence(pred_df, sample_count)

            # 添加元数据
            pred_df['model_name'] = 'Kronos'
            pred_df['prediction_time'] = datetime.now()
            pred_df['confidence'] = confidence
            pred_df['lookback'] = lookback
            pred_df['parameters'] = str(kwargs)

            logger.info(f"预测完成，预测长度: {pred_len}, 置信度: {confidence:.3f}")

            return pred_df, confidence

        except Exception as e:
            logger.error(f"预测失败: {str(e)}")
            raise

    def predict_batch(self,
                     data_list: List[pd.DataFrame],
                     symbols: List[str],
                     lookback: int = 400,
                     pred_len: int = 120,
                     **kwargs) -> Dict[str, Tuple[pd.DataFrame, float]]:
        """
        批量预测

        Args:
            data_list: 数据列表
            symbols: 标的代码列表
            lookback: 历史窗口长度
            pred_len: 预测长度
            **kwargs: 其他预测参数

        Returns:
            Dict[str, Tuple[pd.DataFrame, float]]: {symbol: (预测结果, 置信度)}
        """
        if not self._model_loaded:
            raise RuntimeError("模型未加载，请先调用load_model()")

        if len(data_list) != len(symbols):
            raise ValueError("数据列表与标的代码列表长度不匹配")

        results = {}

        for i, (data, symbol) in enumerate(zip(data_list, symbols)):
            try:
                logger.info(f"开始预测 {symbol} ({i+1}/{len(symbols)})")

                pred_df, confidence = self.predict_single(
                    data=data,
                    lookback=lookback,
                    pred_len=pred_len,
                    **kwargs
                )

                # 添加标的代码
                pred_df['symbol'] = symbol

                results[symbol] = (pred_df, confidence)

            except Exception as e:
                logger.error(f"预测 {symbol} 失败: {str(e)}")
                results[symbol] = (None, 0.0)

        return results

    def _calculate_confidence(self, pred_df: pd.DataFrame, sample_count: int) -> float:
        """
        计算预测置信度

        Args:
            pred_df: 预测结果
            sample_count: 采样数量

        Returns:
            float: 置信度 (0-1)
        """
        if sample_count <= 1:
            return 0.5  # 单样本预测给予中等置信度

        try:
            # 计算不同样本之间的标准差
            close_columns = [col for col in pred_df.columns if col.startswith('close_')]
            if len(close_columns) < 2:
                return 0.5

            # 计算价格序列的标准差
            close_values = pred_df[close_columns].values
            std_values = np.std(close_values, axis=1)
            mean_values = np.mean(close_values, axis=1)

            # 计算变异系数
            cv_values = std_values / (mean_values + 1e-8)
            avg_cv = np.mean(cv_values)

            # 将变异系数转换为置信度
            confidence = 1.0 / (1.0 + avg_cv * 10)  # 调整系数

            return min(max(confidence, 0.0), 1.0)

        except Exception as e:
            logger.warning(f"置信度计算失败: {str(e)}")
            return 0.5

    def get_model_info(self) -> Dict:
        """
        获取模型信息

        Returns:
            Dict: 模型信息
        """
        return {
            'model_path': self.model_path,
            'tokenizer_path': self.tokenizer_path,
            'device': self.device,
            'max_context': self.max_context,
            'model_loaded': self._model_loaded,
            'confidence_threshold': self.confidence_threshold
        }

    def unload_model(self):
        """卸载模型释放内存"""
        if self.model is not None:
            del self.model
            self.model = None

        if self.tokenizer is not None:
            del self.tokenizer
            self.tokenizer = None

        if self.predictor is not None:
            del self.predictor
            self.predictor = None

        if torch.cuda.is_available():
            torch.cuda.empty_cache()

        self._model_loaded = False
        logger.info("模型已卸载")