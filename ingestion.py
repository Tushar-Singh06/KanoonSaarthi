from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_community.document_loaders import PyPDFLoader
from langchain_huggingface import HuggingFaceEmbeddings
import tempfile
from langchain_community.vectorstores import Chroma
from langchain_community.docstore.in_memory import InMemoryDocstore

class PDFIngestor:
    def __init__(self, pdfs):  # removed api_key, not needed anymore
        self.pdfs = pdfs
        self.docs_list = self.get_docs()

        self.text_splitter = RecursiveCharacterTextSplitter.from_tiktoken_encoder(
            chunk_size=200, chunk_overlap=0
        )
        self.doc_splits = self.text_splitter.split_documents(self.docs_list)

        self.embeddings = HuggingFaceEmbeddings(model_name="all-MiniLM-L6-v2")

        self.vectorstore = Chroma.from_documents(
            documents=self.doc_splits,
            embedding=self.embeddings,
            persist_directory="chroma_db"  # auto-persists to disk
        )

    def get_docs(self):
        docs_list = []
        for pdf_file in self.pdfs:
            with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as temp_pdf:
                temp_pdf.write(pdf_file.getvalue())
                temp_pdf.flush()
                docs_list.append(PyPDFLoader(temp_pdf.name).load())
        docs_list = [item for sublist in docs_list for item in sublist]
        return docs_list

    def get_retriever(self):
        return self.vectorstore.as_retriever(search_type="mmr", search_kwargs={"k": 3})