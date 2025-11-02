# ローカル開発環境セットアップガイド

このガイドでは、Azure環境にデプロイ済みのモデル（gpt-4.1、gpt-4.1-mini、gpt-4o-mini）を使用してローカルでテストする方法を説明します。

## 前提条件

- Azure OpenAI Serviceにアクセス権限があること
- 以下のモデルがデプロイ済み:
  - `gpt-4.1`
  - `gpt-4.1-mini`
  - `gpt-4o-mini`
- Azure AI Foundryプロジェクトが作成済み
- Python 3.11以上
- Node.js 18以上

## 1. バックエンド環境設定

### .envファイルの作成

`src/backend/.env`ファイルを作成してください:

```bash
cd /workspaces/Multi-Agent-Custom-Automation-Engine-Solution-Accelerator-For-Fujitsu/src/backend
cp .env.sample .env
```

### 環境変数の設定

`.env`ファイルを編集して、以下の値を設定してください:

```bash
# Cosmos DB設定
COSMOSDB_ENDPOINT=<あなたのCosmosDBエンドポイント>
COSMOSDB_DATABASE=macae
COSMOSDB_CONTAINER=memory

# Azure OpenAI設定
AZURE_OPENAI_ENDPOINT=<あなたのAzure OpenAIエンドポイント>
AZURE_OPENAI_MODEL_NAME=gpt-4.1
AZURE_OPENAI_DEPLOYMENT_NAME=gpt-4.1
AZURE_OPENAI_API_VERSION=2024-08-01-preview

# Azure AI Foundry設定
AZURE_AI_PROJECT_ENDPOINT=<あなたのAI Foundryプロジェクトエンドポイント>
AZURE_AI_SUBSCRIPTION_ID=<あなたのサブスクリプションID>
AZURE_AI_RESOURCE_GROUP=<あなたのリソースグループ名>
AZURE_AI_PROJECT_NAME=<あなたのプロジェクト名>
AZURE_AI_MODEL_DEPLOYMENT_NAME=gpt-4.1
AZURE_AI_AGENT_MODEL_DEPLOYMENT_NAME=gpt-4.1
AZURE_COGNITIVE_SERVICES="https://cognitiveservices.azure.com/.default"

# Application Insights (オプション)
APPLICATIONINSIGHTS_CONNECTION_STRING=<あなたのApplication Insights接続文字列>
APPLICATIONINSIGHTS_INSTRUMENTATION_KEY=<あなたのInstrumentation Key>

# Azure AI Search設定
AZURE_AI_SEARCH_CONNECTION_NAME=<あなたのSearch接続名>
AZURE_AI_SEARCH_INDEX_NAME=macae-index
AZURE_AI_SEARCH_ENDPOINT=<あなたのSearch エンドポイント>
AZURE_AI_SEARCH_API_KEY=<あなたのSearch APIキー>

# サポートされているモデル
SUPPORTED_MODELS='["gpt-4.1","gpt-4.1-mini","gpt-4o-mini"]'

# その他の設定
APP_ENV=dev
BACKEND_API_URL=http://localhost:8000
TENANT_ID=<あなたのテナントID>
CLIENT_ID=<あなたのクライアントID>
```

### 必須の環境変数

最小限、以下の環境変数が必要です:

1. **COSMOSDB_ENDPOINT** - Cosmos DBのエンドポイント
2. **AZURE_OPENAI_ENDPOINT** - Azure OpenAIのエンドポイント
3. **AZURE_AI_PROJECT_ENDPOINT** - AI Foundryプロジェクトのエンドポイト
4. **AZURE_AI_SUBSCRIPTION_ID** - Azureサブスクリプション ID
5. **AZURE_AI_RESOURCE_GROUP** - リソースグループ名
6. **AZURE_AI_PROJECT_NAME** - AI Foundryプロジェクト名

### Azure環境情報の取得方法

#### Azure Portal経由:

1. **Cosmos DB エンドポイント**:
   ```bash
   Azureポータル → Cosmos DB → 概要 → URI
   ```

2. **Azure OpenAI エンドポイント**:
   ```bash
   Azureポータル → Azure OpenAI → キーとエンドポイント
   ```

3. **AI Foundry プロジェクト情報**:
   ```bash
   https://ai.azure.com → プロジェクト → 設定
   ```

#### Azure CLI経由:

```bash
# ログイン
az login

# サブスクリプションID取得
az account show --query id -o tsv

# Cosmos DB エンドポイント取得
az cosmosdb show --name <cosmosdb-account-name> --resource-group <resource-group-name> --query documentEndpoint -o tsv

# Azure OpenAI エンドポイント取得
az cognitiveservices account show --name <openai-account-name> --resource-group <resource-group-name> --query properties.endpoint -o tsv

# AI Search エンドポイント取得
az search service show --name <search-service-name> --resource-group <resource-group-name> --query "properties.networkRuleSet.ipRules[0].value" -o tsv
```

## 2. Python依存関係のインストール

