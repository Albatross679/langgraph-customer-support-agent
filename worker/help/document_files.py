from pathlib import Path

from help.models import HelpDocument

DOCUMENTS_DIRECTORY = Path(__file__).with_name("documents")


# infrastructure: the Markdown help documents shipped with the worker
class DocumentFiles:
    def __init__(self, directory: Path = DOCUMENTS_DIRECTORY):
        self.directory = directory

    def read_all(self) -> list[HelpDocument]:
        paths = sorted(self.directory.glob("*.md"))
        if not paths:
            raise FileNotFoundError(f"No help documents in {self.directory}")
        return [HelpDocument(name=path.name, text=path.read_text()) for path in paths]
