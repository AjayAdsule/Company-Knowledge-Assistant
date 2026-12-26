from pathlib import Path

from langchain_core.documents import Document
from pypdf import PdfReader

from company_rag.repositories import pdf_storage


def load_pdf(pdf_path: str | Path) -> list[Document]:
    path = pdf_storage.DATA_DIR / pdf_path
    reader = PdfReader(path)
    documents = []
    for page_number, page in enumerate(reader.pages):
        text = page.extract_text() or ""
        if text.strip():
            documents.append(
                Document(page_content=text, metadata={"source": str(path), "page": page_number})
            )

    return documents
