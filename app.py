#!/usr/bin/env python3
"""
Exam GPT Runner - メインアプリケーション

Streamlitベースのローカル Web UI アプリケーション
共通テスト問題を完全独立でAPIに投げて回答を取得・記録する
"""
import streamlit as st
import os
from pathlib import Path
from dotenv import load_dotenv
import traceback

# 設定の読み込み
load_dotenv()

# 相対インポート
from ui.settings_tab import SettingsTab
from ui.execution_tab import ExecutionTab


def init_session_state():
    """セッション状態の初期化"""
    # API設定関連
    if 'openai_api_key' not in st.session_state:
        st.session_state.openai_api_key = os.getenv('OPENAI_API_KEY', '')
    
    # 基本設定のデフォルト値
    if 'selected_model' not in st.session_state:
        st.session_state.selected_model = 'gpt-4.1-mini'
    
    if 'temperature' not in st.session_state:
        st.session_state.temperature = 1.0
    
    # 出力設定関連
    if 'output_dir' not in st.session_state:
        st.session_state.output_dir = os.getenv('OUTPUT_DIR', str(Path.cwd() / 'outputs'))
    
    # 実行状態関連
    if 'is_running' not in st.session_state:
        st.session_state.is_running = False
    
    if 'last_execution_results' not in st.session_state:
        st.session_state.last_execution_results = None
    
    # エラー表示関連
    if 'error_message' not in st.session_state:
        st.session_state.error_message = None
    
    if 'success_message' not in st.session_state:
        st.session_state.success_message = None


def check_initial_setup():
    """初期セットアップの確認とエラー表示"""
    errors = []
    warnings = []
    
    # OpenAI API キーの確認
    if not st.session_state.openai_api_key:
        errors.append("OpenAI API キーが設定されていません。設定タブでAPIキーを入力してください。")
    
    # 出力ディレクトリの確認
    output_path = Path(st.session_state.output_dir)
    if not output_path.exists():
        try:
            output_path.mkdir(parents=True, exist_ok=True)
            (output_path / 'experimental').mkdir(parents=True, exist_ok=True)
            (output_path / 'full').mkdir(parents=True, exist_ok=True)
            warnings.append(f"出力ディレクトリを作成しました: {output_path}")
        except Exception as e:
            errors.append(f"出力ディレクトリの作成に失敗しました: {e}")
    
    return errors, warnings


def display_messages():
    """エラーメッセージと成功メッセージの表示"""
    # エラーメッセージの表示
    if st.session_state.error_message:
        st.error(st.session_state.error_message)
        # エラーを表示後、セッションから削除
        st.session_state.error_message = None
    
    # 成功メッセージの表示
    if st.session_state.success_message:
        st.success(st.session_state.success_message)
        # 成功メッセージを表示後、セッションから削除
        st.session_state.success_message = None


def display_setup_status(errors, warnings):
    """セットアップ状態の表示"""
    if errors:
        st.error("**セットアップが未完了です**")
        for error in errors:
            st.error(f"❌ {error}")
    
    if warnings:
        for warning in warnings:
            st.warning(f"⚠️ {warning}")
    
    if not errors and not warnings:
        st.success("✅ セットアップが完了しています")


def main():
    """メインアプリケーション"""
    # ページ設定
    st.set_page_config(
        page_title="Exam GPT Runner",
        page_icon="📝",
        layout="wide",
        initial_sidebar_state="expanded"
    )
    
    # セッション状態の初期化
    init_session_state()
    
    # タイトル
    st.title("📝 Exam GPT Runner")
    st.markdown("**共通テスト問題を完全独立でAPIに投げて回答を取得・記録するシステム**")
    
    # 初期セットアップの確認
    errors, warnings = check_initial_setup()
    
    # メッセージ表示
    display_messages()
    
    # セットアップ状態表示
    with st.expander("🔧 システム状態", expanded=bool(errors)):
        display_setup_status(errors, warnings)
    
    # メインタブの作成
    tab1, tab2 = st.tabs(["⚙️ 設定", "🚀 実行"])
    
    try:
        # 設定タブ
        with tab1:
            st.header("⚙️ システム設定")
            settings_tab = SettingsTab()
            settings_tab.render()
        
        # 実行タブ
        with tab2:
            st.header("🚀 実行")
            
            # 設定が未完了の場合は実行タブを無効化
            if errors:
                st.warning("実行するには、まず設定タブでセットアップを完了してください。")
                st.stop()
            
            execution_tab = ExecutionTab()
            execution_tab.render()
    
    except Exception as e:
        st.error(f"アプリケーションエラーが発生しました: {str(e)}")
        
        # デバッグ情報の表示
        with st.expander("🐛 デバッグ情報"):
            st.code(traceback.format_exc())
    
    # サイドバーに実行状態とシステム情報を表示
    with st.sidebar:
        st.header("💫 実行状態")
        
        if st.session_state.is_running:
            st.info("🔄 実行中...")
        else:
            st.success("✅ 待機中")
        
        if st.session_state.last_execution_results:
            st.subheader("📊 最新実行結果")
            results = st.session_state.last_execution_results
            
            if 'experimental_file' in results:
                st.text(f"実験用: {Path(results['experimental_file']).name}")
            
            if 'full_log_file' in results:
                st.text(f"完全版: {Path(results['full_log_file']).name}")
            
            if 'total_processed' in results:
                st.text(f"処理件数: {results['total_processed']}")
            
            if 'execution_time' in results:
                st.text(f"実行時間: {results['execution_time']:.1f}秒")
        
        st.divider()
        
        st.subheader("🔧 システム情報")
        st.text(f"モデル: {st.session_state.selected_model}")
        st.text(f"Temperature: {st.session_state.temperature}")
        st.text(f"出力先: {Path(st.session_state.output_dir).name}")
        
        # API キーの状態表示（マスク済み）
        if st.session_state.openai_api_key:
            masked_key = st.session_state.openai_api_key[:7] + "..." + st.session_state.openai_api_key[-4:]
            st.text(f"API Key: {masked_key}")
        else:
            st.text("API Key: 未設定")


if __name__ == "__main__":
    main()