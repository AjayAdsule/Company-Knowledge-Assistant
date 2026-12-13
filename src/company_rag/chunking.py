from langchain_text_splitters import RecursiveCharacterTextSplitter

from company_rag.document_loader import load_pdf


def split_chunks(documents):
    splitter = RecursiveCharacterTextSplitter(
        chunk_size =250,
        chunk_overlap =40
    )
    chunks = splitter.split_documents(documents)

    # for chunk in chunks :
    #     print(f"character count :{len(chunk.page_content)}")
    #     print(f"Metadata: {chunk.metadata}")
    #     print(f"Text: {chunk.page_content}")
        
    return chunks
    
    




if __name__ == "__main__":
    documents = load_pdf("policies/security_policy.pdf")
    split_chunks(documents)