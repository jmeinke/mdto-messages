"""Public target, policy, diagnostic and JSON payload types."""

from dataclasses import dataclass
from typing import Generic, Literal, TypedDict, TypeVar

Target = Literal[
    "plaintext",
    "html",
    "email",
    "whatsapp",
    "threema",
    "viber",
    "google-chat",
    "signal",
    "discord",
    "telegram",
    "slack",
    "teams",
]
MessageTarget = Literal[
    "whatsapp",
    "threema",
    "viber",
    "google-chat",
    "discord",
    "telegram",
    "slack",
    "teams",
]
Policy = Literal["readable", "compact", "strict"]


DiagnosticCode = Literal[
    "RAW_HTML_LITERAL",
    "LINK_OMITTED",
    "IMAGE_AS_LINK",
    "TABLE_AS_ROWS",
    "UNSUPPORTED_LITERAL",
    "AMBIGUOUS_MARKER",
    "FORMAT_AS_TEXT",
    "ENTITY_SIMPLIFIED",
    "EMPTY_MESSAGE",
    "MENTION_AS_TEXT",
]


class Diagnostic(TypedDict):
    code: DiagnosticCode
    severity: Literal["warning"]
    action: str


class EntityRequired(TypedDict):
    type: str
    offset: int
    length: int


class Entity(EntityRequired, total=False):
    url: str


class TelegramBody(TypedDict):
    text: str
    entities: list[Entity]


class SlackTextStyle(TypedDict, total=False):
    bold: bool
    italic: bool
    strike: bool
    code: bool


class _Styled(TypedDict, total=False):
    style: SlackTextStyle


class SlackText(_Styled):
    type: Literal["text"]
    text: str


class SlackLink(_Styled):
    type: Literal["link"]
    url: str
    text: str


class SlackSection(TypedDict):
    type: Literal["rich_text_section", "rich_text_quote", "rich_text_preformatted"]
    elements: list[SlackText | SlackLink]


class _ListPosition(TypedDict, total=False):
    indent: int
    offset: int


class SlackList(_ListPosition):
    type: Literal["rich_text_list"]
    style: Literal["ordered", "bullet"]
    elements: list[SlackSection]


class SlackBlock(TypedDict):
    type: Literal["rich_text"]
    elements: list[SlackSection | SlackList]


class SlackBody(TypedDict):
    text: str
    mrkdwn: Literal[False]
    blocks: list[SlackBlock]


class AllowedMentions(TypedDict):
    parse: list[str]


class DiscordBody(TypedDict):
    content: str
    allowed_mentions: AllowedMentions


class WhatsAppText(TypedDict):
    body: str
    preview_url: bool


class WhatsAppBody(TypedDict):
    messaging_product: Literal["whatsapp"]
    type: Literal["text"]
    text: WhatsAppText


class ViberBody(TypedDict):
    type: Literal["text"]
    text: str


class ThreemaBody(TypedDict):
    text: str


class TeamsContent(TypedDict):
    contentType: Literal["html"]
    content: str


class TeamsBody(TypedDict):
    body: TeamsContent


class GoogleChatBody(TypedDict):
    text: str
    markupSyntax: Literal["MARKUP_SYNTAX_CHAT"]


MessageBody = (
    TelegramBody
    | SlackBody
    | DiscordBody
    | WhatsAppBody
    | ViberBody
    | ThreemaBody
    | TeamsBody
    | GoogleChatBody
)
_Body = TypeVar("_Body", bound=MessageBody)


@dataclass(frozen=True)
class Batch(Generic[_Body]):
    """Ordered, independently serializable request bodies and conversion diagnostics."""

    messages: list[_Body]
    diagnostics: tuple[Diagnostic, ...]
