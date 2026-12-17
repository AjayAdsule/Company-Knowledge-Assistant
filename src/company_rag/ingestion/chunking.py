"""Split pages into overlapping chunks while retaining their metadata."""

from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter


def split_chunks(documents: list[Document]) -> list[Document]:
    splitter = RecursiveCharacterTextSplitter(chunk_size=250, chunk_overlap=40)
    return splitter.split_documents(documents)
