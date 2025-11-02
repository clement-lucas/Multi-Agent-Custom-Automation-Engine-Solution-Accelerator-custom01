#!/bin/bash
# azdデプロイ環境からローカル開発環境をセットアップ

set -e

# カラー定義
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

echo -e "${BLUE}🚀 azdデプロイ環境からローカル開発環境をセットアップ${NC}"
echo "=================================================================="
echo ""

# ディレクトリ設定
SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
AZD_ENV_FILE="$PROJECT_ROOT/.azure/macae-fujitsu/.env"
BACKEND_ENV_FILE="$PROJECT_ROOT/src/backend/.env"
FRONTEND_ENV_FILE="$PROJECT_ROOT/src/frontend/.env"

# azdの.envファイル確認
if [ ! -f "$AZD_ENV_FILE" ]; then
    echo -e "${RED}❌ azdの.envファイルが見つかりません: $AZD_ENV_FILE${NC}"
    echo "先に azd up を実行してデプロイを完了してください"
    exit 1
fi

echo -e "${GREEN}✅ azdの.envファイルを検出しました${NC}"
echo ""

# .envファイルから環境変数を読み込む
echo -e "${BLUE}📖 Azure環境情報を読み込み中...${NC}"
source "$AZD_ENV_FILE"

echo "  サブスクリプション: $AZURE_SUBSCRIPTION_ID"
echo "  リソースグループ: $AZURE_RESOURCE_GROUP"
echo "  プロジェクト名: $AZURE_AI_PROJECT_NAME"
echo "  リージョン: $AZURE_LOCATION"
echo ""

# バックエンド.envファイルの作成
echo -e "${BLUE}📝 バックエンド.envファイルを作成中...${NC}"

cat > "$BACKEND_ENV_FILE" << EOF
# Azure AI Foundry Configuration
AZURE_AI_PROJECT_ENDPOINT=$AZURE_AI_AGENT_ENDPOINT
AZURE_AI_SUBSCRIPTION_ID=$AZURE_SUBSCRIPTION_ID
AZURE_AI_RESOURCE_GROUP=$AZURE_RESOURCE_GROUP
AZURE_AI_PROJECT_NAME=$AZURE_AI_PROJECT_NAME
AZURE_CLIENT_ID=$AZURE_CLIENT_ID
AZURE_TENANT_ID=$AZURE_TENANT_ID

# Azure OpenAI Configuration
AZURE_OPENAI_ENDPOINT=$AZURE_OPENAI_ENDPOINT
AZURE_OPENAI_DEPLOYMENT_NAME=$AZURE_OPENAI_DEPLOYMENT_NAME
AZURE_OPENAI_API_VERSION=$AZURE_OPENAI_API_VERSION
AZURE_OPENAI_MODEL_NAME=$AZURE_OPENAI_MODEL_NAME
SUPPORTED_MODELS=$SUPPORTED_MODELS

# Azure Cosmos DB Configuration
COSMOSDB_ENDPOINT=$COSMOSDB_ENDPOINT
COSMOSDB_DATABASE=$COSMOSDB_DATABASE
COSMOSDB_CONTAINER=$COSMOSDB_CONTAINER

# Azure AI Search Configuration
AZURE_AI_SEARCH_ENDPOINT=$AZURE_SEARCH_ENDPOINT
AZURE_AI_SEARCH_INDEX_NAME=$AZURE_AI_SEARCH_INDEX_NAME
AZURE_AI_SEARCH_CONNECTION_NAME=$AZURE_AI_SEARCH_CONNECTION_NAME
AZURE_AI_SEARCH_NAME=$AZURE_SEARCH_NAME

# Azure Storage Configuration
AZURE_STORAGE_ACCOUNT_NAME=$AZURE_STORAGE_ACCOUNT_NAME
AZURE_STORAGE_BLOB_URL=$AZURE_STORAGE_BLOB_URL
AZURE_STORAGE_CONTAINER_NAME=$AZURE_STORAGE_CONTAINER_NAME

