"""Soul Loop Soul 0.1 抽象語法樹（AST）節點定義。"""

from __future__ import annotations

from typing import Annotated, Any, Literal, Union

from pydantic import BaseModel, Field


class SourceSpan(BaseModel):
    """原始碼位置追蹤資訊。"""

    line: int = 1
    column: int = 1


class AssignmentNode(BaseModel):
    """屬性賦值節點，例如 `language = "Traditional Chinese"`。"""

    kind: Literal["assignment"] = "assignment"
    key: str
    value: Any
    span: SourceSpan = Field(default_factory=SourceSpan)


class CommandNode(BaseModel):
    """單行指令或列表項目節點，例如 `DISCOVER "./My_AI_Project"`。"""

    kind: Literal["command"] = "command"
    tokens: list[Any] = Field(default_factory=list)
    span: SourceSpan = Field(default_factory=SourceSpan)


class BlockNode(BaseModel):
    """縮排區塊或實體區塊節點（如 `PROJECT ... END`、`IDENTITY: ...`）。"""

    kind: Literal["block"] = "block"
    header: list[Any] = Field(default_factory=list)
    has_colon: bool = False
    has_end: bool = False
    body: list[ASTStatement] = Field(default_factory=list)
    span: SourceSpan = Field(default_factory=SourceSpan)


ASTStatement = Annotated[
    Union[AssignmentNode, CommandNode, BlockNode],
    Field(discriminator="kind"),
]

# 解決遞迴型別前向參照
BlockNode.model_rebuild()


class ProgramAST(BaseModel):
    """整份 `.souls` 程式檔案的根 AST 節點。"""

    source_name: str = "<memory>"
    statements: list[ASTStatement] = Field(default_factory=list)
    normalization_warnings: list[str] = Field(default_factory=list)
