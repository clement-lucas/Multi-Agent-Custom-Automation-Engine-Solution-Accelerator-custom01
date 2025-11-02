# Copyright (c) Microsoft. All rights reserved.
""" Proxy agent that prompts for human clarification."""

import asyncio
import logging
import uuid
from collections.abc import AsyncIterable
from typing import AsyncIterator, Optional

from pydantic import Field
from semantic_kernel.agents import (  # pylint: disable=no-name-in-module
    AgentResponseItem, AgentThread)
from semantic_kernel.agents.agent import Agent
from semantic_kernel.contents import (AuthorRole, ChatMessageContent,
                                      StreamingChatMessageContent)
from semantic_kernel.contents.chat_history import ChatHistory
from semantic_kernel.contents.history_reducer.chat_history_reducer import \
    ChatHistoryReducer
from semantic_kernel.exceptions.agent_exceptions import \
    AgentThreadOperationException
from typing_extensions import override
from v3.callbacks.response_handlers import (agent_response_callback,
                                            streaming_agent_response_callback)
from v3.config.settings import (connection_config, current_user_id,
                                orchestration_config)
from v3.models.messages import (UserClarificationRequest,
                                UserClarificationResponse, WebsocketMessageType)

logger = logging.getLogger(__name__)


class DummyAgentThread(AgentThread):
    """Dummy thread implementation for proxy agent."""
    
    def __init__(self, chat_history: ChatHistory | None = None, thread_id: str | None = None):
        super().__init__()
        self._chat_history = chat_history if chat_history is not None else ChatHistory()
        self._id: str = thread_id or f"thread_{uuid.uuid4().hex}"
        self._is_deleted = False
        self.logger = logging.getLogger(__name__)
        
    @override
    async def _create(self) -> str:
        """Starts the thread and returns its ID."""
        return self._id
        
    @override
    async def _delete(self) -> None:
        """Ends the current thread."""
        self._chat_history.clear()

    @override
    async def _on_new_message(self, new_message: str | ChatMessageContent) -> None:
        """Called when a new message has been contributed to the chat."""
        if isinstance(new_message, str):
            new_message = ChatMessageContent(role=AuthorRole.USER, content=new_message)

        if (
            not new_message.metadata
            or "thread_id" not in new_message.metadata
            or new_message.metadata["thread_id"] != self._id
        ):
            self._chat_history.add_message(new_message)

    async def get_messages(self) -> AsyncIterable[ChatMessageContent]:
        """Retrieve the current chat history.

        Returns:
            An async iterable of ChatMessageContent.
        """
        if self._is_deleted:
            raise AgentThreadOperationException("Cannot retrieve chat history, since the thread has been deleted.")
        if self._id is None:
            await self.create()
        for message in self._chat_history.messages:
            yield message

    async def reduce(self) -> ChatHistory | None:
        """Reduce the chat history to a smaller size."""
        if self._id is None:
            raise AgentThreadOperationException("Cannot reduce chat history, since the thread is not currently active.")
        if not isinstance(self._chat_history, ChatHistoryReducer):
            return None
        return await self._chat_history.reduce()


class ProxyAgentResponseItem:
    """Response item wrapper for proxy agent responses."""
    
    def __init__(self, message: ChatMessageContent, thread: AgentThread):
        self.message = message
        self.thread = thread
        self.logger = logging.getLogger(__name__)

