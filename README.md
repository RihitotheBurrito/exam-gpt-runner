# Exam GPT Runner

**共通テスト問題を完全独立でAPIに投げて回答を取得・記録するシステム**

Streamlitベースのローカル Web UI アプリケーション。各設問を履歴ゼロ・systemなしで単発API呼び出しし、2形式のCSVファイルに出力します。

## 📋 主な機能

- **完全独立実行**: 各設問をsystemなし・userのみで単発呼び出し
- **2形式出力**: 実験用(8列)・完全版(12列)のCSVファイル生成 
- **リピート機能**: 同一CSVを複数回実行可能
- **進捗追跡**: リアルタイム進捗表示とバックグラウンド実行
- **エラー継続**: API エラー時も処理を継続し詳細ログを記録

## 🚀 クイックスタート

### 1. 環境セットアップ
```bash
# リポジトリをクローン
git clone <repository-url>
cd exam-gpt-runner

# 依存関係をインストール
pip install -r requirements.txt

# 環境設定ファイルを作成
cp .env.example .env
```

### 2. API キー設定
`.env`ファイルにOpenAI API キーを設定:
```bash
OPENAI_API_KEY=your_api_key_here
OUTPUT_DIR=outputs
```

### 3. アプリケーション起動
```bash
streamlit run app.py
```

ブラウザで `http://localhost:8501` を開いてアクセス。

## 💾 入力形式

**CSV（UTF-8 BOM付き）**
```csv
id,prompt
test_001,2+2の答えは何ですか？
test_002,日本の首都はどこですか？
```

## 📊 出力形式

### 実験用CSV（`outputs/experimental/`）
```
id, message_id, prompt, request_ts, receive_ts, 
chatgpt_output_raw, comments, model
```

### 完全版CSV（`outputs/full/`）
```
execution_id, batch_index, row_index, id, message_id, prompt, 
request_ts, receive_ts, chatgpt_output_raw, comments, 
model, temperature, total_tokens, prompt_tokens, completion_tokens
```

## 🔧 使用方法

1. **設定タブ**: モデル選択・temperature・出力フォルダを設定
2. **実行タブ**: CSVアップロード・科目名/年度入力・リピート回数設定
3. **実行**: ボタンクリックで処理開始、進捗バーで状況確認
4. **結果取得**: 完了後にファイルダウンロード

## 📁 プロジェクト構造

```
exam-gpt-runner/
├── app.py                # Streamlitメインアプリ
├── core/                 # コアモジュール
│   ├── io_csv.py        # CSV入出力・BOM処理
│   ├── llm_client.py    # OpenAI API クライアント
│   ├── runner.py        # 実行エンジン
│   └── parse_answer.py  # 将来拡張用
├── ui/                  # UIコンポーネント
│   ├── settings_tab.py  # 設定タブ
│   └── execution_tab.py # 実行タブ
├── outputs/             # 出力ディレクトリ（gitignore）
│   ├── experimental/    # 実験用CSV
│   └── full/           # 完全版CSV
├── docs/               # ドキュメント
└── requirements.txt    # 依存関係
```

## ⚙️ 技術仕様

- **Python**: 3.11+
- **フレームワーク**: Streamlit
- **API**: OpenAI SDK
- **データ処理**: pandas（UTF-8 BOM対応）
- **タイムゾーン**: JST（ミリ秒精度）
- **ファイル名**: ISO 8601準拠（`YYYY-MM-DD_HH-mm-ss`）

## 🔒 セキュリティ

- `.env`ファイルはGit管理対象外
- `outputs/`ディレクトリもGit管理対象外
- API キーはセッション状態で管理

## ⚠️ 注意事項

- API エラー時はリトライなし（シンプル設計）
- 並列処理なし（レート制限対応）
- リピート実行時は実行毎に別ファイル生成
- 各設問は完全独立（履歴・systemなし）