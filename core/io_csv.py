"""
CSV入出力モジュール
UTF-8 BOM付きCSVの読み書き、列検証、ファイル名生成機能を提供
"""

import pandas as pd
import os
from datetime import datetime
from typing import Dict, List, Optional, Tuple
import pytz


class CSVValidationError(Exception):
    """CSV検証エラー"""
    pass


def read_input_csv(file_path: str) -> pd.DataFrame:
    """
    入力CSVファイルを読み込み、列検証を行う
    
    Args:
        file_path: CSVファイルのパス
        
    Returns:
        pd.DataFrame: 検証済みのDataFrame
        
    Raises:
        CSVValidationError: 必須列が存在しない場合
        FileNotFoundError: ファイルが存在しない場合
    """
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"ファイルが見つかりません: {file_path}")
    
    try:
        # UTF-8 BOM付きで読み込み
        df = pd.read_csv(file_path, encoding='utf-8-sig')
    except Exception as e:
        raise CSVValidationError(f"CSV読み込みエラー: {str(e)}")
    
    # 必須列の検証
    required_columns = ['id', 'prompt']
    missing_columns = [col for col in required_columns if col not in df.columns]
    
    if missing_columns:
        raise CSVValidationError(f"必須列が不足しています: {missing_columns}")
    
    # 空行の除去
    df = df.dropna(subset=['id', 'prompt'])
    
    if len(df) == 0:
        raise CSVValidationError("有効なデータ行がありません")
    
    return df


def generate_filename(subject: str, year: str, is_full_log: bool = False) -> str:
    """
    ファイル名を生成する (ISO 8601準拠、ファイル名安全形式)
    
    Args:
        subject: 科目名
        year: 年度
        is_full_log: 完全版ログかどうか
        
    Returns:
        str: 生成されたファイル名
    """
    # JSTタイムゾーンで現在時刻を取得
    jst = pytz.timezone('Asia/Tokyo')
    now = datetime.now(jst)
    
    # ISO 8601準拠、ファイル名安全形式
    timestamp = now.strftime('%Y-%m-%d_%H-%M-%S')
    
    if is_full_log:
        return f"{timestamp}-{subject}-{year}-full.log.csv"
    else:
        return f"{timestamp}-{subject}-{year}.csv"


def get_jst_timestamp() -> str:
    """
    JST形式のタイムスタンプを生成 (ミリ秒精度)
    
    Returns:
        str: YYYY-MM-DD HH:mm:ss.fff形式のタイムスタンプ
    """
    jst = pytz.timezone('Asia/Tokyo')
    now = datetime.now(jst)
    return now.strftime('%Y-%m-%d %H:%M:%S.%f')[:-3]  # ミリ秒精度


def write_experimental_csv(
    data: List[Dict], 
    output_dir: str, 
    subject: str, 
    year: str
) -> str:
    """
    実験用CSV出力 (8列構成)
    
    Args:
        data: 出力データのリスト
        output_dir: 出力ディレクトリ
        subject: 科目名
        year: 年度
        
    Returns:
        str: 出力ファイルのパス
    """
    # 実験用ディレクトリの作成
    experimental_dir = os.path.join(output_dir, 'experimental')
    os.makedirs(experimental_dir, exist_ok=True)
    
    # ファイル名生成
    filename = generate_filename(subject, year, is_full_log=False)
    filepath = os.path.join(experimental_dir, filename)
    
    # DataFrame作成 (実験用: 8列)
    columns = [
        'id',
        'message_id',
        'prompt',
        'request_ts',
        'receive_ts',
        'chatgpt_output_raw',
        'comments',
        'model'
    ]
    
    df = pd.DataFrame(data, columns=columns)
    
    # UTF-8 BOM付きで出力
    df.to_csv(filepath, index=False, encoding='utf-8-sig')
    
    return filepath


def write_full_log_csv(
    data: List[Dict], 
    output_dir: str, 
    subject: str, 
    year: str
) -> str:
    """
    完全版ログCSV出力 (12列構成)
    
    Args:
        data: 出力データのリスト
        output_dir: 出力ディレクトリ
        subject: 科目名
        year: 年度
        
    Returns:
        str: 出力ファイルのパス
    """
    # 完全版ディレクトリの作成
    full_dir = os.path.join(output_dir, 'full')
    os.makedirs(full_dir, exist_ok=True)
    
    # ファイル名生成
    filename = generate_filename(subject, year, is_full_log=True)
    filepath = os.path.join(full_dir, filename)
    
    # DataFrame作成 (完全版: 12列)
    columns = [
        'execution_id',
        'batch_index',
        'row_index',
        'id',
        'message_id',
        'prompt',
        'request_ts',
        'receive_ts',
        'chatgpt_output_raw',
        'comments',
        'model',
        'temperature',
        'total_tokens',
        'prompt_tokens',
        'completion_tokens'
    ]
    
    df = pd.DataFrame(data, columns=columns)
    
    # UTF-8 BOM付きで出力
    df.to_csv(filepath, index=False, encoding='utf-8-sig')
    
    return filepath


def append_to_experimental_csv(
    data_row: Dict, 
    filepath: str
) -> None:
    """
    既存の実験用CSVに1行追加
    
    Args:
        data_row: 追加するデータ行
        filepath: CSVファイルのパス
    """
    columns = [
        'id', 'original_id', 'message_id', 'prompt', 'request_ts', 'receive_ts',
        'chatgpt_output_raw', 'comments', 'model'
    ]
    
    # 新しい行をDataFrameとして作成
    new_row = pd.DataFrame([data_row], columns=columns)
    
    # ファイルが存在するかチェック
    if os.path.exists(filepath):
        # 既存ファイルに追記
        new_row.to_csv(filepath, mode='a', header=False, index=False, encoding='utf-8-sig')
    else:
        # 新規ファイル作成
        new_row.to_csv(filepath, index=False, encoding='utf-8-sig')


def append_to_full_log_csv(
    data_row: Dict, 
    filepath: str
) -> None:
    """
    既存の完全版ログCSVに1行追加
    
    Args:
        data_row: 追加するデータ行
        filepath: CSVファイルのパス
    """
    columns = [
        'execution_id', 'batch_index', 'row_index', 'id', 'original_id', 'message_id',
        'prompt', 'request_ts', 'receive_ts', 'chatgpt_output_raw',
        'comments', 'model', 'temperature', 'total_tokens',
        'prompt_tokens', 'completion_tokens'
    ]
    
    # 新しい行をDataFrameとして作成
    new_row = pd.DataFrame([data_row], columns=columns)
    
    # ファイルが存在するかチェック
    if os.path.exists(filepath):
        # 既存ファイルに追記
        new_row.to_csv(filepath, mode='a', header=False, index=False, encoding='utf-8-sig')
    else:
        # 新規ファイル作成
        new_row.to_csv(filepath, index=False, encoding='utf-8-sig')