```bash
cd /workspaces/Multi-Agent-Custom-Automation-Engine-Solution-Accelerator-For-Fujitsu/src/backend

# 仮想環境の作成
python -m venv venv

# 仮想環境の有効化
source venv/bin/activate  # Linux/Mac
# または
.\venv\Scripts\activate  # Windows

# 依存関係のインストール
pip install -r requirements.txt
```

## 3. フロントエンド環境設定

### .envファイルの作成

```bash
cd /workspaces/Multi-Agent-Custom-Automation-Engine-Solution-Accelerator-For-Fujitsu/src/frontend
cp .env.sample .env
```

### 環境変数の設定

```bash
REACT_APP_BACKEND_URL=http://localhost:8000
```

### 依存関係のインストール

```bash
cd /workspaces/Multi-Agent-Custom-Automation-Engine-Solution-Accelerator-For-Fujitsu/src/frontend

# 依存関係のインストール
npm install
```

## 4. エージェント設定の確認

`data/agent_teams/fujitsu-poc.json`で以下のエージェントが設定されています:

1. **CustomerDataAgent** (gpt-4.1) - Code Interpreter有効
2. **OrderDataAgent** (gpt-4.1) - Code Interpreter有効
3. **AnalysisRecommendationAgent** (gpt-4o-mini) - 軽量モデル
4. **ProxyAgent** - 人間の介入用

### モデルのマッピング

```json
{
  "gpt-4.1": "高性能モデル（データ分析、グラフ生成）",
  "gpt-4.1-mini": "中性能モデル（予備）",
  "gpt-4o-mini": "軽量高速モデル（分析・推奨）"
}
```

## 5. ローカルでの起動

### バックエンドの起動

```bash
cd /workspaces/Multi-Agent-Custom-Automation-Engine-Solution-Accelerator-For-Fujitsu/src/backend

# 仮想環境の有効化
source venv/bin/activate

# Uvicornでアプリケーション起動
uvicorn app_kernel:app --host 0.0.0.0 --port 8000 --reload
```

バックエンドは `http://localhost:8000` で起動します。

### フロントエンドの起動

別のターミナルで:

```bash
cd /workspaces/Multi-Agent-Custom-Automation-Engine-Solution-Accelerator-For-Fujitsu/src/frontend

# 開発サーバー起動
npm start
```

フロントエンドは `http://localhost:3000` で起動します。

## 6. 動作確認

### ブラウザでアクセス

1. `http://localhost:3000` を開く
2. "POC Customer Success Team"を選択
3. サンプルタスクを実行: "Analyze the satisfaction of Emily Thompson with Contoso."

### グラフ生成のテスト

以下のようなリクエストでCode Interpreterをテストできます:

```
過去12ヶ月の顧客満足度の推移をグラフで表示してください
```

CustomerDataAgentまたはOrderDataAgentが:
1. データを取得
2. Pythonコードでグラフを生成
3. 画像がチャット画面に表示されます

## 7. トラブルシューティング

### 問題: "認証エラー"

**解決策**: Azure CLIでログインしていることを確認
```bash
az login
az account show
```

### 問題: "モデルが見つからない"

**解決策**: `SUPPORTED_MODELS`にデプロイ済みモデル名が含まれているか確認
```bash
# .envファイル
SUPPORTED_MODELS='["gpt-4.1","gpt-4.1-mini","gpt-4o-mini"]'
```

### 問題: "Code Interpreterが動作しない"

**解決策**: 
1. エージェント設定で`coding_tools: true`になっているか確認
2. ReasoningAgentでないことを確認（Reasoningモデルはコード実行不可）
3. Azure AI Foundryでコード実行が有効になっているか確認

### 問題: "Cosmos DBへの接続失敗"

**解決策**: 
```bash
# 接続テスト
az cosmosdb check-name-exists --name <cosmosdb-account-name>

# ファイアウォール設定を確認
# Azureポータル → Cosmos DB → ファイアウォールと仮想ネットワーク → "すべてのネットワーク"を許可
```

### 問題: "グラフが表示されない"

**デバッグ手順**:
1. ブラウザの開発者ツール（F12）→ Consoleタブでエラーを確認
2. バックエンドログで`Extracted X attachments`メッセージを確認
3. エージェントログで`Successfully encoded file`メッセージを確認

## 8. 開発のヒント

### ログレベルの調整

```python
# src/backend/app_kernel.py または設定ファイル
import logging
logging.basicConfig(level=logging.DEBUG)
```

### ホットリロード

- バックエンド: `--reload`フラグで自動リロード
- フロントエンド: `npm start`で自動リロード

### デバッグモード

```bash
# VS Codeのデバッガーを使用
# .vscode/launch.json が設定済み
F5キーでデバッグ開始
```

## 9. 次のステップ

ローカル環境が動作したら:

1. ✅ サンプルタスクをテスト
2. ✅ グラフ生成機能をテスト
3. ✅ カスタムエージェントを追加
4. ✅ 独自のデータソースを統合
5. ✅ プロダクション環境へデプロイ

## サポート

問題が発生した場合:
- ログファイルを確認
- Azure Portalでリソースの状態を確認
- `docs/TroubleShootingSteps.md`を参照

Happy coding! 🚀
