"""Verify the outgoing SDK request at the transport boundary, entirely offline."""

import json
from typing import ClassVar
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock

import aiogram_send
import httpx
import ptb_send
from aiogram import Bot as AiogramBot
from telegram import Bot as TelegramBot
from telegram.request import HTTPXRequest


class TelegramExamples(IsolatedAsyncioTestCase):
    markdown = "😀 **Ready** [docs](https://example.org)"
    entities: ClassVar[list[dict]] = [
        {"type": "bold", "offset": 3, "length": 5},
        {"type": "text_link", "offset": 9, "length": 4, "url": "https://example.org"},
    ]

    async def test_aiogram_model(self):
        session = AsyncMock()
        bot = AiogramBot("123:offline", session=session)
        await aiogram_send.send_draft(bot, 123, self.markdown)
        session.assert_awaited_once()
        request = session.await_args.args[1]
        self.assertEqual(request.chat_id, 123)
        self.assertIsNone(request.parse_mode)
        self.assertEqual(request.text, "😀 Ready docs")
        self.assertEqual(
            [entity.model_dump(exclude_none=True) for entity in request.entities],
            self.entities,
        )

    async def test_ptb_transport(self):
        from urllib.parse import parse_qs

        bodies = []

        def respond(request: httpx.Request) -> httpx.Response:
            self.assertTrue(request.url.path.endswith("/sendMessage"))
            bodies.append(parse_qs(request.content.decode()))
            return httpx.Response(
                200,
                json={
                    "ok": True,
                    "result": {
                        "message_id": 1,
                        "date": 0,
                        "chat": {"id": 123, "type": "private"},
                    },
                },
            )

        api = HTTPXRequest(httpx_kwargs={"transport": httpx.MockTransport(respond)})
        bot = TelegramBot("123:offline", request=api)
        try:
            await ptb_send.send_draft(bot, 123, self.markdown)
        finally:
            await api.shutdown()
        (body,) = bodies
        self.assertEqual(body["chat_id"], ["123"])
        self.assertEqual(body["text"], ["😀 Ready docs"])
        self.assertNotIn("parse_mode", body)
        self.assertEqual(json.loads(body["entities"][0]), self.entities)
