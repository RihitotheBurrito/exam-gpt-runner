"""
Streamlit実行タブUI
CSV処理の実行、進捗表示、結果ダウンロード機能を提供
"""

import streamlit as st
import pandas as pd
import os
import tempfile
import threading
import time
import logging
from typing import Optional, Dict, Any
from io import BytesIO
from core.io_csv import read_input_csv, CSVValidationError
from core.runner import create_runner, ProgressInfo
from core.llm_client import LLMClientError

# ログ設定
log_dir = 'logs'
os.makedirs(log_dir, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),  # コンソール出力
        logging.FileHandler(os.path.join(log_dir, 'exam_runner.log'))  # ファイル出力
    ]
)
logger = logging.getLogger(__name__)


class ExecutionTab:
    """実行タブのUIコンポーネント"""
    
    def __init__(self):
        """実行タブを初期化"""
        self._init_session_state()
    
    def _init_session_state(self):
        """セッション状態の初期化"""
        # ファイルアップロード関連
        if 'uploaded_file' not in st.session_state:
            st.session_state.uploaded_file = None
        if 'csv_data' not in st.session_state:
            st.session_state.csv_data = None
        if 'csv_validation_error' not in st.session_state:
            st.session_state.csv_validation_error = None
        
        # 実行設定
        if 'subject' not in st.session_state:
            st.session_state.subject = ""
        if 'year' not in st.session_state:
            st.session_state.year = ""
        if 'repeat_count' not in st.session_state:
            st.session_state.repeat_count = 1
        
        # 実行状態
        if 'is_running' not in st.session_state:
            st.session_state.is_running = False
        if 'execution_progress' not in st.session_state:
            st.session_state.execution_progress = None
        if 'execution_result' not in st.session_state:
            st.session_state.execution_result = None
        if 'execution_error' not in st.session_state:
            st.session_state.execution_error = None
    
    def render(self):
        """実行タブUIをレンダリング"""
        st.header("🚀 実行")
        
        # CSV アップロードセクション
        self._render_file_upload_section()
        
        if st.session_state.csv_data is not None:
            st.divider()
            
            # 実行設定セクション
            self._render_execution_settings()
            
            st.divider()
            
            # 実行ボタンと進捗セクション
            self._render_execution_section()
            
            if st.session_state.execution_result:
                st.divider()
                
                # 結果表示セクション
                self._render_results_section()
    
    def _render_file_upload_section(self):
        """ファイルアップロードセクション"""
        st.subheader("📁 入力ファイル")
        
        # ファイルアップローダー
        uploaded_file = st.file_uploader(
            "CSVファイルをアップロード",
            type=['csv'],
            help="UTF-8 BOM付きCSV、id と prompt 列が必要です",
            key="csv_uploader"
        )
        
        if uploaded_file is not None:
            if uploaded_file != st.session_state.uploaded_file:
                # 新しいファイルがアップロードされた
                st.session_state.uploaded_file = uploaded_file
                self._validate_csv_file(uploaded_file)
        
        # CSV検証結果の表示
        if st.session_state.csv_validation_error:
            st.error(f"❌ CSV検証エラー: {st.session_state.csv_validation_error}")
        elif st.session_state.csv_data is not None:
            st.success(f"✅ CSV検証完了: {len(st.session_state.csv_data)}行")
            
            # データプレビュー
            with st.expander("📊 データプレビュー"):
                st.dataframe(
                    st.session_state.csv_data.head(10),
                    width="stretch"
                )
                
                if len(st.session_state.csv_data) > 10:
                    st.info(f"最初の10行を表示中（全{len(st.session_state.csv_data)}行）")
    
    def _validate_csv_file(self, uploaded_file):
        """CSVファイルの検証"""
        try:
            # 一時ファイルに保存
            with tempfile.NamedTemporaryFile(mode='wb', delete=False, suffix='.csv') as tmp_file:
                tmp_file.write(uploaded_file.getvalue())
                tmp_file_path = tmp_file.name
            
            # CSV読み込み・検証
            df = read_input_csv(tmp_file_path)
            
            # 成功時
            st.session_state.csv_data = df
            st.session_state.csv_validation_error = None
            
            # 一時ファイル削除
            os.unlink(tmp_file_path)
            
        except CSVValidationError as e:
            st.session_state.csv_data = None
            st.session_state.csv_validation_error = str(e)
        except Exception as e:
            st.session_state.csv_data = None
            st.session_state.csv_validation_error = f"ファイル読み込みエラー: {e}"
    
    def _render_execution_settings(self):
        """実行設定セクション"""
        st.subheader("⚙️ 実行設定")
        
        col1, col2 = st.columns(2)
        
        with col1:
            # 科目名入力
            subject = st.text_input(
                "科目名",
                value=st.session_state.subject,
                placeholder="例: 数学",
                help="ファイル名に使用されます",
                key="subject_input"
            )
            st.session_state.subject = subject
        
        with col2:
            # 年度入力
            year = st.text_input(
                "年度",
                value=st.session_state.year,
                placeholder="例: 2024",
                help="ファイル名に使用されます",
                key="year_input"
            )
            st.session_state.year = year
        
        # リピート回数設定
        repeat_count = st.number_input(
            "リピート回数",
            min_value=1,
            max_value=100,
            value=st.session_state.repeat_count,
            help="同じCSVを何回実行するか（例：20回）",
            key="repeat_input"
        )
        st.session_state.repeat_count = repeat_count
        
        # 設定サマリー
        if subject and year:
            total_requests = len(st.session_state.csv_data) * repeat_count
            
            col1, col2, col3 = st.columns(3)
            with col1:
                st.metric("問題数", len(st.session_state.csv_data))
            with col2:
                st.metric("リピート回数", repeat_count)
            with col3:
                st.metric("総API呼び出し数", total_requests)
            
            # 推定時間（仮定：1API呼び出し = 2秒）
            estimated_time = total_requests * 2
            if estimated_time > 60:
                time_str = f"{estimated_time // 60}分{estimated_time % 60}秒"
            else:
                time_str = f"{estimated_time}秒"
            
            st.info(f"📊 推定実行時間: 約{time_str}（1API呼び出し≈2秒として）")
    
    def _render_execution_section(self):
        """実行ボタンと進捗セクション"""
        st.subheader("▶️ 実行")
        
        # 実行前の検証
        can_execute = self._validate_execution_settings()
        
        if not can_execute:
            st.warning("⚠️ 実行するには以下を設定してください:")
            issues = []
            if not st.session_state.subject:
                issues.append("科目名")
            if not st.session_state.year:
                issues.append("年度")
            if not os.getenv('OPENAI_API_KEY'):
                issues.append("OpenAI APIキー（設定タブ）")
            if not hasattr(st.session_state, 'output_dir') or not os.path.exists(st.session_state.output_dir):
                issues.append("出力フォルダ（設定タブ）")
            
            for issue in issues:
                st.write(f"• {issue}")
        
        # 実行ボタン
        col1, col2 = st.columns([3, 1])
        
        with col1:
            if st.button(
                "🚀 実行開始",
                disabled=not can_execute or st.session_state.is_running,
                width="stretch",
                type="primary"
            ):
                self._start_execution()
        
        with col2:
            if st.session_state.is_running:
                if st.button("⏹️ 停止", width="stretch"):
                    self._stop_execution()
        
        # 進捗表示 - 実行中の場合のみ
        if st.session_state.is_running:
            self._render_progress_display()
        
        # 実行完了の場合
        elif hasattr(st.session_state, 'execution_result') and st.session_state.execution_result:
            st.success("✅ **実行完了しました！**")
            self._render_results_section()
        
        # エラー表示
        if st.session_state.execution_error:
            st.error(f"❌ 実行エラー: {st.session_state.execution_error}")
            if st.button("🔄 エラーをクリア"):
                st.session_state.execution_error = None
                st.rerun()
    
    def _render_results_section(self):
        """実行結果セクションを表示"""
        try:
            st.markdown("### 📊 実行結果")
            
            result = st.session_state.execution_result
            
            # サマリー表示
            col1, col2, col3, col4 = st.columns(4)
            with col1:
                st.metric("📝 総問題数", result.get('total_questions', 0))
            with col2:
                st.metric("✅ 成功", result.get('success_count', 0))
            with col3:
                st.metric("❌ 失敗", result.get('error_count', 0))
            with col4:
                success_rate = 0
                if result.get('total_questions', 0) > 0:
                    success_rate = (result.get('success_count', 0) / result.get('total_questions', 0)) * 100
                st.metric("📈 成功率", f"{success_rate:.1f}%")
            
            # 実行詳細
            if result.get('execution_time'):
                st.info(f"⏱️ 実行時間: {result.get('execution_time'):.1f}秒")
            
            if result.get('used_model'):
                st.info(f"🤖 使用モデル: {result.get('used_model')}")
            
            # ログファイルパス
            if result.get('log_file'):
                st.info(f"📁 ログファイル: `{result.get('log_file')}`")
            
            # 出力ファイルパス
            if result.get('output_file'):
                st.success(f"💾 出力ファイル: `{result.get('output_file')}`")
                
                # ダウンロードボタン
                try:
                    import os
                    if os.path.exists(result.get('output_file')):
                        with open(result.get('output_file'), 'rb') as f:
                            file_data = f.read()
                        
                        st.download_button(
                            label="📥 結果ファイルをダウンロード",
                            data=file_data,
                            file_name=os.path.basename(result.get('output_file')),
                            mime='text/csv'
                        )
                except Exception as e:
                    st.warning(f"ダウンロードボタンの生成中にエラーが発生しました: {e}")
            
            # 新しい実行ボタン
            st.markdown("---")
            if st.button("🔄 新しい実行を開始", type="primary"):
                # 結果をクリアして新しい実行の準備
                st.session_state.execution_result = None
                st.session_state.execution_error = None
                st.rerun()
                
        except Exception as e:
            st.error(f"結果表示中にエラーが発生しました: {e}")

    def _validate_execution_settings(self) -> bool:
        """実行設定の検証"""
        return (
            bool(st.session_state.subject) and
            bool(st.session_state.year) and
            bool(os.getenv('OPENAI_API_KEY')) and
            hasattr(st.session_state, 'output_dir') and
            os.path.exists(st.session_state.output_dir)
        )
    
    def _start_execution(self):
        """実行開始"""
        logger.info("🚀 実行開始が要求されました")
        
        # セッション状態のデバッグ情報
        logger.info(f"設定: モデル={getattr(st.session_state, 'selected_model', 'None')}, "
                   f"温度={getattr(st.session_state, 'temperature', 'None')}, "
                   f"科目={getattr(st.session_state, 'subject', 'None')}, "
                   f"年度={getattr(st.session_state, 'year', 'None')}")
        
        st.session_state.is_running = True
        st.session_state.execution_progress = None
        st.session_state.execution_result = None
        st.session_state.execution_error = None
        
        logger.info("セッション状態を初期化しました")
        
        # CSVデータの確認
        if not hasattr(st.session_state, 'csv_data') or st.session_state.csv_data is None:
            error_msg = "CSVデータが見つかりません"
            logger.error(error_msg)
            st.session_state.execution_error = error_msg
            st.session_state.is_running = False
            return
        
        logger.info(f"CSV行数: {len(st.session_state.csv_data)}")
        
        # 一時ファイルに保存
        try:
            with tempfile.NamedTemporaryFile(mode='w', delete=False, suffix='.csv', encoding='utf-8-sig') as tmp_file:
                st.session_state.csv_data.to_csv(tmp_file, index=False)
                csv_file_path = tmp_file.name
            logger.info(f"一時ファイル作成: {csv_file_path}")
        except Exception as e:
            error_msg = f"一時ファイル作成エラー: {e}"
            logger.error(error_msg)
            st.session_state.execution_error = error_msg
            st.session_state.is_running = False
            return
        # セッション状態をローカル変数にコピー（スレッド実行前）
        model = st.session_state.selected_model
        temperature = st.session_state.temperature
        subject = st.session_state.subject
        year = st.session_state.year
        repeat_count = st.session_state.repeat_count
        output_dir = st.session_state.output_dir
        
        logger.info(f"設定値コピー完了: model={model}, subject={subject}, year={year}")
        
        # 別スレッドで実行
        def run_execution():
            try:
                logger.info("🔧 実行エンジンを作成中...")
                
                # 実行エンジン作成（ローカル変数を使用）
                runner = create_runner(
                    model=model,
                    temperature=temperature,
                    subject=subject,
                    year=year,
                    repeat_count=repeat_count,
                    output_dir=output_dir
                )
                logger.info("✅ 実行エンジン作成完了")
                
                # 進捗コールバック設定（ログ出力のみ、Streamlit関数は使用しない）
                def progress_callback(progress_info):
                    logger.info(f"📊 進捗: バッチ{progress_info.current_batch}/{progress_info.total_batches}, "
                              f"行{progress_info.current_row}/{progress_info.total_rows}")
                    
                    # セッション状態を直接更新（Streamlit関数は使用しない）
                    try:
                        # スレッド内からのセッション状態更新（ログのみ）
                        logger.info(f"進捗更新: {progress_info.current_row}/{progress_info.total_rows}")
                    except Exception as e:
                        logger.warning(f"進捗更新エラー（継続）: {e}")
                
                logger.info("📞 進捗コールバック設定完了")
                runner.set_progress_callback(progress_callback)
                
                # 実行
                logger.info(f"🚀 CSV処理開始: {csv_file_path}")
                result = runner.run(csv_file_path)
                logger.info("✅ CSV処理完了")
                
                # 結果保存とログ出力
                logger.info("✅ **実行完了**")
                logger.info(f"🤖 使用モデル: {model}")
                logger.info(f"🌡️ 温度設定: {temperature}")
                logger.info(f"📊 実験用ファイル: {result.get('output_files', {}).get('experimental', 'N/A')}")
                logger.info(f"📋 完全版ファイル: {result.get('output_files', {}).get('full_log', 'N/A')}")
                logger.info(f"📈 処理統計: {result.get('stats', {})}")
                
                # セッション状態更新（シンプル化）
                st.session_state.execution_result = result
                st.session_state.is_running = False
                logger.info("� 実行状態を完了に変更")
                
            except Exception as e:
                error_msg = f"実行エラー: {e}"
                logger.error(error_msg, exc_info=True)
                
                # エラー状態更新（シンプル化）
                st.session_state.execution_error = error_msg
                st.session_state.is_running = False
                logger.info("❌ エラー状態に変更")
                    
            finally:
                # 一時ファイル削除
                logger.info("🗑️ 一時ファイル削除中...")
                if os.path.exists(csv_file_path):
                    os.unlink(csv_file_path)
                    logger.info("✅ 一時ファイル削除完了")
        
        # バックグラウンドで実行
        logger.info("🧵 バックグラウンドスレッド開始")
        thread = threading.Thread(target=run_execution, name="ExamRunner")
        thread.daemon = True
        thread.start()
        logger.info("✅ スレッド開始完了")
    
    def _stop_execution(self):
        """実行停止"""
        st.session_state.is_running = False
        st.warning("⏹️ 実行停止が要求されました")
    
    def _render_progress_display(self):
        """進捗表示"""
        if st.session_state.is_running:
            st.info("🔄 実行中...")
            st.text("ターミナルでリアルタイムログを確認してください")
            
            # シンプルな進捗バー（不定）
            progress_bar = st.progress(0)
            
            # 実行情報
            col1, col2 = st.columns(2)
            with col1:
                st.metric("状態", "実行中")
            with col2:
                st.metric("ログ", "ターミナル参照")
        else:
            st.info("⏳ 実行待機中...")
    
def render_execution_tab():
    """実行タブをレンダリング（外部からの呼び出し用）"""
    execution = ExecutionTab()
    execution.render()