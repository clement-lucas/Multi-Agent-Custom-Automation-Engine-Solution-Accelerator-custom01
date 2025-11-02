#!/bin/bash
# Azure接続テストスクリプト

set -e

echo "🔍 Azure環境接続テスト"
echo "=================================================================="
echo ""

# カラー定義
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

# .envファイルの読み込み
SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
ENV_FILE="$PROJECT_ROOT/src/backend/.env"

if [ ! -f "$ENV_FILE" ]; then
    echo -e "${RED}❌ .env ファイルが見つかりません: $ENV_FILE${NC}"
    echo "まず scripts/setup_local.sh を実行してください"
    exit 1
fi

# 環境変数を読み込む
export $(grep -v '^#' "$ENV_FILE" | xargs)

# テスト1: Azureログイン確認
echo "テスト1: Azureログイン"
echo "--------------------------------"
if az account show &> /dev/null; then
    ACCOUNT_NAME=$(az account show --query name -o tsv)
    SUBSCRIPTION_ID=$(az account show --query id -o tsv)
    echo -e "${GREEN}✅ ログイン済み${NC}"
    echo "   アカウント: $ACCOUNT_NAME"
    echo "   サブスクリプション: $SUBSCRIPTION_ID"
else
    echo -e "${RED}❌ Azureにログインしていません${NC}"
    echo "az login を実行してください"
    exit 1
fi
echo ""

# テスト2: Cosmos DB接続
echo "テスト2: Cosmos DB接続"
echo "--------------------------------"
if [ -z "$COSMOSDB_ENDPOINT" ]; then
    echo -e "${RED}❌ COSMOSDB_ENDPOINT が設定されていません${NC}"
else
    echo "エンドポイント: $COSMOSDB_ENDPOINT"
    
    # Cosmos DBアカウント名を抽出
    COSMOSDB_ACCOUNT=$(echo "$COSMOSDB_ENDPOINT" | sed -E 's|https://([^.]+)\..*|\1|')
    
    if az cosmosdb show --name "$COSMOSDB_ACCOUNT" --resource-group "$AZURE_AI_RESOURCE_GROUP" &> /dev/null; then
        echo -e "${GREEN}✅ Cosmos DB接続確認成功${NC}"
    else
        echo -e "${YELLOW}⚠️  Cosmos DBへの接続を確認できませんでした${NC}"
        echo "リソースグループ名とアカウント名を確認してください"
    fi
fi
echo ""

# テスト3: Azure OpenAI接続
echo "テスト3: Azure OpenAI接続"
echo "--------------------------------"
if [ -z "$AZURE_OPENAI_ENDPOINT" ]; then
    echo -e "${RED}❌ AZURE_OPENAI_ENDPOINT が設定されていません${NC}"
else
    echo "エンドポイント: $AZURE_OPENAI_ENDPOINT"
    echo -e "${GREEN}✅ Azure OpenAI エンドポイント設定済み${NC}"
    
    # デプロイ済みモデルの確認
    echo "設定済みモデル:"
    echo "  - AZURE_OPENAI_DEPLOYMENT_NAME: $AZURE_OPENAI_DEPLOYMENT_NAME"
    echo "  - SUPPORTED_MODELS: $SUPPORTED_MODELS"
fi
echo ""

# テスト4: Azure AI Project接続
echo "テスト4: Azure AI Project接続"
echo "--------------------------------"
if [ -z "$AZURE_AI_PROJECT_ENDPOINT" ]; then
    echo -e "${RED}❌ AZURE_AI_PROJECT_ENDPOINT が設定されていません${NC}"
else
    echo "エンドポイト: $AZURE_AI_PROJECT_ENDPOINT"
    echo "プロジェクト名: $AZURE_AI_PROJECT_NAME"
    echo "リソースグループ: $AZURE_AI_RESOURCE_GROUP"
    echo -e "${GREEN}✅ Azure AI Project設定済み${NC}"
fi
echo ""

# テスト5: Azure AI Search接続
echo "テスト5: Azure AI Search接続"
echo "--------------------------------"
if [ -z "$AZURE_AI_SEARCH_ENDPOINT" ]; then
    echo -e "${YELLOW}⚠️  AZURE_AI_SEARCH_ENDPOINT が設定されていません (オプション)${NC}"
else
    echo "エンドポイント: $AZURE_AI_SEARCH_ENDPOINT"
    echo "インデックス名: $AZURE_AI_SEARCH_INDEX_NAME"
    echo "接続名: $AZURE_AI_SEARCH_CONNECTION_NAME"
    echo -e "${GREEN}✅ Azure AI Search設定済み${NC}"
fi
echo ""

# サマリー
echo "=================================================================="
echo "📊 テスト結果サマリー"
echo "=================================================================="
echo ""

required_ok=true

# 必須項目のチェック
if [ -z "$COSMOSDB_ENDPOINT" ]; then
    echo -e "${RED}❌ COSMOSDB_ENDPOINT${NC} - 必須"
    required_ok=false
else
    echo -e "${GREEN}✅ COSMOSDB_ENDPOINT${NC}"
fi

if [ -z "$AZURE_OPENAI_ENDPOINT" ]; then
    echo -e "${RED}❌ AZURE_OPENAI_ENDPOINT${NC} - 必須"
    required_ok=false
else
    echo -e "${GREEN}✅ AZURE_OPENAI_ENDPOINT${NC}"
fi

if [ -z "$AZURE_AI_PROJECT_ENDPOINT" ]; then
    echo -e "${RED}❌ AZURE_AI_PROJECT_ENDPOINT${NC} - 必須"
    required_ok=false
else
    echo -e "${GREEN}✅ AZURE_AI_PROJECT_ENDPOINT${NC}"
fi

if [ -z "$AZURE_AI_SUBSCRIPTION_ID" ]; then
    echo -e "${RED}❌ AZURE_AI_SUBSCRIPTION_ID${NC} - 必須"
    required_ok=false
else
    echo -e "${GREEN}✅ AZURE_AI_SUBSCRIPTION_ID${NC}"
fi

echo ""

if [ "$required_ok" = true ]; then
    echo -e "${GREEN}🎉 すべての必須設定が完了しています!${NC}"
    echo ""
    echo "次のステップ:"
    echo "1. バックエンドを起動: cd src/backend && uvicorn app_kernel:app --reload"
    echo "2. フロントエンドを起動: cd src/frontend && npm start"
    echo "3. ブラウザで http://localhost:3000 にアクセス"
else
    echo -e "${RED}⚠️  一部の必須設定が不足しています${NC}"
    echo ""
    echo "docs/LOCAL_SETUP_GUIDE.md を参照して設定を完了してください"
    exit 1
fi
