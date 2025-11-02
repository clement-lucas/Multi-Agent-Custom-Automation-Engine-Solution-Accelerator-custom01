#!/bin/bash
# ローカル開発環境クイックセットアップスクリプト

set -e

echo "🚀 Multi-Agent Custom Automation Engine - ローカル開発環境セットアップ"
echo "=================================================================="
echo ""

# カラー定義
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# 現在のディレクトリを取得
SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"

# 環境変数のチェック関数
check_env_var() {
    local var_name=$1
    if [ -z "${!var_name}" ]; then
        echo -e "${RED}❌ $var_name が設定されていません${NC}"
        return 1
    else
        echo -e "${GREEN}✅ $var_name が設定されています${NC}"
        return 0
    fi
}

# 必須コマンドのチェック
echo "📋 ステップ1: 必須コマンドの確認"
echo "--------------------------------"

commands=("python3" "node" "npm" "az")
missing_commands=()

for cmd in "${commands[@]}"; do
    if command -v $cmd &> /dev/null; then
        version=$($cmd --version 2>&1 | head -n 1)
        echo -e "${GREEN}✅ $cmd: $version${NC}"
    else
        echo -e "${RED}❌ $cmd がインストールされていません${NC}"
        missing_commands+=($cmd)
    fi
done

if [ ${#missing_commands[@]} -ne 0 ]; then
    echo -e "${RED}エラー: 以下のコマンドをインストールしてください: ${missing_commands[*]}${NC}"
    exit 1
fi

echo ""

# Azureログインチェック
echo "🔐 ステップ2: Azure認証の確認"
echo "--------------------------------"

if az account show &> /dev/null; then
    ACCOUNT_NAME=$(az account show --query name -o tsv)
    SUBSCRIPTION_ID=$(az account show --query id -o tsv)
    echo -e "${GREEN}✅ Azureにログイン済み${NC}"
    echo "   アカウント: $ACCOUNT_NAME"
    echo "   サブスクリプションID: $SUBSCRIPTION_ID"
else
    echo -e "${YELLOW}⚠️  Azureにログインしていません${NC}"
    echo "az login を実行してください"
    read -p "今すぐログインしますか? (y/n) " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        az login
    else
        echo -e "${RED}Azureログインが必要です。セットアップを中止します。${NC}"
        exit 1
    fi
fi

echo ""

# バックエンド .env ファイルのチェック
echo "⚙️  ステップ3: バックエンド環境設定"
echo "--------------------------------"

BACKEND_ENV="$PROJECT_ROOT/src/backend/.env"

if [ -f "$BACKEND_ENV" ]; then
    echo -e "${GREEN}✅ .env ファイルが存在します: $BACKEND_ENV${NC}"
    
    # .envファイルを読み込む
    export $(grep -v '^#' "$BACKEND_ENV" | xargs)
    
    echo "環境変数の検証中..."
    
    required_vars=(
        "AZURE_OPENAI_ENDPOINT"
        "AZURE_AI_PROJECT_ENDPOINT"
        "COSMOSDB_ENDPOINT"
    )
    
    all_set=true
    for var in "${required_vars[@]}"; do
        if ! check_env_var "$var"; then
            all_set=false
        fi
    done
    
    if [ "$all_set" = false ]; then
        echo -e "${YELLOW}⚠️  一部の必須環境変数が設定されていません${NC}"
        echo "docs/LOCAL_SETUP_GUIDE.md を参照して設定してください"
    fi
else
    echo -e "${YELLOW}⚠️  .env ファイルが見つかりません${NC}"
    read -p ".env.sample からコピーして作成しますか? (y/n) " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        cp "$PROJECT_ROOT/src/backend/.env.sample" "$BACKEND_ENV"
        echo -e "${GREEN}✅ .env ファイルを作成しました${NC}"
        echo -e "${YELLOW}⚠️  $BACKEND_ENV を編集して、Azure環境の情報を設定してください${NC}"
        echo ""
        echo "必須の環境変数:"
        echo "  - AZURE_OPENAI_ENDPOINT"
        echo "  - AZURE_AI_PROJECT_ENDPOINT"
        echo "  - COSMOSDB_ENDPOINT"
        echo "  - AZURE_AI_SUBSCRIPTION_ID"
        echo "  - AZURE_AI_RESOURCE_GROUP"
        echo "  - AZURE_AI_PROJECT_NAME"
        echo ""
        echo "詳細は docs/LOCAL_SETUP_GUIDE.md を参照してください"
        exit 1
    else
        echo -e "${RED}.env ファイルが必要です。セットアップを中止します。${NC}"
        exit 1
    fi
fi

echo ""

# Python仮想環境のセットアップ
echo "🐍 ステップ4: Python環境のセットアップ"
echo "--------------------------------"

BACKEND_DIR="$PROJECT_ROOT/src/backend"
VENV_DIR="$BACKEND_DIR/venv"

cd "$BACKEND_DIR"

if [ -d "$VENV_DIR" ]; then
    echo -e "${GREEN}✅ 仮想環境が既に存在します${NC}"
else
    echo "仮想環境を作成中..."
    python3 -m venv venv
    echo -e "${GREEN}✅ 仮想環境を作成しました${NC}"
fi

echo "仮想環境を有効化中..."
source venv/bin/activate

echo "依存関係をインストール中..."
pip install --upgrade pip > /dev/null 2>&1
pip install -r requirements.txt

echo -e "${GREEN}✅ Python依存関係のインストール完了${NC}"

echo ""

# フロントエンド環境のセットアップ
echo "⚛️  ステップ5: フロントエンド環境のセットアップ"
echo "--------------------------------"

FRONTEND_DIR="$PROJECT_ROOT/src/frontend"
FRONTEND_ENV="$FRONTEND_DIR/.env"

cd "$FRONTEND_DIR"

if [ -f "$FRONTEND_ENV" ]; then
    echo -e "${GREEN}✅ フロントエンド .env ファイルが存在します${NC}"
else
    echo ".env ファイルを作成中..."
    echo "REACT_APP_BACKEND_URL=http://localhost:8000" > "$FRONTEND_ENV"
    echo -e "${GREEN}✅ .env ファイルを作成しました${NC}"
fi

if [ -d "node_modules" ]; then
    echo -e "${GREEN}✅ node_modules が既に存在します${NC}"
else
    echo "npm依存関係をインストール中..."
    npm install
    echo -e "${GREEN}✅ npm依存関係のインストール完了${NC}"
fi

echo ""

# セットアップ完了
echo "=================================================================="
echo -e "${GREEN}✅ セットアップ完了!${NC}"
echo "=================================================================="
echo ""
echo "🚀 アプリケーションの起動方法:"
echo ""
echo "【ターミナル1】バックエンドの起動:"
echo "  cd $BACKEND_DIR"
echo "  source venv/bin/activate"
echo "  uvicorn app_kernel:app --host 0.0.0.0 --port 8000 --reload"
echo ""
echo "【ターミナル2】フロントエンドの起動:"
echo "  cd $FRONTEND_DIR"
echo "  npm start"
echo ""
echo "アプリケーションURL:"
echo "  - フロントエンド: http://localhost:3000"
echo "  - バックエンドAPI: http://localhost:8000"
echo "  - API ドキュメント: http://localhost:8000/docs"
echo ""
echo "📚 詳細なドキュメント:"
echo "  docs/LOCAL_SETUP_GUIDE.md"
echo ""
echo "Happy coding! 🎉"
