"""Render Telegram messages and validate each body with aiogram."""

from aiogram import Bot
from aiogram.methods import SendMessage
from aiogram.types import MessageEntity
from mdto_messages import to_messages


async def send_draft(bot: Bot, chat_id: int, markdown: str) -> None:
    for body in to_messages(markdown, "telegram").messages:
        request = SendMessage(
            chat_id=chat_id,
            text=body["text"],
            entities=[MessageEntity.model_validate(e) for e in body["entities"]],
            parse_mode=None,
        )
        await bot(request)
