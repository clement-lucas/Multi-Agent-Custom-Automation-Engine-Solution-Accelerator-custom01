# Copyright (c) Microsoft. All rights reserved.
""" Orchestration manager to handle the orchestration logic. """

import asyncio
import contextvars
import logging
import os
import uuid
from contextvars import ContextVar
from typing import List, Optional

from azure.identity import DefaultAzureCredential as SyncDefaultAzureCredential
from common.config.app_config import config
from common.models.messages_kernel import TeamConfiguration
from semantic_kernel.agents.orchestration.magentic import MagenticOrchestration
from semantic_kernel.agents.runtime import InProcessRuntime
# Create custom execution settings to fix schema issues
from semantic_kernel.connectors.ai.open_ai import (
    AzureChatCompletion, OpenAIChatPromptExecutionSettings)
from semantic_kernel.contents import (ChatMessageContent,
                                      StreamingChatMessageContent)
from v3.callbacks.response_handlers import (agent_response_callback,
                                            streaming_agent_response_callback)
from v3.config.settings import (config, connection_config, current_user_id,
                                orchestration_config)
from v3.magentic_agents.magentic_agent_factory import MagenticAgentFactory
from v3.models.messages import WebsocketMessageType
from v3.orchestration.human_approval_manager import \
    HumanApprovalMagenticManager

# Context variable to hold the current user ID
current_user_id: ContextVar[Optional[str]] = contextvars.ContextVar("current_user_id", default=None)