class ProxyAgent(Agent):
    """Simple proxy agent that prompts for human clarification."""

    # Declare as Pydantic field
    user_id: Optional[str] = Field(default=None, description="User ID for WebSocket messaging")
    
    def __init__(self, user_id: str = None, **kwargs):
        # Get user_id from parameter or context, fallback to empty string
        effective_user_id = user_id or current_user_id.get() or ""
        super().__init__(
            name="ProxyAgent",
            description="Call this agent when you need to clarify requests by asking the human user for more information. Ask it for more details about any unclear requirements, missing information, or if you need the user to elaborate on any aspect of the task.",
            user_id=effective_user_id,
            **kwargs
        )
        self.instructions = ""

    def _create_message_content(self, content: str, thread_id: str = None) -> ChatMessageContent:
        """Create a ChatMessageContent with proper metadata."""
        return ChatMessageContent(
            role=AuthorRole.ASSISTANT,
            content=content,
            name=self.name,
            metadata={"thread_id": thread_id} if thread_id else {}
        )

    async def _trigger_response_callbacks(self, message_content: ChatMessageContent):
        """Manually trigger the same response callbacks used by other agents."""
                # Get current user_id dynamically instead of using stored value
        current_user = current_user_id.get() or self.user_id or ""

        # Trigger the standard agent response callback
        await agent_response_callback(message_content, current_user)

    async def _trigger_streaming_callbacks(self, content: str, is_final: bool = False):
        """Manually trigger streaming callbacks for real-time updates."""
        # Get current user_id dynamically instead of using stored value
        current_user = current_user_id.get() or self.user_id or ""
        streaming_message = StreamingChatMessageContent(
            role=AuthorRole.ASSISTANT,
            content=content,
            name=self.name,
            choice_index=0
        )
        await streaming_agent_response_callback(streaming_message, is_final, current_user)
    
    async def invoke(self, message: str,*, thread: AgentThread | None = None,**kwargs) -> AsyncIterator[ChatMessageContent]:
        """Ask human user for clarification about the message."""

        thread = await self._ensure_thread_exists_with_messages(
            messages=message,
            thread=thread,
            construct_thread=lambda: DummyAgentThread(),
            expected_type=DummyAgentThread,
        )

        # Send clarification request via streaming callbacks
        clarification_request = f"I need clarification about: {message}"

        clarification_message = UserClarificationRequest(
            question=clarification_request,
            request_id=str(uuid.uuid4())  # Unique ID for the request
        )

        # Send the approval request to the user's WebSocket
        await connection_config.send_status_update_async({
            "type": WebsocketMessageType.USER_CLARIFICATION_REQUEST,
            "data": clarification_message
        }, user_id=current_user_id.get(), message_type=WebsocketMessageType.USER_CLARIFICATION_REQUEST)

        # Get human input
        human_response = await self._wait_for_user_clarification(clarification_message.request_id)
        
        if not human_response:
            human_response = "No additional clarification provided."
        
        response = f"Human clarification: {human_response}"

        chat_message = self._create_message_content(response, thread.id)
        
        yield AgentResponseItem(
            message=chat_message,
            thread=thread
        )
    
    async def invoke_stream(self, messages, thread=None, **kwargs) -> AsyncIterator[ProxyAgentResponseItem]:
        """Stream version - handles thread management for orchestration."""

        thread = await self._ensure_thread_exists_with_messages(
            messages=messages,
            thread=thread,
            construct_thread=lambda: DummyAgentThread(),
            expected_type=DummyAgentThread,
        )

        # Extract message content
        # Try to get the full message history from the thread first
        logger.debug(f"ProxyAgent received messages parameter: {messages}")
        logger.debug(f"ProxyAgent thread type: {type(thread)}")
        
        message = None
        
        # First, try to get messages from the thread (full conversation history)
        thread_messages = []
        if hasattr(thread, 'messages') and thread.messages:
            thread_messages = list(thread.messages)
            logger.debug(f"Thread has {len(thread_messages)} messages")
        elif hasattr(thread, 'get_messages'):
            get_messages_result = await thread.get_messages() if asyncio.iscoroutinefunction(thread.get_messages) else thread.get_messages()
            # Check if it's an async generator
            if hasattr(get_messages_result, '__aiter__'):
                thread_messages = [msg async for msg in get_messages_result]
            elif hasattr(get_messages_result, '__iter__'):
                thread_messages = list(get_messages_result)
            else:
                thread_messages = []
            logger.debug(f"Thread.get_messages() returned {len(thread_messages)} messages")
        
        # Search thread messages for MagenticManagerActor instruction
        if thread_messages:
            for idx, msg in enumerate(reversed(thread_messages)):
                logger.debug(f"Thread message {len(thread_messages)-1-idx}: type={type(msg)}, hasattr(name)={hasattr(msg, 'name')}, name={msg.name if hasattr(msg, 'name') else 'N/A'}")
                
                if hasattr(msg, 'name') and msg.name == 'MagenticManagerActor':
                    if hasattr(msg, 'items') and msg.items:
                        text = ' '.join([item.text for item in msg.items if hasattr(item, 'text')])
                        if "Transferred to" not in text:
                            message = text
                            logger.info(f"Found MagenticManagerActor instruction in thread: {message}")
                            break
                    elif hasattr(msg, 'content'):
                        text = msg.content
                        if "Transferred to" not in text:
                            message = text
                            logger.info(f"Found MagenticManagerActor instruction in thread (content): {message}")
                            break
        
        # Fallback: search messages parameter if thread search failed
        if not message and isinstance(messages, list) and messages:
            logger.debug(f"Fallback: searching messages parameter, count: {len(messages)}")
            for idx, msg in enumerate(reversed(messages)):
                logger.debug(f"Message {len(messages)-1-idx}: type={type(msg)}, hasattr(name)={hasattr(msg, 'name')}, name={msg.name if hasattr(msg, 'name') else 'N/A'}")
                
                if hasattr(msg, 'name') and msg.name == 'MagenticManagerActor':
                    if hasattr(msg, 'items') and msg.items:
                        text = ' '.join([item.text for item in msg.items if hasattr(item, 'text')])
                        if "Transferred to" not in text:
                            message = text
                            logger.info(f"Found MagenticManagerActor instruction in messages: {message}")
                            break
            
            # If no suitable message found, use the last message
            if not message:
                logger.warning("No suitable MagenticManagerActor message found, using last message")
                target_msg = messages[-1]
                if hasattr(target_msg, 'items') and target_msg.items:
                    message = ' '.join([item.text for item in target_msg.items if hasattr(item, 'text')])
                elif hasattr(target_msg, 'content'):
                    message = target_msg.content
                else:
                    message = str(target_msg)
        
        # Final fallback if message is still not set
        if not message:
            if isinstance(messages, str):
                message = messages
            else:
                message = str(messages)
        
        logger.info(f"ProxyAgent extracted message for clarification: {message}")

        # Send clarification request - use the actual message as the question
        clarification_request = message  # Don't add prefix, use the actual instruction

        clarification_message = UserClarificationRequest(
            question=clarification_request,
            request_id=str(uuid.uuid4())  # Unique ID for the request
        )

        # Send the approval request to the user's WebSocket
        # The user_id will be automatically retrieved from context
        await connection_config.send_status_update_async({
            "type": WebsocketMessageType.USER_CLARIFICATION_REQUEST, 
            "data": clarification_message
        }, user_id=current_user_id.get(), message_type=WebsocketMessageType.USER_CLARIFICATION_REQUEST)

        # Get human input - replace with websocket call when available
        human_response = await self._wait_for_user_clarification(clarification_message.request_id)
        
        if not human_response:
            human_response = "No additional clarification provided."
        
        # Check if user is giving approval/confirmation to proceed
        approval_keywords = ['実施', '進めて', 'お願いします', 'お願い', 'proceed', 'yes', 'ok', 'して']
        # UserClarificationResponse型の場合はanswer属性を使う
        if hasattr(human_response, 'answer'):
            human_response_text = human_response.answer
        else:
            human_response_text = human_response
        human_response_lower = human_response_text.lower()
        is_approval = any(keyword in human_response_lower for keyword in approval_keywords)
        
        if is_approval:
            # User approved - add instruction to proceed with the actual task
                response = f"Human clarification: {human_response_text}\n\nThe user has approved. Please proceed with the requested data analysis and visualization task immediately. Execute the analysis and create the graphs as described in the original request."
        else:
                response = f"Human clarification: {human_response_text}"

        chat_message = self._create_message_content(response, thread.id)
        
        yield AgentResponseItem(
            message=chat_message,
            thread=thread
        )

    async def _wait_for_user_clarification(self, request_id:str) -> Optional[UserClarificationResponse]: 
        """Wait for user clarification response."""
        # To do: implement timeout and error handling
        if request_id not in orchestration_config.clarifications:
            orchestration_config.clarifications[request_id] = None
        while orchestration_config.clarifications[request_id] is None:
            await asyncio.sleep(0.2)
        return UserClarificationResponse(request_id=request_id,answer=orchestration_config.clarifications[request_id])
    
    async def get_response(self, chat_history, **kwargs):
        """Get response from the agent - required by Agent base class."""
        # Extract the latest user message
        latest_message = chat_history.messages[-1].content if chat_history.messages else ""
        
        # Use our invoke method to get the response
        async for response in self.invoke(latest_message, **kwargs):
            return response
        
        # Fallback if no response generated
        return ChatMessageContent(
            role=AuthorRole.ASSISTANT,
            content="No clarification provided."
        )
    

async def create_proxy_agent(user_id: str = None):
    """Factory function for human proxy agent."""
    return ProxyAgent(user_id=user_id)