# Application Configuration
APP_ENV=Development
LOG_LEVEL=INFO
CORS_ORIGINS=["http://localhost:3000"]

# MCP Server Configuration (Optional)
MCP_SERVER_NAME=$MCP_SERVER_NAME
MCP_SERVER_DESCRIPTION=$MCP_SERVER_DESCRIPTION

# Reasoning Model Configuration
REASONING_MODEL_NAME=$REASONING_MODEL_NAME
EOF

echo -e "${GREEN}✅ バックエンド.envファイルを作成しました: $BACKEND_ENV_FILE${NC}"
echo ""

# フロントエンド.envファイルの作成
echo -e "${BLUE}📝 フロントエンド.envファイルを作成中...${NC}"

cat > "$FRONTEND_ENV_FILE" << EOF
# Backend API Configuration
REACT_APP_BACKEND_URL=http://localhost:8000

# Azure Configuration
REACT_APP_AZURE_TENANT_ID=$AZURE_TENANT_ID
REACT_APP_AZURE_CLIENT_ID=$AZURE_CLIENT_ID

# Application Configuration
REACT_APP_ENV=Development
EOF

echo -e "${GREEN}✅ フロントエンド.envファイルを作成しました: $FRONTEND_ENV_FILE${NC}"
echo ""

# Python環境のセットアップ
echo -e "${BLUE}🐍 Python環境をセットアップ中...${NC}"

cd "$PROJECT_ROOT/src/backend"

if [ ! -d "venv" ]; then
    echo "Python仮想環境を作成中..."
    python3 -m venv venv
    echo -e "${GREEN}✅ 仮想環境を作成しました${NC}"
else
    echo -e "${YELLOW}⚠️  仮想環境は既に存在します${NC}"
fi

echo "Pythonパッケージをインストール中..."
source venv/bin/activate
pip install --upgrade pip > /dev/null 2>&1
pip install -r requirements.txt
echo -e "${GREEN}✅ Pythonパッケージをインストールしました${NC}"
echo ""

# Node.js環境のセットアップ
echo -e "${BLUE}📦 Node.js環境をセットアップ中...${NC}"

cd "$PROJECT_ROOT/src/frontend"

if [ ! -d "node_modules" ]; then
    echo "npmパッケージをインストール中..."
    npm install
    echo -e "${GREEN}✅ npmパッケージをインストールしました${NC}"
else
    echo -e "${YELLOW}⚠️  node_modulesは既に存在します${NC}"
    echo "最新の依存関係をインストールするには 'npm install' を実行してください"
fi
echo ""

# 環境情報のサマリー
echo "=================================================================="
echo -e "${GREEN}✅ セットアップ完了!${NC}"
echo "=================================================================="
echo ""
echo -e "${BLUE}📊 環境情報:${NC}"
echo "  🔹 Azure OpenAI: $AZURE_OPENAI_ENDPOINT"
echo "  🔹 デプロイ済みモデル: $SUPPORTED_MODELS"
echo "  🔹 AI Project: $AZURE_AI_PROJECT_NAME"
echo "  🔹 Cosmos DB: $COSMOSDB_ENDPOINT"
echo "  🔹 Azure AI Search: $AZURE_SEARCH_ENDPOINT"
echo ""
echo -e "${BLUE}🚀 起動手順:${NC}"
echo ""
echo "1. バックエンドを起動 (ターミナル1):"
echo "   cd src/backend"
echo "   source venv/bin/activate"
echo "   uvicorn app_kernel:app --host 0.0.0.0 --port 8000 --reload"
echo ""
echo "2. フロントエンドを起動 (ターミナル2):"
echo "   cd src/frontend"
echo "   npm start"
echo ""
echo "3. ブラウザでアクセス:"
echo "   http://localhost:3000"
echo ""
echo -e "${BLUE}💡 テストの推奨:${NC}"
echo "   「過去12ヶ月の顧客満足度の推移をグラフで表示してください」"
echo "   とリクエストして、グラフ生成・表示機能をテストできます"
echo ""
echo "=================================================================="
