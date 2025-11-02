"""
Enhanced response callbacks for employee onboarding agent system.
Provides detailed monitoring and response handling for different agent types.
"""
import asyncio
import logging
import time
from typing import Dict, Any

from semantic_kernel.contents import (ChatMessageContent,
                                      StreamingChatMessageContent)
from v3.config.settings import connection_config
from v3.models.messages import (AgentMessage, AgentMessageStreaming,
                                AgentToolCall, AgentToolMessage, WebsocketMessageType)

# グローバルな辞書でエージェント名からエージェントインスタンスへのマッピングを保存
_agent_registry: Dict[str, Any] = {}


def register_agent(agent_name: str, agent: Any) -> None:
    """エージェントをレジストリに登録"""
    _agent_registry[agent_name] = agent
    logging.info(f"Registered agent: {agent_name}")


def unregister_agent(agent_name: str):
    """Unregister an agent from the callback registry."""
    if agent_name in _agent_registry:
        del _agent_registry[agent_name]
        logging.debug(f"Unregistered agent: {agent_name}")


def get_agent_by_name(agent_name: str) -> Any:
    """Get an agent from the registry by name."""
    return _agent_registry.get(agent_name)


async def extract_attachments_from_agent(agent: Any, thread_id: str, message_id: str) -> list:
    """
    Extract attachments from an agent's message.
    
    Args:
        agent: The agent instance (e.g., FoundryAgent)
        thread_id: The thread ID
        message_id: The message ID
        
    Returns:
        List of attachment dictionaries with file_id, content_base64, filename, content_type
    """
    try:
        # FoundryAgentの場合、extract_generated_files_from_messageメソッドを使用
        if hasattr(agent, 'extract_generated_files_from_message'):
            attachments = await agent.extract_generated_files_from_message(thread_id, message_id)
            return attachments or []
        else:
            logging.debug(f"Agent {type(agent).__name__} does not support attachment extraction")
            return []
    except Exception as e:
        logging.error(f"Failed to extract attachments: {e}")
        return []