class OrchestrationManager:
    """Manager for handling orchestration logic."""

    # Class-scoped logger (always available to classmethods)
    logger = logging.getLogger(f"{__name__}.OrchestrationManager")

    def __init__(self):
        self.user_id: Optional[str] = None
        # Optional alias (helps with autocomplete)
        self.logger = self.__class__.logger

    @classmethod
    async def init_orchestration(cls, agents: List, user_id: str = None)-> MagenticOrchestration:
        """Main function to run the agents."""

        # Custom execution settings that should work with Azure OpenAI
        execution_settings = OpenAIChatPromptExecutionSettings(
            max_tokens=4000,
            temperature=0.1
        )

        credential = SyncDefaultAzureCredential()

        def get_token():
            token = credential.get_token("https://cognitiveservices.azure.com/.default")
            return token.token
        
        # 1. Create a Magentic orchestration with Azure OpenAI
        magentic_orchestration = MagenticOrchestration(
            members=agents,
            manager=HumanApprovalMagenticManager(
                chat_completion_service=AzureChatCompletion(
                    deployment_name=config.AZURE_OPENAI_DEPLOYMENT_NAME,
                    endpoint=config.AZURE_OPENAI_ENDPOINT,
                    ad_token_provider=get_token  # Use token provider function
                ),
                execution_settings=execution_settings
            ),
            agent_response_callback=cls._user_aware_agent_callback(user_id),
            streaming_agent_response_callback=cls._user_aware_streaming_callback(user_id)
        )
        return magentic_orchestration
    
    @staticmethod
    def _user_aware_agent_callback(user_id: str):
        """Factory method that creates a callback with captured user_id"""
        async def callback(message: ChatMessageContent):
            return await agent_response_callback(message, user_id)
        return callback
    
    @staticmethod
    def _user_aware_streaming_callback(user_id: str):
        """Factory method that creates a streaming callback with captured user_id"""
        async def callback(streaming_message: StreamingChatMessageContent, is_final: bool):
            return await streaming_agent_response_callback(streaming_message, is_final, user_id)
        return callback
    
    @classmethod
    async def get_current_or_new_orchestration(cls, user_id: str, team_config: TeamConfiguration, team_switched: bool) -> MagenticOrchestration: # add team_switched: bool parameter
        """get existing orchestration instance."""
        current_orchestration = orchestration_config.get_current_orchestration(user_id)
        if current_orchestration is None or team_switched: # add check for team_switched flag
            if current_orchestration is not None and team_switched:
                for agent in current_orchestration._members:
                    if agent.name != "ProxyAgent":
                        try:
                            await agent.close()
                        except Exception as e:
                            cls.logger.error("Error closing agent: %s", e)
            factory = MagenticAgentFactory()
            agents = await factory.get_agents(team_config_input=team_config)
            orchestration_config.orchestrations[user_id] = await cls.init_orchestration(agents, user_id)
        return orchestration_config.get_current_orchestration(user_id)

    async def run_orchestration(self, user_id, input_task) -> None:
        """ Run the orchestration with user input loop."""
        token = current_user_id.set(user_id)

        job_id = str(uuid.uuid4())
        orchestration_config.approvals[job_id] = None
    
        magentic_orchestration = orchestration_config.get_current_orchestration(user_id)

        if magentic_orchestration is None:
            raise ValueError("Orchestration not initialized for user.")
        
        try:
            if hasattr(magentic_orchestration, '_manager') and hasattr(magentic_orchestration._manager, 'current_user_id'):
                magentic_orchestration._manager.current_user_id = user_id
                self.logger.debug(f"DEBUG: Set user_id on manager = {user_id}")
        except Exception as e:
            self.logger.error(f"Error setting user_id on manager: {e}")
        
        runtime = InProcessRuntime()
        
        # RuntimeメッセージからThread ID情報を収集するためのストレージ
        agent_threads = {}  # agent_name -> thread_id のマッピング
        
        # Runtimeのロガーをカスタマイズしてthread_id情報を収集
        # Runtimeは内部でlogger.infoでメッセージ内容を出力するので、
        # そのログからthread_idを抽出する
        import logging
        import json
        import re
        
        # 実際のログは 'in_process_runtime.events' から出力される
        runtime_logger = logging.getLogger('in_process_runtime.events')
        
        # ログレベルをINFOに設定（デフォルトはWARNING）
        runtime_logger.setLevel(logging.INFO)
        
        class ThreadIdCaptureHandler(logging.Handler):
            def __init__(self, threads_dict, parent_logger):
                super().__init__()
                self.setLevel(logging.INFO)  # INFOレベル以上を受け取る
                self.threads_dict = threads_dict  # 外部のdictを参照
                self.parent_logger = parent_logger
                
            def emit(self, record):
                try:
                    msg = record.getMessage()
                    
                    # MessageEvent.__str__()の出力形式: {"payload": "{...json...}", "sender": "...", ...}
                    # payloadフィールド内がJSON文字列として二重エンコードされている
                    try:
                        event_data = json.loads(msg)
                        if 'payload' in event_data:
                            # payloadをさらにJSONとしてパース
                            payload = json.loads(event_data['payload'])
                            
                            # payload.body.metadata.thread_id と payload.body.name を取得
                            if 'body' in payload:
                                body = payload['body']
                                thread_id = body.get('metadata', {}).get('thread_id')
                                agent_name = body.get('name')
                                
                                if thread_id and agent_name and thread_id.startswith('thread_'):
                                    self.threads_dict[agent_name] = thread_id
                                    self.parent_logger.info(f"📌 Captured thread_id for {agent_name}: {thread_id}")
                    except (json.JSONDecodeError, KeyError, TypeError):
                        # JSON parseに失敗した場合は正規表現フォールバック
                        thread_match = re.search(r'"thread_id"\s*:\s*"([^"]+)"', msg)
                        name_match = re.search(r'"name"\s*:\s*"([^"]+)"', msg)
                        
                        if thread_match and name_match:
                            thread_id = thread_match.group(1)
                            agent_name = name_match.group(1)
                            if thread_id.startswith('thread_'):
                                self.threads_dict[agent_name] = thread_id
                                self.parent_logger.info(f"📌 Captured thread_id for {agent_name}: {thread_id}")
                                
                except Exception as e:
                    # エラーを可視化
                    self.parent_logger.error(f"❌ Error in ThreadIdCaptureHandler: {e}")
                    import traceback
                    self.parent_logger.error(traceback.format_exc())
        
        capture_handler = ThreadIdCaptureHandler(agent_threads, self.logger)
        runtime_logger.addHandler(capture_handler)
        
        runtime.start()
        
        try:
            # file_idsがある場合、最初のエージェント呼び出しでfile_idsを使用できるよう準備
            # (MagenticOrchestration.invokeはfile_idsを直接受け取れないため、
            #  エージェント側でfile_idsを保持しておく)
            if input_task.file_ids:
                self.logger.info(f"📎 User uploaded {len(input_task.file_ids)} file(s)")
                # エージェントがfile_idsを使えるように、orchestrationのメタデータに保存
                if hasattr(magentic_orchestration, '_manager'):
                    magentic_orchestration._manager._file_ids = input_task.file_ids
                    self.logger.debug(f"Stored file_ids in orchestration manager")

            orchestration_result = await magentic_orchestration.invoke(
                task=input_task.description,
                runtime=runtime,
            )

            try:
                self.logger.info("\nAgent responses:")
                value = await orchestration_result.get()
                self.logger.info(f"\nFinal result:\n{value}")
                self.logger.info("=" * 50)

                # 実行されたエージェントから生成されたファイル(画像等)を取得
                attachments = []
                # agent_threadsは上で既に定義・収集済み
                
                try:
                    self.logger.info("🔎 Starting attachment collection process...")
                    self.logger.info(f"� Captured thread_ids for {len(agent_threads)} agents")
                    
                    # まず、MagenticOrchestrationの_membersから各エージェントにアクセス
                    # 各エージェントのチャンネルからthread_idを取得を試みる
                    if hasattr(magentic_orchestration, '_manager') and hasattr(magentic_orchestration._manager, 'chat_history'):
                        chat_history = magentic_orchestration._manager.chat_history
                        self.logger.info(f"📝 Checking chat history for thread IDs ({len(chat_history)} messages)")
                        
                        for idx, msg in enumerate(chat_history):
                            # デバッグ: メッセージの構造を確認
                            self.logger.info(f"🔍 Message {idx}: type={type(msg).__name__}, has_metadata={hasattr(msg, 'metadata')}, has_name={hasattr(msg, 'name')}")
                            if hasattr(msg, 'metadata'):
                                self.logger.info(f"   metadata={msg.metadata}")
                            if hasattr(msg, 'name'):
                                self.logger.info(f"   name={msg.name}")
                            
                            if hasattr(msg, 'metadata') and msg.metadata and 'thread_id' in msg.metadata:
                                thread_id = msg.metadata['thread_id']
                                agent_name = getattr(msg, 'name', None)
                                if agent_name and thread_id:
                                    agent_threads[agent_name] = thread_id
                                    self.logger.info(f"📌 Found thread_id for {agent_name}: {thread_id}")
                    
                    # MagenticOrchestrationの_membersからエージェントにアクセス
                    if hasattr(magentic_orchestration, '_members'):
                        agents = magentic_orchestration._members
                        self.logger.info(f"✅ Found {len(agents)} agents in orchestration (_members)")
                        
                        # まず、agent_threadsの内容をログ出力
                        self.logger.info(f"🔍 agent_threads dictionary: {agent_threads}")
                        
                        # 各エージェントから画像ファイルを抽出
                        for idx, agent_wrapper in enumerate(agents):
                                agent_name = getattr(agent_wrapper, 'name', f'Agent{idx}')
                                agent_type = type(agent_wrapper).__name__
                                self.logger.info(f"📋 Agent {idx}: name='{agent_name}', type={agent_type}")
                                
                                # FoundryAgentTemplateの場合のみ処理（ラッパーにextract_generated_files_from_messageがある）
                                if hasattr(agent_wrapper, 'extract_generated_files_from_message'):
                                    self.logger.info("   - ✅ Agent has extract_generated_files_from_message method")
                                    
                                    # agent_threadsからthread_idを取得
                                    thread_id = agent_threads.get(agent_name)
                                    self.logger.info(f"   - 🔍 Looking for thread_id for agent_name='{agent_name}', found: {thread_id}")
                                    
                                    # agent_threadsに無い場合、_agentオブジェクトから直接取得を試みる
                                    if not thread_id:
                                        inner_agent = getattr(agent_wrapper, '_agent', None)
                                        if inner_agent:
                                            # AzureAIAgentの内部構造を確認
                                            self.logger.info(f"   - 🔍 Checking inner_agent for thread_id...")
                                            
                                            # channel_refというプロパティがある場合がある
                                            if hasattr(inner_agent, 'channel_ref') and inner_agent.channel_ref:
                                                thread_id = inner_agent.channel_ref
                                                self.logger.info(f"   - 📌 Retrieved thread_id from agent.channel_ref: {thread_id}")
                                            # _channelというプロパティの場合
                                            elif hasattr(inner_agent, '_channel') and inner_agent._channel:
                                                thread_id = inner_agent._channel
                                                self.logger.info(f"   - 📌 Retrieved thread_id from agent._channel: {thread_id}")
                                            else:
                                                self.logger.info(f"   - ⚠️ inner_agent attributes: {[attr for attr in dir(inner_agent) if not attr.startswith('__')][:20]}")
                                    
                                    if thread_id:
                                        self.logger.info(f"🔍 Checking agent '{agent_name}' for generated files (thread_id: {thread_id})")
                                        self.logger.info(f"   - 🔍 Has extract method: {hasattr(agent_wrapper, 'extract_generated_files_from_message')}")
                                        
                                        try:
                                            # 内部の_agentからclientを取得
                                            inner_agent = getattr(agent_wrapper, '_agent', None)
                                            if inner_agent and hasattr(inner_agent, 'client'):
                                                # スレッドから最新のメッセージを取得
                                                messages_pager = inner_agent.client.agents.messages.list(thread_id=thread_id)
                                                
                                                # AsyncItemPagedをリストに変換
                                                messages_list = []
                                                async for message in messages_pager:
                                                    messages_list.append(message)
                                                
                                                self.logger.info(f"   - Retrieved {len(messages_list)} messages")
                                                
                                                if messages_list and len(messages_list) > 0:
                                                    # 各メッセージから画像ファイルを抽出
                                                    for message in messages_list:
                                                        message_id = message.id
                                                        # agent_wrapperのメソッドを使用
                                                        files = await agent_wrapper.extract_generated_files_from_message(thread_id, message_id)
                                                        if files:
                                                            attachments.extend(files)
                                                            self.logger.info(f"✅ Found {len(files)} generated files from agent '{agent_name}'")
                                            else:
                                                self.logger.info("   - ⚠️ Inner agent has no client")
                                        except Exception as agent_ex:
                                            self.logger.error(f"❌ Error extracting files from agent '{agent_name}': {agent_ex}", exc_info=True)
                                    else:
                                        self.logger.info(f"   - ⚠️ No thread_id found in chat history for {agent_name}")
                                else:
                                    self.logger.info("   - Skipping agent (no extract method)")
                    else:
                        self.logger.warning("⚠️ MagenticOrchestration does not have '_members' attribute")
                    
                    if attachments:
                        self.logger.info(f"📎 Total attachments found: {len(attachments)}")
                    else:
                        self.logger.info("ℹ️ No attachments found in agent outputs")
                        
                except Exception as attach_ex:
                    self.logger.error(f"Error collecting attachments: {attach_ex}", exc_info=True)

                # Send final result via WebSocket (with attachments if any)
                # Use AGENT_MESSAGE type with Group Chat Manager as the agent
                final_message = {
                    "type": WebsocketMessageType.AGENT_MESSAGE,
                    "data": {
                        "agent_name": "Group Chat Manager",
                        "content": str(value),
                        "timestamp": asyncio.get_event_loop().time()
                    }
                }
                
                # 添付ファイルがある場合は追加
                if attachments:
                    final_message["data"]["attachments"] = attachments
                    self.logger.info(f"📎 Adding {len(attachments)} attachments to final message")
                
                # Debug: Log the actual message structure being sent
                self.logger.info(f"🔍 Final message structure: type={final_message.get('type')}, data_keys={list(final_message.get('data', {}).keys())}")
                self.logger.info(f"🔍 Data.agent_name={final_message.get('data', {}).get('agent_name')}, data.attachments_count={len(final_message.get('data', {}).get('attachments', []))}")
                
                # send_status_update_asyncは自動的にtype/dataでラップするので、dataの中身だけを渡す
                await connection_config.send_status_update_async(final_message["data"], user_id, message_type=WebsocketMessageType.AGENT_MESSAGE)
                self.logger.info(f"Final result sent via WebSocket to user {user_id} (with {len(attachments)} attachments)")
                
                # 処理完了メッセージを送信してフロントエンドの「処理中」表示を解除
                await connection_config.send_status_update_async(
                    {"status": "completed", "content": "Plan execution completed successfully"},
                    user_id,
                    message_type=WebsocketMessageType.FINAL_RESULT_MESSAGE
                )
                self.logger.info(f"✅ FINAL_RESULT_MESSAGE sent to user {user_id}")
            except Exception as e:
                self.logger.info(f"Error: {e}")
                self.logger.info(f"Error type: {type(e).__name__}")
                if hasattr(e, '__dict__'):
                    self.logger.info(f"Error attributes: {e.__dict__}")
                self.logger.info("=" * 50)

        except Exception as e:
            self.logger.error(f"Unexpected error: {e}")
        finally:
            # Runtimeロガーのハンドラーをクリーンアップ
            if 'capture_handler' in locals() and 'runtime_logger' in locals():
                runtime_logger.removeHandler(capture_handler)
                runtime_logger.setLevel(logging.WARNING)  # 元のレベルに戻す
            
            await runtime.stop_when_idle()
            current_user_id.reset(token)

