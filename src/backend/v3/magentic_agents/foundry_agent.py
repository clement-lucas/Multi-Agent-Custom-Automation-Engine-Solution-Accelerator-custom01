""" Agent template for building foundry agents with Azure AI Search, Bing, and MCP plugins. """

import asyncio
import base64
import logging
import os
from typing import Awaitable, List, Optional

from azure.ai.agents.models import (AzureAISearchTool, BingGroundingTool,
                                    CodeInterpreterToolDefinition)
from semantic_kernel.agents import Agent, AzureAIAgent  # pylint: disable=E0611
from v3.magentic_agents.common.lifecycle import AzureAgentBase
from v3.magentic_agents.models.agent_models import MCPConfig, SearchConfig

# from v3.magentic_agents.models.agent_models import (BingConfig, MCPConfig,
#                                                     SearchConfig)

# exception too broad warning
# pylint: disable=w0718 

class FoundryAgentTemplate(AzureAgentBase):
    """Agent that uses Azure AI Search and Bing tools for information retrieval."""

    def __init__(self, agent_name: str, 
                 agent_description: str, 
                 agent_instructions: str,
                 model_deployment_name: str,
                 enable_code_interpreter: bool = False, 
                 mcp_config: MCPConfig | None = None,
                 #bing_config: BingConfig | None = None,
                 search_config: SearchConfig | None = None) -> None:
        super().__init__(mcp=mcp_config)
        self.agent_name = agent_name
        self.agent_description = agent_description
        self.agent_instructions = agent_instructions
        self.model_deployment_name = model_deployment_name
        self.enable_code_interpreter = enable_code_interpreter
        #self.bing = bing_config
        self.mcp = mcp_config
        self.search = search_config
        self._search_connection = None
        self._bing_connection = None
        self.logger = logging.getLogger(__name__)
        # input validation
        if self.model_deployment_name in ["o3", "o4-mini"]:
            raise ValueError("The current version of Foundry agents do not support reasoning models.")

    # Uncomment to enable bing grounding capabilities (requires Bing connection in Foundry and uncommenting other code)
    # async def _make_bing_tool(self) -> Optional[BingGroundingTool]:
    #     """Create Bing search tool for web search."""
    #     if not all([self.client, self.bing.connection_name]):
    #         self.logger.info("Bing tool not enabled")
    #         return None
    #     try:
    #         self._bing_connection = await self.client.connections.get(name=self.bing.connection_name)
    #         bing_tool = BingGroundingTool(connection_id=self._bing_connection.id)
    #         self.logger.info("Bing tool created with connection %s", self._bing_connection.id)
    #         return bing_tool
    #     except Exception as ex:
    #         self.logger.error("Bing tool creation failed: %s", ex)
    #         return None

    async def _make_azure_search_tool(self) -> Optional[AzureAISearchTool]:
        """Create Azure AI Search tool for RAG capabilities."""
        if not all([self.client, self.search.connection_name, self.search.index_name]):
            self.logger.info("Azure AI Search tool not enabled")
            return None

        try:
            # Get the existing connection by name
            self._search_connection = await self.client.connections.get(name=self.search.connection_name)
            self.logger.info("Found Azure AI Search connection: %s", self._search_connection.id)

            # Create the Azure AI Search tool
            search_tool = AzureAISearchTool(
                index_connection_id=self._search_connection.id,  # Try connection_id first
                index_name=self.search.index_name
            )
            self.logger.info("Azure AI Search tool created for index: %s", self.search.index_name)
            return search_tool

        except Exception as ex:
            self.logger.error(
                "Azure AI Search tool creation failed: %s | Connection name: %s | Index name: %s | "
                "Make sure the connection exists in Azure AI Foundry portal",
                ex, self.search.connection_name, self.search.index_name
            )
            return None

    async def _collect_tools_and_resources(self) -> tuple[List, dict]:
        """Collect all available tools and their corresponding tool_resources."""
        tools = []
        tool_resources = {}

        # Add Azure AI Search tool FIRST
        if self.search and self.search.connection_name and self.search.index_name:
            search_tool = await self._make_azure_search_tool()
            if search_tool:
                tools.extend(search_tool.definitions)
                tool_resources = search_tool.resources
                self.logger.info("Added Azure AI Search tools: %d tools", len(search_tool.definitions))
            else:
                self.logger.error("Something went wrong, Azure AI Search tool not configured")

        # Add Bing search tool
        # if self.bing and self.bing.connection_name:
        #     bing_tool = await self._make_bing_tool()
        #     if bing_tool:
        #         tools.extend(bing_tool.definitions)
        #         self.logger.info("Added Bing search tools: %d tools", len(bing_tool.definitions))
        #     else:
        #         self.logger.error("Something went wrong, Bing tool not configured")

        if self.enable_code_interpreter:
            try:
                tools.append(CodeInterpreterToolDefinition())
                self.logger.info("Added Code Interpreter tool")
            except ImportError as ie:
                self.logger.error("Code Interpreter tool requires additional dependencies: %s", ie)

        self.logger.info("Total tools configured: %d", len(tools))
        return tools, tool_resources

    async def _after_open(self) -> None:
        """Initialize the AzureAIAgent with the collected tools and MCP plugin."""

        # Try to get existing agent definition from Foundry
        definition = await self._get_azure_ai_agent_definition(self.agent_name)
        # If not found in Foundry, create a new one
        if definition is None:
            # Collect all tools
            tools, tool_resources = await self._collect_tools_and_resources()

            # Create agent definition with all tools
            definition = await self.client.agents.create_agent(
                model=self.model_deployment_name,
                name=self.agent_name,
                description=self.agent_description,
                instructions=self.agent_instructions,
                tools=tools,
                tool_resources=tool_resources
            )

        # Add MCP plugins if available
        plugins = [self.mcp_plugin] if self.mcp_plugin else []

        try:
            self._agent = AzureAIAgent(
                client=self.client,
                definition=definition,
                plugins=plugins,
            )
        except Exception as ex:
            self.logger.error("Failed to create AzureAIAgent: %s", ex)
            raise

        # # After self._agent creation in _after_open:
        # # Diagnostics
        # try:
        #     tool_names = [t.get("function", {}).get("name") for t in (definition.tools or []) if isinstance(t, dict)]
        #     self.logger.info(
        #         "Foundry agent '%s' initialized. Azure tools: %s | MCP plugin: %s",
        #         self.agent_name,
        #         tool_names,
        #         getattr(self.mcp_plugin, 'name', None)
        #     )
        #     if not tool_names and not plugins:
        #         self.logger.warning(
        #             "Foundry agent '%s' has no Azure tool definitions and no MCP plugin. "
        #             "Subsequent tool calls may fail.", self.agent_name
        #         )
        # except Exception as diag_ex:
        #     self.logger.warning("Diagnostics collection failed: %s", diag_ex)

        # self.logger.info("%s initialized with %d tools and %d plugins", self.agent_name, len(tools), len(plugins))

    async def fetch_run_details(self, thread_id: str, run_id: str):
        """Fetch and log run details after a failure."""
        try:
            run = await self.client.agents.runs.get(thread=thread_id, run=run_id)
            self.logger.error(
                "Run failure details | status=%s | id=%s | last_error=%s | usage=%s",
                getattr(run, 'status', None),
                run_id,
                getattr(run, 'last_error', None),
                getattr(run, 'usage', None),
            )
        except Exception as ex:
            self.logger.error("Could not fetch run details: %s", ex)

    async def _get_azure_ai_agent_definition(self, agent_name: str)-> Awaitable[Agent | None]:
        """
        Gets an Azure AI Agent with the specified name and instructions using AIProjectClient if it is already created.
        """
        # # First try to get an existing agent with this name as assistant_id
        try:
            agent_id = None
            agent_list = self.client.agents.list_agents()
            async for agent in agent_list:
                if agent.name == agent_name:
                    agent_id = agent.id
                    break
            # If the agent already exists, we can use it directly
            # Get the existing agent definition
            if agent_id is not None:
                logging.info(f"Agent with ID {agent_id} exists.")

                existing_definition = await self.client.agents.get_agent(agent_id)

                return existing_definition
            else:
                return None
        except Exception as e:
            # The Azure AI Projects SDK throws an exception when the agent doesn't exist
            # (not returning None), so we catch it and proceed to create a new agent
            if "ResourceNotFound" in str(e) or "404" in str(e):
                logging.info(
                    f"Agent with ID {agent_name} not found. Will create a new one."
                )
            else:
                # Log unexpected errors but still try to create a new agent
                logging.warning(
                    f"Unexpected error while retrieving agent {agent_name}: {str(e)}. Attempting to create new agent."
                )

    async def upload_file_for_code_interpreter(self, file_path: str) -> Optional[str]:
        """
        Code Interpreter用にファイルをアップロード
        
        Args:
            file_path: アップロードするファイルのパス
            
        Returns:
            アップロードされたファイルのID、失敗時はNone
        """
        try:
            self.logger.info(f"📤 Uploading file for Code Interpreter: {file_path}")
            
            # ファイルをアップロード
            file = await self.client.agents.upload_file_and_poll(
                file_path=file_path,
                purpose="assistants"
            )
            
            self.logger.info(f"✅ File uploaded successfully: {file.id}")
            return file.id
            
        except Exception as ex:
            self.logger.error(f"❌ Failed to upload file {file_path}: {ex}")
            return None

    async def upload_file_content_for_code_interpreter(self, file_content: bytes, filename: str) -> Optional[str]:
        """
        Code Interpreter用にファイルコンテンツ(バイナリ)をアップロード
        
        Args:
            file_content: アップロードするファイルのバイナリコンテンツ
            filename: ファイル名
            
        Returns:
            アップロードされたファイルのID、失敗時はNone
        """
        try:
            self.logger.info(f"📤 Uploading file content for Code Interpreter: {filename}")
            
            # 一時ファイルに保存してアップロード
            import tempfile
            with tempfile.NamedTemporaryFile(delete=False, suffix=f"_{filename}") as tmp_file:
                tmp_file.write(file_content)
                tmp_file_path = tmp_file.name
            
            try:
                file_id = await self.upload_file_for_code_interpreter(tmp_file_path)
                return file_id
            finally:
                # 一時ファイルを削除
                if os.path.exists(tmp_file_path):
                    os.remove(tmp_file_path)
            
        except Exception as ex:
            self.logger.error(f"❌ Failed to upload file content {filename}: {ex}")
            return None

    async def invoke(self, message: str, *, thread=None, file_ids: List[str] = None, **kwargs):
        """
        Override invoke to add thread_id to message metadata and support file attachments.
        This ensures thread_id is available for file extraction later.
        
        Args:
            message: ユーザーメッセージ
            thread: スレッド(オプション)
            file_ids: Code Interpreterで使用するファイルIDのリスト(オプション)
            **kwargs: その他の引数
        """
        # file_idsが指定されていない場合、managerから取得を試みる
        if not file_ids and hasattr(self, '_manager') and hasattr(self._manager, '_file_ids'):
            file_ids = self._manager._file_ids
            self.logger.info(f"📎 Using file_ids from manager: {len(file_ids)} file(s)")
            # 一度使ったらクリア
            delattr(self._manager, '_file_ids')
        
        # ファイル添付がある場合、attachmentsを準備
        attachments = None
        if file_ids:
            attachments = [
                {
                    "file_id": file_id,
                    "tools": [{"type": "code_interpreter"}]
                }
                for file_id in file_ids
            ]
            self.logger.info(f"📎 Attaching {len(file_ids)} files to message")
        
        # Invoke the parent agent with attachments if provided
        invoke_kwargs = {**kwargs}
        if attachments:
            invoke_kwargs['attachments'] = attachments
            
        async for response in self._agent.invoke(message, thread=thread, **invoke_kwargs):
            # デバッグ: responseオブジェクトの構造を確認
            self.logger.info(f"🔍 Response type: {type(response).__name__}")
            self.logger.info(f"🔍 Response attributes: {dir(response)}")
            
            # responseからthread_idを抽出してメタデータに追加
            # Azure AI Agentは各responseにchannel_idを含めるので、それを使用する
            if hasattr(response, 'channel_id') and response.channel_id:
                thread_id = response.channel_id
                self._current_thread_id = thread_id  # 後で参照できるように保存
                self.logger.info(f"✅ Found channel_id: {thread_id}")
                
                if hasattr(response, 'metadata'):
                    if response.metadata is None:
                        response.metadata = {}
                    response.metadata['thread_id'] = thread_id
                    self.logger.info(f"✅ Added thread_id to message metadata: {thread_id}")
            else:
                self.logger.warning(f"⚠️ No channel_id found in response")
            
            yield response

    async def extract_generated_files_from_message(self, thread_id: str, message_id: str) -> List[dict]:
        """
        Code Interpreterが生成したファイル(画像など)をメッセージから抽出してBase64エンコードで返す
        
        Args:
            thread_id: スレッドID
            message_id: メッセージID
            
        Returns:
            生成されたファイル情報のリスト [{"file_id": "...", "content_base64": "...", "filename": "..."}]
        """
        generated_files = []
        try:
            # メッセージを取得
            message = await self.client.agents.messages.get(
                thread_id=thread_id, 
                message_id=message_id
            )
            
            self.logger.info(f"📋 Processing message {message_id} for generated files")
            self.logger.info(f"📋 Message role: {getattr(message, 'role', 'unknown')}")
            
            # メッセージのコンテンツを確認
            if not hasattr(message, 'content') or not message.content:
                self.logger.info(f"📋 No content in message {message_id}")
                return generated_files
            
            self.logger.info(f"📋 Message has {len(message.content)} content items")
            
            # コンテンツから画像ファイル参照を抽出
            for idx, content in enumerate(message.content):
                content_attrs = [attr for attr in dir(content) if not attr.startswith('_')][:15]
                self.logger.info(f"📋 Content item {idx}: type={type(content).__name__}, has_image_file={hasattr(content, 'image_file')}, has_text={hasattr(content, 'text')}, attrs={content_attrs}")
                try:
                    # 画像ファイルの場合
                    if hasattr(content, 'image_file') and content.image_file:
                        file_id = content.image_file.file_id
                        self.logger.info(f"Found image file with ID: {file_id}")
                        
                        # ファイルコンテンツを取得
                        try:
                            # get_content()はasync generatorを返すので、バイト列に変換
                            file_content_gen = await self.client.agents.files.get_content(file_id)
                            
                            # async generatorからバイト列を構築
                            file_bytes = b""
                            async for chunk in file_content_gen:
                                file_bytes += chunk
                            
                            # Base64エンコード
                            content_base64 = base64.b64encode(file_bytes).decode('utf-8')
                            
                            generated_files.append({
                                "file_id": file_id,
                                "content_base64": content_base64,
                                "filename": f"generated_image_{idx}.png",
                                "content_type": "image/png"
                            })
                            
                            self.logger.info(f"Successfully encoded file {file_id} to base64 ({len(file_bytes)} bytes)")
                            
                        except Exception as file_ex:
                            self.logger.error(f"Failed to get content for file {file_id}: {file_ex}")
                            import traceback
                            self.logger.error(traceback.format_exc())
                            
                    # テキストアノテーションの場合（ファイル参照がある場合）
                    elif hasattr(content, 'text') and hasattr(content.text, 'annotations'):
                        for annotation in content.text.annotations:
                            if hasattr(annotation, 'file_path') and annotation.file_path:
                                file_id = annotation.file_path.file_id
                                self.logger.info(f"Found file reference in annotation: {file_id}")
                                
                                try:
                                    # get_content()はasync generatorを返すので、バイト列に変換
                                    file_content_gen = await self.client.agents.files.get_content(file_id)
                                    
                                    # async generatorからバイト列を構築
                                    file_bytes = b""
                                    async for chunk in file_content_gen:
                                        file_bytes += chunk
                                    
                                    content_base64 = base64.b64encode(file_bytes).decode('utf-8')
                                    
                                    generated_files.append({
                                        "file_id": file_id,
                                        "content_base64": content_base64,
                                        "filename": f"generated_file_{idx}.png",
                                        "content_type": "image/png"
                                    })
                                    
                                    self.logger.info(f"Successfully encoded annotated file {file_id} ({len(file_bytes)} bytes)")
                                    
                                except Exception as ann_ex:
                                    self.logger.error(f"Failed to process annotated file {file_id}: {ann_ex}")
                                    import traceback
                                    self.logger.error(traceback.format_exc())
                                    
                except Exception as content_ex:
                    self.logger.warning(f"Error processing content item {idx}: {content_ex}")
                    continue
                    
        except Exception as ex:
            self.logger.error(f"Failed to extract files from message {message_id}: {ex}")
        
        return generated_files

    async def download_generated_file_to_disk(self, file_id: str, output_dir: str = "./output") -> Optional[str]:
        """
        Code Interpreterが生成したファイルをディスクにダウンロード（オプション機能）
        
        Args:
            file_id: ファイルID
            output_dir: 保存先ディレクトリ
            
        Returns:
            保存されたファイルパス、失敗時はNone
        """
        try:
            # ファイルコンテンツを取得
            file_content = await self.client.agents.files.get_content(file_id)
            
            # 出力ディレクトリを作成
            os.makedirs(output_dir, exist_ok=True)
            
            # ファイルパスを生成
            file_path = os.path.join(output_dir, f"{file_id}.png")
            
            # ファイルに書き込み
            with open(file_path, 'wb') as f:
                f.write(file_content)
            
            self.logger.info(f"Downloaded file to: {file_path}")
            return file_path
            
        except Exception as ex:
            self.logger.error(f"Failed to download file {file_id}: {ex}")
            return None


async def create_foundry_agent(agent_name:str,
                               agent_description:str, 
                               agent_instructions:str,
                               model_deployment_name:str, 
                               mcp_config:MCPConfig, 
                               #bing_config:BingConfig, 
                               search_config:SearchConfig) -> FoundryAgentTemplate:
    
    """Factory function to create and open a ResearcherAgent."""
    agent = FoundryAgentTemplate(agent_name=agent_name, 
                                 agent_description=agent_description, 
                                 agent_instructions=agent_instructions,
                                 model_deployment_name=model_deployment_name,
                                 enable_code_interpreter=True,
                                 mcp_config=mcp_config,
                                 #bing_config=bing_config,
                                 search_config=search_config)
    await agent.open()
    return agent

