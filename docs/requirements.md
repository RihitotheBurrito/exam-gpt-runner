# Exam GPT Runner - 仕様書

## 目的

* 共通テスト問題（年度ごと・設問ごと）を**完全独立**にAPIへ投げ、**ブラウザ版に近い挙動**で回答を取得・記録する。

## モデルと再現性

* モデルはUIで選択（初期値：`gpt-4.1-mini`）。
* `temperature=1# 実装メモ

* API* API呼び出しは**毎回userのみ**。systemは空（＝標準化による影響ゼロ）。
* `message_id` はSDKレスポンスのIDを格納。
* タイムスタンプはJST整形文字列のみをCSVに出力（指定どおり"UNIXから変換済み"）。
* 1回の「実行」につき1ファイル。**20回**なら20ファイル。
* 並列処理: バッチ内行を最大5並列、バッチ間は逐次実行。は**毎回userのみ**。systemは空（＝標準化による影響ゼロ）
* `message_id` はSDKレスポンスのIDを格納。エラー時は`ERROR_{error_type}`形式
* タイムスタンプはJST整形文字列（ミリ秒精度）でCSVに出力
* ファイル名のタイムスタンプは ISO 8601準拠、ファイル名安全形式
* 1回の実行につき2ファイル生成（実験用 + 完全版）
* リピート回数分だけタイムスタンプ違いのファイルペアが生成される（UIで変更可、未記録）。
* 各設問は**履歴ゼロ**（systemなし・userのみ）で単発呼び出し。

## 入力

* 形式：CSV（UTF-8 BOM付き）
* カラム固定：`id, prompt`
* 意味：1行＝1設問、1ファイル＝1年度分
* 例：2024年度（最大50問程度）

## 実行（バッチ）

* UIで以下を指定：

  * 入力CSV（1年度分）
  * 出力フォルダ（ダイアログで選択、パスは`.env`に保持。出力先は`.gitignore`）
  * 科目名 / 年度（ファイル名に使用）
  * リピート回数（同じCSVを n 回逐次実行。バッチ内行は並列処理（最大5並列））
* 1回の実行＝1つの出力CSVを生成。
  ※同一年度を複数回まわすと**タイムスタンプ違いの複数ファイル**ができます（`1年度=1CSV`の原則は“1バッチ=1CSV”として運用）。

## 出力

### 形式1：実験用（CSV、UTF-8 BOM付き）
* **用途**: 実験・分析用の軽量出力
* **列**
  * `id`（複合ID: `{設問ID}_{バッチ番号}_{行番号}`）
  * `original_id`（元の設問ID）
  * `message_id`（APIレスポンスID。エラー時は`ERROR_{error_type}`形式）
  * `prompt`（入力CSVのpromptと同じ）
  * `request_ts`（JST、`YYYY-MM-DD HH:mm:ss.fff`）
  * `receive_ts`（JST、同形式）
  * `chatgpt_output_raw`（LLM素出力：整形・標準化なし）
  * `comments`（エラー時の構造化詳細情報）
  * `model`（実際に使用したモデル名）
* **ファイル名**: `{timestamp}-{subject}-{year}.csv`
* **出力先**: `outputs/experimental/`

### 形式2：完全版ログ（CSV、UTF-8 BOM付き）
* **用途**: 詳細ログ・トレーサビリティ確保
* **列**
  * `execution_id`（実行セッションID、UUIDv4）
  * `batch_index`（リピート回数内での順序、1-based）
  * `row_index`（CSV内での行番号、1-based）
  * `id`（複合ID: `{設問ID}_{バッチ番号}_{行番号}`）
  * `original_id`（元の設問ID）
  * `message_id`（APIレスポンスID。エラー時は`ERROR_{error_type}`形式）
  * `prompt`
  * `request_ts`（JST、`YYYY-MM-DD HH:mm:ss.fff`）
  * `receive_ts`（JST、同形式）
  * `chatgpt_output_raw`（LLM素出力：整形・標準化なし）
  * `comments`（エラー時の構造化詳細情報）
  * `model`（実際に使用したモデル名）
  * `temperature`（使用したtemperature値）
  * `total_tokens`、`prompt_tokens`、`completion_tokens`（API使用量）
* **ファイル名**: `{timestamp}-{subject}-{year}-full.log.csv`
* **出力先**: `outputs/full/`

### ファイル命名規則
* **タイムスタンプ形式**: `YYYY-MM-DD_HH-mm-ss`（ISO 8601準拠、ファイル名安全）
* **例**: `2025-09-16_03-20-10-数学-2024.csv`


## 例外・失敗時

* APIエラー／タイムアウト時は**リトライなし**（シンプル優先）
* その行の `chatgpt_output_raw` は空欄、`comments` に構造化された詳細情報を書き込み、処理続行
* エラー形式：`message_id` = `ERROR_{error_type}`、`comments` = JSON形式の詳細情報

---

# 技術構成（ローカルWeb UI）

## スタック

* **Python 3.11+**
* ライブラリ：

  * `streamlit`（ローカルWeb UI）
  * `pandas`（CSV I/O）
  * `python-dotenv`（`.env`管理）
  * `openai` 公式SDK
* すべてローカル実行（**サーバ不要**）。GitHub公開：`.env` と `outputs/` は `.gitignore`。

## 画面

1. **設定タブ**

   * モデル選択（`gpt-4.1-mini` デフォルト）
   * temperature（デフォルト1）
   * 出力フォルダ選択（ダイアログ、保存）
2. **実行タブ**

   * 入力CSVアップロード（`id, prompt`検証）
   * 科目名 / 年度 入力
   * リピート回数（例：20）
   * 実行ボタン（進捗バー、件数表示）
   * 終了後、保存先と出力ファイル名を表示＆ダウンロードリンク

## データフロー（簡略）

1. CSV読込 → 列検証
2. 実行セッションID（UUID）生成
3. for **repeat** in 1..n:
   └ ThreadPool(max_workers=5) で各行を並列処理:
   　　- `request_ts` 記録（ミリ秒精度）
   　　- **(systemなし, user=row\.prompt)** でAPI呼出
   　　- `receive_ts` 記録（ミリ秒精度）
   　　- `message_id`、`chatgpt_output_raw`、トークン情報取得
   　　- 実験用・完全版両方に1行追記
4. ファイル名規則で2形式を保存（BOM付き）

## ディレクトリ

```
/project
  ├─ app.py                # Streamlitエントリ（UI）
  ├─ core/
  │   ├─ runner.py         # 実行ループ（並列処理対応）
  │   ├─ io_csv.py         # 入出力/検証/BOM
  │   ├─ llm_client.py     # 単発API呼び出し（model/temperatureを受け取る）
  │   └─ parse_answer.py   # 正規表現で1–10推定（将来機能、現在はスプレッドシートで手動入力）
  ├─ .env.example          # OPENAI_API_KEY, OUTPUT_DIR
  ├─ .gitignore            # .env, outputs/
  ├─ requirements.txt
  └─ outputs/              # 全出力ファイル（gitignore）
      ├─ experimental/     # 形式1（実験用CSV）
      └─ full/             # 形式2（完全版CSV）
```

## .gitignore（要点）

```
.env
outputs/
*.log
```

## requirements.txt（最小）

```
openai
pandas
python-dotenv
streamlit
```

## 並列処理

* **バッチ**: 逐次実行（順序保持）
* **行**: ThreadPoolExecutor（最大5並列）
* **レート制限**: 控えめ並列度でAPI制限回避

---

# 実装メモ（超短）

* API呼び出しは**毎回userのみ**。systemは空（＝標準化による影響ゼロ）。
* `message_id` はSDKレスポンスのIDを格納。
* タイムスタンプはJST整形文字列のみをCSVに出力（指定どおり“UNIXから変換済み”）。
* 1回の「実行」につき1ファイル。**20回**なら20ファイル。

---
