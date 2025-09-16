"""
LLMクライアントモジュール
OpenAI API呼び出し、エラーハンドリング、レスポンス解析機能を提供
"""

import os
import json
import logging
from typing import Dict, Optional, Tuple, Union
from openai import OpenAI
import openai
from core.io_csv import get_jst_timestamp


class LLMClientError(Exception):
    """LLMクライアントエラー"""
    pass


class LLMClient:
    """
    OpenAI APIクライアント
    仕様に従ってsystemなし、userのみでAPI呼び出しを行う
    """
    
    def __init__(self, api_key: Optional[str] = None):
        """
        LLMクライアントを初期化
        
        Args:
            api_key: OpenAI APIキー（Noneの場合は環境変数から取得）
        """
        self.api_key = api_key or os.getenv('OPENAI_API_KEY')
        if not self.api_key:
            raise LLMClientError("OpenAI APIキーが設定されていません")
        
        self.client = OpenAI(api_key=self.api_key)
        
        # ログ設定
        self.logger = logging.getLogger(__name__)
    
    
    def call_api(
        self, 
        prompt: str, 
        model: str = "gpt-4.1-mini", 
        temperature: float = 1.0
    ) -> Dict[str, Union[str, int, None, Dict]]:
        """
        OpenAI APIを呼び出し、結果を解析する
        仕様に従ってsystemなし、userのみで呼び出し
        
        Args:
            prompt: ユーザープロンプト
            model: 使用するモデル名
            temperature: temperature値
            
        Returns:
            Dict: 以下の形式の辞書
            {
                'message_id': str,          # メッセージID（エラー時は ERROR_{error_type}）
                'content': str,             # LLM応答内容
                'request_ts': str,          # リクエスト時刻（JST）
                'receive_ts': str,          # レスポンス受信時刻（JST）
                'total_tokens': int,        # 総トークン数
                'prompt_tokens': int,       # プロンプトトークン数
                'completion_tokens': int,   # 完了トークン数
                'error_type': str,          # エラータイプ（正常時はNone）
                'error_details': dict       # エラー詳細（正常時はNone）
            }
        """
        # リクエスト時刻記録
        request_ts = get_jst_timestamp()
        
        try:
            # API呼び出し（仕様通り：systemなし、userのみ）
            response = self.client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "user", "content": prompt}
                ],
                temperature=temperature
            )
            
            # レスポンス受信時刻記録
            receive_ts = get_jst_timestamp()
            
            # レスポンス解析
            choice = response.choices[0]
            message = choice.message
            usage = response.usage
            
            return {
                'message_id': response.id,
                'content': message.content or "",
                'request_ts': request_ts,
                'receive_ts': receive_ts,
                'total_tokens': usage.total_tokens if usage else 0,
                'prompt_tokens': usage.prompt_tokens if usage else 0,
                'completion_tokens': usage.completion_tokens if usage else 0,
                'error_type': None,
                'error_details': None
            }
            
        except openai.APIConnectionError as e:
            # ネットワーク接続エラー
            receive_ts = get_jst_timestamp()
            error_details = {
                'error_type': 'connection_error',
                'message': 'サーバーに接続できませんでした',
                'cause': str(e.__cause__) if e.__cause__ else None,
                'timestamp': receive_ts
            }
            
            self.logger.error(f"API接続エラー: {error_details}")
            
            return {
                'message_id': 'ERROR_CONNECTION',
                'content': '',
                'request_ts': request_ts,
                'receive_ts': receive_ts,
                'total_tokens': 0,
                'prompt_tokens': 0,
                'completion_tokens': 0,
                'error_type': 'connection_error',
                'error_details': error_details
            }
            
        except openai.RateLimitError as e:
            # レート制限エラー
            receive_ts = get_jst_timestamp()
            error_details = {
                'error_type': 'rate_limit_error',
                'message': 'レート制限に達しました',
                'status_code': getattr(e, 'status_code', None),
                'timestamp': receive_ts
            }
            
            self.logger.error(f"レート制限エラー: {error_details}")
            
            return {
                'message_id': 'ERROR_RATE_LIMIT',
                'content': '',
                'request_ts': request_ts,
                'receive_ts': receive_ts,
                'total_tokens': 0,
                'prompt_tokens': 0,
                'completion_tokens': 0,
                'error_type': 'rate_limit_error',
                'error_details': error_details
            }
            
        except openai.APIStatusError as e:
            # その他のAPI ステータスエラー
            receive_ts = get_jst_timestamp()
            error_details = {
                'error_type': 'api_status_error',
                'message': f'API ステータスエラー: {e.status_code}',
                'status_code': e.status_code,
                'response': str(e.response) if e.response else None,
                'request_id': getattr(e, 'request_id', None),
                'timestamp': receive_ts
            }
            
            self.logger.error(f"API ステータスエラー: {error_details}")
            
            return {
                'message_id': 'ERROR_API_STATUS',
                'content': '',
                'request_ts': request_ts,
                'receive_ts': receive_ts,
                'total_tokens': 0,
                'prompt_tokens': 0,
                'completion_tokens': 0,
                'error_type': 'api_status_error',
                'error_details': error_details
            }
            
        except Exception as e:
            # その他の予期しないエラー
            receive_ts = get_jst_timestamp()
            error_details = {
                'error_type': 'unexpected_error',
                'message': f'予期しないエラーが発生しました: {str(e)}',
                'exception_type': type(e).__name__,
                'timestamp': receive_ts
            }
            
            self.logger.error(f"予期しないエラー: {error_details}")
            
            return {
                'message_id': 'ERROR_UNEXPECTED',
                'content': '',
                'request_ts': request_ts,
                'receive_ts': receive_ts,
                'total_tokens': 0,
                'prompt_tokens': 0,
                'completion_tokens': 0,
                'error_type': 'unexpected_error',
                'error_details': error_details
            }
    
    
    def format_error_comment(self, error_details: Dict) -> str:
        """
        エラー詳細をJSON形式の文字列に整形
        
        Args:
            error_details: エラー詳細辞書
            
        Returns:
            str: JSON形式のエラー詳細文字列
        """
        if not error_details:
            return ""
        
        try:
            return json.dumps(error_details, ensure_ascii=False, indent=2)
        except Exception:
            return str(error_details)
    
    
    def validate_model(self, model: str) -> bool:
        """
        指定されたモデルが利用可能かチェック
        
        Args:
            model: モデル名
            
        Returns:
            bool: モデルが利用可能かどうか
        """
        try:
            # モデル一覧取得してチェック
            models = self.client.models.list()
            available_models = [m.id for m in models.data]
            return model in available_models
        except Exception:
            # エラーが発生した場合は True を返す（実行時エラーでチェック）
            return True
    
    
    def get_available_models(self) -> list:
        """
        利用可能なモデル一覧を取得
        
        Returns:
            list: 利用可能なモデル名のリスト
        """
        try:
            models = self.client.models.list()
            return [m.id for m in models.data if 'gpt' in m.id.lower()]
        except Exception as e:
            self.logger.error(f"モデル一覧取得エラー: {e}")
            # フォールバック: 一般的なモデル名を返す
            return ["gpt-4.1-mini", "gpt-4o", "gpt-3.5-turbo"]


def create_llm_client(api_key: Optional[str] = None) -> LLMClient:
    """
    LLMクライアントのファクトリ関数
    
    Args:
        api_key: OpenAI APIキー
        
    Returns:
        LLMClient: 初期化されたLLMクライアント
    """
    return LLMClient(api_key=api_key)