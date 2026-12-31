"""LangChain tools for FSOME."""

from __future__ import annotations

import json
import os
from typing import Any, ClassVar, Optional

from langchain_core.callbacks import AsyncCallbackManagerForToolRun, CallbackManagerForToolRun
from langchain_core.tools import BaseTool, BaseToolkit, ToolException
from pydantic import BaseModel, ConfigDict, PrivateAttr, SecretStr

from .client import BASE_URL, FSOMEClient, FSOMEError
from .schemas import SPECS, build_request


class _FSOMETool(BaseTool):
    """Reads the key from api_key or FSOME_API_KEY."""

    spec: ClassVar[str] = ""
    api_key: Optional[SecretStr] = None
    base_url: str = BASE_URL
    handle_tool_error: Any = True  # the agent reads what went wrong and can correct its call
    _client: FSOMEClient = PrivateAttr()

    def model_post_init(self, context: Any) -> None:
        super().model_post_init(context)
        key = self.api_key.get_secret_value() if self.api_key else os.environ.get("FSOME_API_KEY", "")
        self._client = FSOMEClient(key, base_url=self.base_url, client_name="langchain")

    def _run(self, run_manager: Optional[CallbackManagerForToolRun] = None, **values: Any) -> str:
        path, body = build_request(self.spec, values)
        try:
            return json.dumps(self._client.request("POST", path, body), ensure_ascii=False)
        except FSOMEError as e:
            raise ToolException(str(e)) from e

    async def _arun(self, run_manager: Optional[AsyncCallbackManagerForToolRun] = None, **values: Any) -> str:
        path, body = build_request(self.spec, values)
        try:
            return json.dumps(await self._client.arequest("POST", path, body), ensure_ascii=False)
        except FSOMEError as e:
            raise ToolException(str(e)) from e


class FSOMESearchContacts(_FSOMETool):
    """Find B2B contacts with filters."""

    spec: ClassVar[str] = "SearchContacts"
    name: str = SPECS["SearchContacts"][0]
    description: str = SPECS["SearchContacts"][1]
    args_schema: type[BaseModel] = SPECS["SearchContacts"][2]


class FSOMESearchCompanies(_FSOMETool):
    """Find companies with filters."""

    spec: ClassVar[str] = "SearchCompanies"
    name: str = SPECS["SearchCompanies"][0]
    description: str = SPECS["SearchCompanies"][1]
    args_schema: type[BaseModel] = SPECS["SearchCompanies"][2]


class FSOMEEnrichPerson(_FSOMETool):
    """Look up one person."""

    spec: ClassVar[str] = "EnrichPerson"
    name: str = SPECS["EnrichPerson"][0]
    description: str = SPECS["EnrichPerson"][1]
    args_schema: type[BaseModel] = SPECS["EnrichPerson"][2]


class FSOMEEnrichCompany(_FSOMETool):
    """Look up one company."""

    spec: ClassVar[str] = "EnrichCompany"
    name: str = SPECS["EnrichCompany"][0]
    description: str = SPECS["EnrichCompany"][1]
    args_schema: type[BaseModel] = SPECS["EnrichCompany"][2]


class FSOMEGetCompanyContacts(_FSOMETool):
    """Get contacts at one company."""

    spec: ClassVar[str] = "GetCompanyContacts"
    name: str = SPECS["GetCompanyContacts"][0]
    description: str = SPECS["GetCompanyContacts"][1]
    args_schema: type[BaseModel] = SPECS["GetCompanyContacts"][2]


class FSOMESearchFundingRounds(_FSOMETool):
    """Find funding rounds."""

    spec: ClassVar[str] = "SearchFundingRounds"
    name: str = SPECS["SearchFundingRounds"][0]
    description: str = SPECS["SearchFundingRounds"][1]
    args_schema: type[BaseModel] = SPECS["SearchFundingRounds"][2]


class FSOMESearchLeadershipChanges(_FSOMETool):
    """Find executives who joined or left."""

    spec: ClassVar[str] = "SearchLeadershipChanges"
    name: str = SPECS["SearchLeadershipChanges"][0]
    description: str = SPECS["SearchLeadershipChanges"][1]
    args_schema: type[BaseModel] = SPECS["SearchLeadershipChanges"][2]


class FSOMESearchNews(_FSOMETool):
    """Find news about companies."""

    spec: ClassVar[str] = "SearchNews"
    name: str = SPECS["SearchNews"][0]
    description: str = SPECS["SearchNews"][1]
    args_schema: type[BaseModel] = SPECS["SearchNews"][2]


TOOLS: list[type[_FSOMETool]] = [
    FSOMESearchContacts, FSOMESearchCompanies, FSOMEEnrichPerson, FSOMEEnrichCompany,
    FSOMEGetCompanyContacts, FSOMESearchFundingRounds, FSOMESearchLeadershipChanges, FSOMESearchNews,
]


class FSOMEToolkit(BaseToolkit):
    """All FSOME tools with one key."""

    model_config = ConfigDict(arbitrary_types_allowed=True)
    api_key: Optional[SecretStr] = None
    base_url: str = BASE_URL

    def get_tools(self) -> list[BaseTool]:
        return [tool(api_key=self.api_key, base_url=self.base_url) for tool in TOOLS]
