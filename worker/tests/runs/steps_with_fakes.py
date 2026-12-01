from help.help_actions import HelpActions
from help.models import StoredHelpChunk
from refunds.refund_actions import RefundActions
from runs.support_steps import SupportSteps
from store_query.store_query_actions import StoreQueryActions
from tests.help.fake_document_files import FakeDocumentFiles
from tests.help.fake_embedding_client import FakeEmbeddingClient
from tests.help.fake_help_db import FakeHelpDB
from tests.refunds.fake_refund_db import FakeRefundDB
from tests.runs.fake_chat_client import FakeChatClient
from tests.store_query.fake_result_cache import FakeResultCache
from tests.store_query.fake_store_query_db import FakeStoreQueryDB

RETURNS_CHUNK = StoredHelpChunk(
    document_name="returns.md",
    chunk_index=0,
    content="Returns are accepted within 30 days.",
    embedding=[0.1] * 1536,
    document_fingerprint="f",
)


class StepsWithFakes:
    """SupportSteps built on fakes, with each fake kept for assertions."""

    def __init__(self, handler: str = "rag", chat: FakeChatClient | None = None):
        self.chat = chat or FakeChatClient(handler)
        self.help_db = FakeHelpDB([RETURNS_CHUNK])
        self.query_db = FakeStoreQueryDB()
        self.cache = FakeResultCache()
        self.refund_db = FakeRefundDB()
        self.steps = SupportSteps(
            self.chat,
            HelpActions(self.help_db, FakeEmbeddingClient(), FakeDocumentFiles({})),
            StoreQueryActions(self.query_db, self.cache),
            RefundActions(self.refund_db),
        )
