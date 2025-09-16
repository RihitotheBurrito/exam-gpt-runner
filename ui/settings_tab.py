"""
Streamlit設定タブUI
モデル選択、temperature設定、出力フォルダ選択機能を提供
"""

import streamlit as st
import os
from typing import List, Optional
from dotenv import load_dotenv, set_key
from core.llm_client import create_llm_client, LLMClientError


class SettingsTab:
    """設定タブのUIコンポーネント"""
    
    def __init__(self):
        """設定タブを初期化"""
        # .envファイルを読み込み
        load_dotenv()
        
        # セッション状態の初期化
        self._init_session_state()
    
    def _init_session_state(self):
        """セッション状態の初期化"""
        # モデル設定
        if 'model' not in st.session_state:
            st.session_state.model = "gpt-4.1-mini"  # 仕様書のデフォルト
        
        # temperature設定
        if 'temperature' not in st.session_state:
            st.session_state.temperature = 1.0  # 仕様書のデフォルト
        
        # 出力フォルダ設定
        if 'output_dir' not in st.session_state:
            # .envから読み込み、なければデフォルト値
            env_output_dir = os.getenv('OUTPUT_DIR')
            if env_output_dir and os.path.exists(env_output_dir):
                st.session_state.output_dir = env_output_dir
            else:
                st.session_state.output_dir = "./outputs"
        
        # 利用可能モデル一覧
        if 'available_models' not in st.session_state:
            st.session_state.available_models = []
            st.session_state.models_loaded = False
    
    def render(self):
        """設定タブUIをレンダリング"""
        st.header("⚙️ 設定")
        
        # API キー設定セクション
        self._render_api_key_section()
        
        st.divider()
        
        # モデル設定セクション
        self._render_model_section()
        
        st.divider()
        
        # 出力設定セクション
        self._render_output_section()
        
        # 設定の検証
        self._validate_settings()
    
    def _render_api_key_section(self):
        """APIキー設定セクション"""
        st.subheader("🔑 OpenAI API設定")
        
        current_api_key = os.getenv('OPENAI_API_KEY', '')
        
        if current_api_key:
            st.success("✅ OpenAI APIキーが設定されています")
            # セキュリティのため、キーの一部のみ表示
            masked_key = f"sk-...{current_api_key[-4:]}" if len(current_api_key) > 4 else "sk-..."
            st.text(f"現在のキー: {masked_key}")
            
            # モデル一覧の読み込み
            if not st.session_state.models_loaded:
                self._load_available_models()
        else:
            st.error("❌ OpenAI APIキーが設定されていません")
            st.info("`.env`ファイルでOPENAI_API_KEYを設定してください。")
            
            with st.expander("APIキー設定方法"):
                st.markdown("""
                1. `.env.example`をコピーして`.env`ファイルを作成
                2. `OPENAI_API_KEY=your_api_key_here`を設定
                3. アプリケーションを再起動
                """)
    
    def _render_model_section(self):
        """モデル設定セクション"""
        st.subheader("🤖 モデル設定")
        
        # 利用可能モデル一覧
        if st.session_state.available_models:
            model_options = st.session_state.available_models
            # デフォルトモデルが一覧にない場合は追加
            if st.session_state.model not in model_options:
                model_options = [st.session_state.model] + model_options
        else:
            # フォールバック: 一般的なモデル
            model_options = [
                "gpt-4.1-mini",
                "gpt-4o", 
                "gpt-4",
                "gpt-3.5-turbo"
            ]
        
        # モデル選択（仕様：デフォルト gpt-4.1-mini）
        selected_model = st.selectbox(
            "使用するモデル",
            options=model_options,
            index=model_options.index(st.session_state.model) if st.session_state.model in model_options else 0,
            help="OpenAI APIで使用するモデルを選択してください",
            key="model_selectbox"
        )
        
        # セッション状態を更新
        if selected_model != st.session_state.model:
            st.session_state.model = selected_model
        
        # temperature設定（仕様：デフォルト 1.0）
        temperature = st.slider(
            "Temperature",
            min_value=0.0,
            max_value=2.0,
            value=st.session_state.temperature,
            step=0.1,
            help="値が高いほど創造的で多様な回答、低いほど決定論的で一貫した回答",
            key="temperature_slider"
        )
        
        # セッション状態を更新
        if temperature != st.session_state.temperature:
            st.session_state.temperature = temperature
        
        # 現在の設定表示
        col1, col2 = st.columns(2)
        with col1:
            st.metric("選択モデル", st.session_state.model)
        with col2:
            st.metric("Temperature", f"{st.session_state.temperature:.1f}")
    
    def _render_output_section(self):
        """出力設定セクション"""
        st.subheader("📁 出力設定")
        
        # 現在の出力フォルダ表示
        st.text_input(
            "出力フォルダ",
            value=st.session_state.output_dir,
            disabled=True,
            help="CSVファイルの出力先フォルダ"
        )
        
        # フォルダ選択ボタン（注意：Streamlitは直接フォルダダイアログをサポートしていない）
        col1, col2 = st.columns([3, 1])
        
        with col1:
            new_path = st.text_input(
                "新しい出力パスを入力",
                placeholder="例: /Users/username/Documents/exam-outputs",
                help="絶対パスまたは相対パスを入力してください"
            )
        
        with col2:
            st.write("")  # スペース調整
            st.write("")  # スペース調整
            if st.button("📁 適用", help="新しいパスを適用します"):
                if new_path:
                    self._update_output_dir(new_path)
        
        # フォルダ作成ボタン
        if st.button("📂 出力フォルダを作成", help="出力フォルダが存在しない場合は作成します"):
            self._create_output_directories()
        
        # フォルダ状態の確認
        self._show_folder_status()
    
    def _load_available_models(self):
        """利用可能なモデル一覧を読み込み"""
        try:
            with st.spinner("利用可能なモデルを読み込み中..."):
                client = create_llm_client()
                models = client.get_available_models()
                st.session_state.available_models = models
                st.session_state.models_loaded = True
                st.success(f"✅ {len(models)}個のモデルが利用可能です")
        except LLMClientError as e:
            st.error(f"❌ モデル一覧の取得に失敗: {e}")
            st.session_state.available_models = []
        except Exception as e:
            st.error(f"❌ 予期しないエラー: {e}")
            st.session_state.available_models = []
    
    def _update_output_dir(self, new_path: str):
        """出力フォルダを更新"""
        try:
            # パスの正規化
            normalized_path = os.path.abspath(os.path.expanduser(new_path))
            
            # .envファイルに保存
            env_file = ".env"
            if os.path.exists(env_file):
                set_key(env_file, "OUTPUT_DIR", normalized_path)
                st.session_state.output_dir = normalized_path
                st.success(f"✅ 出力フォルダを更新しました: {normalized_path}")
            else:
                st.error("❌ .envファイルが見つかりません")
        except Exception as e:
            st.error(f"❌ 出力フォルダの更新に失敗: {e}")
    
    def _create_output_directories(self):
        """出力ディレクトリを作成"""
        try:
            base_dir = st.session_state.output_dir
            experimental_dir = os.path.join(base_dir, "experimental")
            full_dir = os.path.join(base_dir, "full")
            
            os.makedirs(experimental_dir, exist_ok=True)
            os.makedirs(full_dir, exist_ok=True)
            
            st.success("✅ 出力フォルダを作成しました")
        except Exception as e:
            st.error(f"❌ フォルダ作成に失敗: {e}")
    
    def _show_folder_status(self):
        """フォルダの状態を表示"""
        base_dir = st.session_state.output_dir
        experimental_dir = os.path.join(base_dir, "experimental")
        full_dir = os.path.join(base_dir, "full")
        
        col1, col2, col3 = st.columns(3)
        
        with col1:
            if os.path.exists(base_dir):
                st.success("📁 ベースフォルダ: ✅")
            else:
                st.error("📁 ベースフォルダ: ❌")
        
        with col2:
            if os.path.exists(experimental_dir):
                st.success("📊 実験用フォルダ: ✅")
            else:
                st.warning("📊 実験用フォルダ: ❌")
        
        with col3:
            if os.path.exists(full_dir):
                st.success("📋 完全版フォルダ: ✅")
            else:
                st.warning("📋 完全版フォルダ: ❌")
    
    def _validate_settings(self):
        """設定の検証"""
        st.subheader("🔍 設定検証")
        
        issues = []
        
        # APIキーチェック
        if not os.getenv('OPENAI_API_KEY'):
            issues.append("OpenAI APIキーが設定されていません")
        
        # 出力フォルダチェック
        if not os.path.exists(st.session_state.output_dir):
            issues.append("出力フォルダが存在しません")
        
        # 設定値チェック
        if not st.session_state.model:
            issues.append("モデルが選択されていません")
        
        if not (0.0 <= st.session_state.temperature <= 2.0):
            issues.append("Temperatureが有効範囲外です（0.0-2.0）")
        
        if issues:
            st.error("❌ 設定に問題があります:")
            for issue in issues:
                st.write(f"• {issue}")
        else:
            st.success("✅ すべての設定が正常です")
    
    def get_current_settings(self) -> dict:
        """現在の設定を取得"""
        return {
            'model': st.session_state.model,
            'temperature': st.session_state.temperature,
            'output_dir': st.session_state.output_dir,
            'api_key_set': bool(os.getenv('OPENAI_API_KEY'))
        }


def render_settings_tab():
    """設定タブをレンダリング（外部からの呼び出し用）"""
    settings = SettingsTab()
    settings.render()
    return settings.get_current_settings()