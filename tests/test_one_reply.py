import asyncio
import unittest
from types import SimpleNamespace as Obj
from unittest.mock import AsyncMock

from cogs.ai import GeminiAI


class TicketSettings:
    """Model the per-ticket Mongo update returning the pre-update document."""

    def __init__(self):
        self.docs = {
            1: {
                "words": ["abuse"],
                "rules": [
                    {"name": "help", "required": "", "keywords": ["help"], "guidance": "",
                     "actions": [["aireply", "Be brief"]]}
                ],
            }
        }

    async def find_one(self, key, projection=None):
        return self.docs.get(key["_id"])

    async def find_one_and_update(self, key, update, *, projection, upsert):
        old = self.docs.get(key["_id"])
        self.docs[key["_id"]] = {**(old or {}), **update["$set"]}
        return old

    async def delete_one(self, key):
        self.docs.pop(key["_id"], None)


class OneReplyTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.settings = TicketSettings()
        self.bot = Obj(user=Obj(id=1), prefix="-", api=Obj(db=Obj(helpdesk_ai=self.settings)))
        self.ctx = Obj(
            thread=Obj(channel=Obj(id=10, category_id=2, send=AsyncMock())),
            message=Obj(id=20), invoked_with="aireply", send=AsyncMock(),
        )
        self.ctx.channel = self.ctx.thread.channel
        self.cog = self.make_cog()

    def make_cog(self):
        cog = GeminiAI(self.bot)
        cog.transcript = AsyncMock(return_value={"messages": [["recipient", "help", []]]})
        cog.generate = AsyncMock(return_value="Answer")
        cog.deliver = AsyncMock()
        return cog

    async def incoming(self, mid, content="help"):
        message = Obj(id=mid, author=Obj(id=3, bot=False), content=content)
        await self.cog.on_thread_reply(self.ctx.thread, False, message)

    async def test_one_answer_then_manual_follow_up(self):
        await self.cog.aitest.callback(self.cog, self.ctx)
        self.assertFalse(self.cog.active)
        await self.incoming(21)
        await self.cog.aitest.callback(self.cog, self.ctx)
        self.cog.deliver.assert_awaited_once()
        self.cog.generate.assert_awaited_once()
        await self.cog.aireply.callback(self.cog, self.ctx, context="Ask for the flight number")
        await self.incoming(22)
        self.assertEqual(self.cog.deliver.await_count, 2)
        await self.incoming(23, "abuse")
        self.assertIn("review", self.ctx.channel.send.await_args.args[0].lower())

    async def test_rule_once_per_ticket_even_after_reload(self):
        await self.incoming(21, "unrelated")
        await self.incoming(22)
        self.cog.deliver.assert_awaited_once()
        self.cog = self.make_cog()
        await self.incoming(23)
        self.cog.generate.assert_not_awaited()
        self.cog.deliver.assert_not_awaited()
        await self.cog.on_thread_close(self.ctx.thread)
        self.assertNotIn(10, self.settings.docs)
        self.ctx.channel.id = 11
        await self.incoming(24)
        self.cog.deliver.assert_awaited_once()

    async def test_staff_can_cancel_while_generating(self):
        started = asyncio.Event()
        release = asyncio.Event()

        async def generate(*args, **kwargs):
            started.set()
            await release.wait()
            return "Answer"

        self.cog.generate.side_effect = generate
        pending = asyncio.create_task(self.cog.aitest.callback(self.cog, self.ctx))
        await asyncio.wait_for(started.wait(), 2)
        await self.cog.aitest.callback(self.cog, self.ctx, "stop")
        release.set()
        await pending
        await self.incoming(23)
        self.cog.deliver.assert_not_awaited()

    async def test_handoff_does_not_reactivate_on_a_keyword(self):
        self.cog.generate.return_value = "HANDOFF"
        await self.cog.aitest.callback(self.cog, self.ctx)
        await self.incoming(23)
        self.cog.generate.assert_awaited_once()
        self.cog.deliver.assert_not_awaited()

    async def test_duplicate_delivery_and_simultaneous_messages(self):
        await asyncio.gather(self.incoming(21), self.incoming(22))
        await self.incoming(22)
        self.cog.generate.assert_awaited_once()
        self.cog.deliver.assert_awaited_once()

    async def test_manual_reply_never_starts_automation(self):
        await self.cog.aireply.callback(self.cog, self.ctx, context="Please check in")
        await self.incoming(21)
        self.cog.deliver.assert_awaited_once()

    async def test_new_messages_do_not_inherit_a_pending_command(self):
        started = asyncio.Event()
        release = asyncio.Event()

        async def generate(*args, **kwargs):
            started.set()
            await release.wait()
            return "Answer"

        self.cog.generate.side_effect = generate
        pending = asyncio.create_task(self.cog.aitest.callback(self.cog, self.ctx))
        await asyncio.wait_for(started.wait(), 2)
        follow_up = asyncio.create_task(self.incoming(22))
        await asyncio.sleep(0)
        release.set()
        await asyncio.gather(pending, follow_up)
        self.cog.deliver.assert_awaited_once()
        self.cog.generate.assert_awaited_once()
