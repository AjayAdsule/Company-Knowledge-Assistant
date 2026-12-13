from pathlib import Path

from langchain_core.documents import Document
from pypdf import PdfReader

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def load_pdf(pdf_path):
    path = PROJECT_ROOT / "data" / pdf_path
    reader = PdfReader(path)
    documents =[]
    for page_number,page in enumerate(reader.pages):
        text = page.extract_text() or ""
        if text.strip():
            documents.append(
                Document(
                    page_content=text,
                    metadata={
                        "source":str(path),
                        "page":page_number
                    }
                    
                )
            )
    
    # print(f"Loaded length:{len(reader.pages)} pages: {len(documents)} contain text..")
    return documents
        
    
    
    


path = "policies/security_policy.pdf"
if __name__ == "__main__":
    load_pdf("policies/security_policy.pdf")

