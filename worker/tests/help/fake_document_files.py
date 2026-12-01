from help.models import HelpDocument


class FakeDocumentFiles:
    def __init__(self, documents: dict[str, str]):
        self.documents = documents

    def read_all(self) -> list[HelpDocument]:
        return [HelpDocument(name=name, text=text) for name, text in sorted(self.documents.items())]
