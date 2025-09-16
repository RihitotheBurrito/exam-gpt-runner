"""
実行エンジンモジュール
CSV処理の実行ループ、リピート機能、進捗追跡を提供
"""

import uuid
import logging
import pandas as pd
from typing import Dict, List, Optional, Callable, Any
from dataclasses import dataclass
from concurrent.futures import ThreadPoolExecutor, as_completed
from core.io_csv import (
    read_input_csv, 
    append_to_experimental_csv,
    append_to_full_log_csv,
    generate_filename,
    get_jst_timestamp
)
from core.llm_client import LLMClient, create_llm_client


@dataclass
class RunnerConfig:
    """実行設定"""
    model: str = "gpt-4.1-mini"
    temperature: float = 1.0
    subject: str = ""
    year: str = ""
    repeat_count: int = 1
    output_dir: str = "./outputs"
    max_workers: int = 5  # 並列度設定


@dataclass
class ProgressInfo:
    """進捗情報"""
    execution_id: str
    current_batch: int
    total_batches: int
    current_row: int
    total_rows: int
    completed_rows: int
    failed_rows: int
    start_time: str
    current_time: str
    estimated_remaining: Optional[str] = None


class ExamRunner:
    """
    共通テスト問題実行エンジン
    仕様に従ってCSVデータを逐次処理し、結果を記録
    """
    
    def __init__(self, config: RunnerConfig, api_key: Optional[str] = None):
        """
        実行エンジンを初期化
        
        Args:
            config: 実行設定
            api_key: OpenAI APIキー
        """
        self.config = config
        self.llm_client = create_llm_client(api_key)
        
        # 実行セッションID生成（UUIDv4）
        self.execution_id = str(uuid.uuid4())
        
        # ログ設定
        self.logger = logging.getLogger(__name__)
        
        # 進捗コールバック
        self.progress_callback: Optional[Callable[[ProgressInfo], None]] = None
        
        # 実行統計
        self.stats = {
            'total_requests': 0,
            'successful_requests': 0,
            'failed_requests': 0,
            'total_tokens': 0
        }
    
    
    def set_progress_callback(self, callback: Callable[[ProgressInfo], None]):
        """
        進捗コールバック関数を設定
        
        Args:
            callback: 進捗情報を受け取るコールバック関数
        """
        self.progress_callback = callback
    
    
    def run(self, csv_file_path: str) -> Dict[str, Any]:
        """
        CSVファイルを処理して実行
        
        Args:
            csv_file_path: 入力CSVファイルのパス
            
        Returns:
            Dict: 実行結果の統計情報
        """
        try:
            # CSV読み込み
            df = read_input_csv(csv_file_path)
            self.logger.info(f"CSV読み込み完了: {len(df)}行")
            
            # 実行開始時刻
            start_time = get_jst_timestamp()
            
            # 出力ファイルパス生成
            experimental_file = self._get_output_file_path(is_full_log=False)
            full_log_file = self._get_output_file_path(is_full_log=True)
            
            self.logger.info(f"実行開始 - ID: {self.execution_id}")
            self.logger.info(f"リピート回数: {self.config.repeat_count}")
            self.logger.info(f"実験用出力: {experimental_file}")
            self.logger.info(f"完全版出力: {full_log_file}")
            
            # リピートループ（バッチは逐次、行は並列処理）
            for batch_index in range(1, self.config.repeat_count + 1):
                self.logger.info(f"バッチ {batch_index}/{self.config.repeat_count} 開始（最大{self.config.max_workers}並列）")
                
                # ThreadPoolExecutorで行を並列処理
                with ThreadPoolExecutor(max_workers=self.config.max_workers) as executor:
                    # 全ての行をfutureとして投入
                    futures = []
                    for idx, row in df.iterrows():
                        row_num = idx + 1 if isinstance(idx, int) else int(str(idx)) + 1
                        future = executor.submit(
                            self._process_single_row,
                            row=row,
                            batch_index=batch_index,
                            row_index=row_num,
                            total_batches=self.config.repeat_count,
                            total_rows=len(df),
                            experimental_file=experimental_file,
                            full_log_file=full_log_file,
                            start_time=start_time
                        )
                        futures.append(future)
                    
                    # 完了を待機
                    for future in as_completed(futures):
                        try:
                            future.result()  # 例外があれば再発生
                        except Exception as e:
                            self.logger.error(f"行処理エラー: {e}")
                            # エラーは記録して継続
                
                self.logger.info(f"バッチ {batch_index}/{self.config.repeat_count} 完了")
            
            # 実行完了時刻
            end_time = get_jst_timestamp()
            
            # 結果統計
            result = {
                'execution_id': self.execution_id,
                'start_time': start_time,
                'end_time': end_time,
                'config': self.config,
                'stats': self.stats,
                'output_files': {
                    'experimental': experimental_file,
                    'full_log': full_log_file
                }
            }
            
            self.logger.info(f"実行完了 - 成功: {self.stats['successful_requests']}, 失敗: {self.stats['failed_requests']}")
            return result
            
        except Exception as e:
            self.logger.error(f"実行エラー: {e}")
            raise
    
    
    def _process_single_row(
        self,
        row: pd.Series,
        batch_index: int,
        row_index: int,
        total_batches: int,
        total_rows: int,
        experimental_file: str,
        full_log_file: str,
        start_time: str
    ):
        """
        単一行の処理（API呼び出し + 結果記録）
        
        Args:
            row: CSV行データ
            batch_index: バッチ番号（1-based）
            row_index: 行番号（1-based）
            total_batches: 総バッチ数
            total_rows: 総行数
            experimental_file: 実験用出力ファイルパス
            full_log_file: 完全版出力ファイルパス
            start_time: 実行開始時刻
        """
        current_time = get_jst_timestamp()
        
        # 進捗情報更新
        completed_rows = (batch_index - 1) * total_rows + row_index - 1
        total_requests = total_batches * total_rows
        
        progress = ProgressInfo(
            execution_id=self.execution_id,
            current_batch=batch_index,
            total_batches=total_batches,
            current_row=row_index,
            total_rows=total_rows,
            completed_rows=completed_rows,
            failed_rows=self.stats['failed_requests'],
            start_time=start_time,
            current_time=current_time
        )
        
        # 進捗コールバック呼び出し
        if self.progress_callback:
            self.progress_callback(progress)
        
        # API呼び出し
        prompt = str(row['prompt'])
        question_id = str(row['id'])
        
        self.logger.debug(f"処理中: バッチ{batch_index}, 行{row_index}, ID:{question_id}")
        
        # LLM API呼び出し
        api_result = self.llm_client.call_api(
            prompt=prompt,
            model=self.config.model,
            temperature=self.config.temperature
        )
        
        # 統計更新
        self.stats['total_requests'] += 1
        if api_result['error_type'] is None:
            self.stats['successful_requests'] += 1
            # トークン数が数値の場合のみ加算
            if isinstance(api_result['total_tokens'], int):
                self.stats['total_tokens'] += api_result['total_tokens']
        else:
            self.stats['failed_requests'] += 1
        
        # 複合ID生成: {設問ID}_{バッチ番号}_{行番号}
        output_id = f"{question_id}_{batch_index}_{row_index}"
        
        # 実験用データ行作成
        experimental_row = {
            'id': output_id,
            'original_id': question_id,
            'message_id': api_result['message_id'],
            'prompt': prompt,
            'request_ts': api_result['request_ts'],
            'receive_ts': api_result['receive_ts'],
            'chatgpt_output_raw': api_result['content'],
            'comments': self._format_comments(api_result),
            'model': self.config.model
        }
        
        # 完全版データ行作成
        full_log_row = {
            'execution_id': self.execution_id,
            'batch_index': batch_index,
            'row_index': row_index,
            'id': output_id,
            'original_id': question_id,
            'message_id': api_result['message_id'],
            'prompt': prompt,
            'request_ts': api_result['request_ts'],
            'receive_ts': api_result['receive_ts'],
            'chatgpt_output_raw': api_result['content'],
            'comments': self._format_comments(api_result),
            'model': self.config.model,
            'temperature': self.config.temperature,
            'total_tokens': api_result['total_tokens'],
            'prompt_tokens': api_result['prompt_tokens'],
            'completion_tokens': api_result['completion_tokens']
        }
        
        # CSVファイルに追記
        append_to_experimental_csv(experimental_row, experimental_file)
        append_to_full_log_csv(full_log_row, full_log_file)
    
    
    def _format_comments(self, api_result: Dict) -> str:
        """
        コメント欄の整形（エラー時は詳細情報をJSON形式で記録）
        
        Args:
            api_result: API結果
            
        Returns:
            str: 整形されたコメント
        """
        if api_result['error_type'] is None:
            return ""  # 正常時は空欄
        
        # エラー時はJSON形式で詳細情報を記録
        return self.llm_client.format_error_comment(api_result['error_details'])
    
    
    def _get_output_file_path(self, is_full_log: bool = False) -> str:
        """
        出力ファイルパスを生成
        
        Args:
            is_full_log: 完全版ログかどうか
            
        Returns:
            str: ファイルパス
        """
        import os
        
        # ファイル名生成
        filename = generate_filename(
            subject=self.config.subject,
            year=self.config.year,
            is_full_log=is_full_log
        )
        
        # ディレクトリパス
        if is_full_log:
            dir_path = os.path.join(self.config.output_dir, 'full')
        else:
            dir_path = os.path.join(self.config.output_dir, 'experimental')
        
        # ディレクトリ作成
        os.makedirs(dir_path, exist_ok=True)
        
        return os.path.join(dir_path, filename)


def create_runner(
    model: str = "gpt-4.1-mini",
    temperature: float = 1.0,
    subject: str = "",
    year: str = "",
    repeat_count: int = 1,
    output_dir: str = "./outputs",
    max_workers: int = 5,
    api_key: Optional[str] = None
) -> ExamRunner:
    """
    実行エンジンのファクトリ関数
    
    Args:
        model: 使用するモデル名
        temperature: temperature値
        subject: 科目名
        year: 年度
        repeat_count: リピート回数
        output_dir: 出力ディレクトリ
        max_workers: 並列度（最大5推奨）
        api_key: OpenAI APIキー
        
    Returns:
        ExamRunner: 設定済み実行エンジン
    """
    config = RunnerConfig(
        model=model,
        temperature=temperature,
        subject=subject,
        year=year,
        repeat_count=repeat_count,
        output_dir=output_dir,
        max_workers=max_workers
    )
    
    return ExamRunner(config=config, api_key=api_key)