#!/usr/bin/env python3
"""
Azure AI Foundryに存在するエージェントを一覧表示し、
DataAnalystAgentのツール設定を確認するスクリプト
"""
import asyncio
import os
import sys
from pathlib import Path

# .envファイルを読み込む
env_file = Path(__file__).parent.parent / '.azure' / 'macae-fujitsu' / '.env'
if env_file.exists():
    for line in env_file.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith('#') and '=' in line:
            key, value = line.split('=', 1)
            value = value.strip('"').strip("'")
            os.environ[key] = value

# プロジェクトルートをパスに追加
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '../src/backend'))

from azure.ai.projects.aio import AIProjectClient
from azure.identity.aio import DefaultAzureCredential

async def check_agents():
    """Azure AI Foundryのエージェントを確認"""
    
    # 環境変数から接続情報を取得
    connection_string = os.getenv('AZURE_AI_FOUNDRY_CONNECTION_STRING') or os.getenv('AZURE_AI_PROJECT_CONNECTION_STRING')
    
    if not connection_string:
        # 代替方法: 個別の環境変数から構築
        project_name = os.getenv('AZURE_AI_PROJECT_NAME')
        subscription_id = os.getenv('AZURE_SUBSCRIPTION_ID')
        resource_group = os.getenv('AZURE_RESOURCE_GROUP')
        
        if project_name and subscription_id and resource_group:
            connection_string = f"{subscription_id};{resource_group};{project_name}"
            print(f"✅ 環境変数から接続情報を構築しました")
        else:
            print("❌ 必要な環境変数が設定されていません")
            print(f"   AZURE_AI_PROJECT_NAME: {project_name or '(未設定)'}")
            print(f"   AZURE_SUBSCRIPTION_ID: {subscription_id or '(未設定)'}")
            print(f"   AZURE_RESOURCE_GROUP: {resource_group or '(未設定)'}")
            return
    
    credential = DefaultAzureCredential()
    
    # エンドポイントを取得
    endpoint = os.getenv('AZURE_AI_AGENT_ENDPOINT')
    if not endpoint:
        print("❌ AZURE_AI_AGENT_ENDPOINT 環境変数が設定されていません")
        return
    
    try:
        async with AIProjectClient(
            endpoint=endpoint,
            credential=credential
        ) as client:
            print("✅ Azure AI Foundryに接続しました\n")
            print("=" * 80)
            print("既存のエージェント一覧:")
            print("=" * 80)
            
            agent_list = client.agents.list_agents()
            agent_count = 0
            
            async for agent in agent_list:
                agent_count += 1
                print(f"\n📋 エージェント #{agent_count}")
                print(f"   名前: {agent.name}")
                print(f"   ID: {agent.id}")
                print(f"   モデル: {agent.model}")
                print(f"   説明: {agent.description or '(なし)'}")
                
                # ツールの確認
                if hasattr(agent, 'tools') and agent.tools:
                    print(f"   ツール数: {len(agent.tools)}")
                    for i, tool in enumerate(agent.tools, 1):
                        tool_type = getattr(tool, 'type', 'unknown')
                        print(f"      {i}. {tool_type}")
                        
                        # Code Interpreterを特に確認
                        if tool_type == 'code_interpreter':
                            print("         ✅ Code Interpreter が有効です")
                else:
                    print("   ツール: なし")
                
                # DataAnalystAgentの場合は詳細を表示
                if agent.name == "DataAnalystAgent":
                    print("\n   ⚠️  これがDataAnalystAgentです！")
                    print("   詳細情報:")
                    print(f"   - Instructions: {agent.instructions[:200] if agent.instructions else '(なし)'}...")
                    
            print("\n" + "=" * 80)
            print(f"合計: {agent_count} 個のエージェントが見つかりました")
            print("=" * 80)
            
            if agent_count == 0:
                print("\n💡 エージェントが1つも見つかりませんでした。")
                print("   初回実行時に自動的に作成されます。")
            
    except Exception as e:
        print(f"❌ エラーが発生しました: {e}")
        import traceback
        traceback.print_exc()
    finally:
        await credential.close()

if __name__ == "__main__":
    asyncio.run(check_agents())