async def agent_response_callback(message: ChatMessageContent, user_id: str = None, agent=None, thread_id: str = None) -> None:
    """Observer function to print detailed information about streaming messages."""
    # Get agent name to determine handling
    agent_name = message.name or "Unknown Agent"
    role = getattr(message, 'role', 'unknown')

    # Send to WebSocket
    if user_id:
        try:
            if message.items and message.items[0].content_type == 'function_call':
                final_message = AgentToolMessage(agent_name=agent_name) 
                for item in message.items:
                    if item.content_type == 'function_call':
                        tool_call = AgentToolCall(tool_name=item.name or "unknown_tool", arguments=item.arguments or {})
                        final_message.tool_calls.append(tool_call)

                asyncio.create_task(connection_config.send_status_update_async(final_message, user_id, message_type=WebsocketMessageType.AGENT_TOOL_MESSAGE))
                logging.info(f"Function call: {final_message}")
            elif message.items and message.items[0].content_type == 'function_result':
                # skip returning these results for now - agent will return in a later message
                pass
            else:
                final_message = AgentMessage(agent_name=agent_name, timestamp=time.time() or "", content=message.content or "")
                
                # まずSemantic Kernelのメッセージ自体に画像情報があるか確認
                logging.debug(f"[ATTACHMENT DEBUG] Message type: {type(message).__name__}")
                logging.debug(f"[ATTACHMENT DEBUG] Message has items: {hasattr(message, 'items')}")
                if hasattr(message, 'items') and message.items:
                    logging.debug(f"[ATTACHMENT DEBUG] Number of items: {len(message.items)}")
                    for idx, item in enumerate(message.items):
                        logging.debug(f"[ATTACHMENT DEBUG] Item {idx} type: {type(item).__name__}, content_type: {getattr(item, 'content_type', 'N/A')}")
                
                # Code Interpreterが生成した画像ファイルを抽出
                # エージェントをレジストリから取得
                msg_agent = agent or get_agent_by_name(agent_name)
                logging.debug(f"[ATTACHMENT DEBUG] Agent for {agent_name}: {type(msg_agent).__name__ if msg_agent else 'None'}")
                
                if msg_agent:
                    try:
                        # FoundryAgentからthread_idを取得
                        msg_thread_id = None
                        if hasattr(msg_agent, '_thread') and msg_agent._thread:
                            msg_thread_id = getattr(msg_agent._thread, 'id', None)
                            logging.debug(f"[ATTACHMENT DEBUG] Got thread_id from _thread: {msg_thread_id}")
                        elif hasattr(msg_agent, 'thread_id'):
                            msg_thread_id = msg_agent.thread_id
                            logging.debug(f"[ATTACHMENT DEBUG] Got thread_id from thread_id attribute: {msg_thread_id}")
                        
                        if msg_thread_id:
                            # スレッドから最新のメッセージを取得して添付ファイルをチェック
                            # FoundryAgentの場合のみ実行
                            if hasattr(msg_agent, 'extract_generated_files_from_message'):
                                logging.debug(f"[ATTACHMENT DEBUG] Agent has extract_generated_files_from_message method")
                                # Azure AI Foundry APIからメッセージリストを取得
                                if hasattr(msg_agent, 'client'):
                                    logging.debug(f"[ATTACHMENT DEBUG] Agent has client, fetching messages...")
                                    try:
                                        messages = await msg_agent.client.agents.messages.list(thread_id=msg_thread_id, limit=1)
                                        logging.debug(f"[ATTACHMENT DEBUG] Fetched {len(messages.data) if messages else 0} messages")
                                        if messages and len(messages.data) > 0:
                                            latest_message = messages.data[0]
                                            latest_message_id = latest_message.id
                                            logging.debug(f"[ATTACHMENT DEBUG] Latest message ID: {latest_message_id}")
                                            
                                            attachments = await extract_attachments_from_agent(msg_agent, msg_thread_id, latest_message_id)
                                            logging.debug(f"[ATTACHMENT DEBUG] Extracted {len(attachments) if attachments else 0} attachments")
                                            if attachments:
                                                final_message.attachments = attachments
                                                logging.info(f"✅ Added {len(attachments)} attachments to message from {agent_name}")
                                    except Exception as msg_ex:
                                        logging.error(f"[ATTACHMENT DEBUG] Could not fetch latest message for attachments: {msg_ex}")
                                else:
                                    logging.debug(f"[ATTACHMENT DEBUG] Agent has no client attribute")
                            else:
                                logging.debug(f"[ATTACHMENT DEBUG] Agent does not have extract_generated_files_from_message method")
                        else:
                            logging.debug(f"[ATTACHMENT DEBUG] No thread_id available for agent {agent_name}")
                    except Exception as att_ex:
                        logging.error(f"[ATTACHMENT DEBUG] Failed to extract attachments: {att_ex}", exc_info=True)
                
                asyncio.create_task(connection_config.send_status_update_async(final_message, user_id, message_type=WebsocketMessageType.AGENT_MESSAGE))
                logging.info(f"{role.capitalize()} message: {final_message}")
        except Exception as e:
            logging.error(f"Response_callback: Error sending WebSocket message: {e}")
    
async def streaming_agent_response_callback(streaming_message: StreamingChatMessageContent, is_final: bool, user_id: str = None) -> None:
    """Simple streaming callback to show real-time agent responses."""
    # process only content messages
    if hasattr(streaming_message, 'content') and streaming_message.content:
        if user_id:
            try:
                message = AgentMessageStreaming(agent_name=streaming_message.name or "Unknown Agent", content=streaming_message.content, is_final=is_final)
                await connection_config.send_status_update_async(message, user_id, message_type=WebsocketMessageType.AGENT_MESSAGE_STREAMING)
            except Exception as e:
                logging.error(f"Response_callback: Error sending streaming WebSocket message: {e}")