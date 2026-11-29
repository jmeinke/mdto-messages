"""Render Telegram messages using python-telegram-bot entity objects."""

from mdto_messages import to_messages
from telegram import Bot, MessageEntity


async def send_draft(bot: Bot, chat_id: int, markdown: str) -> None:
    for body in to_messages(markdown, "telegram").messages:
        entities = MessageEntity.de_list([dict(e) for e in body["entities"]], bot)
        await bot.send_message(
            chat_id=chat_id,
            text=body["text"],
            entities=entities,
            parse_mode=None,
        )
