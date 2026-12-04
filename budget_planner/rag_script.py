from langchain_community.document_loaders import TextLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_openai.embeddings import OpenAIEmbeddings
from langchain_community.vectorstores import FAISS
from dotenv import load_dotenv
from pathlib import Path
from langchain_community.document_loaders import TextLoader

load_dotenv()

summary_dir = Path("C:\\Kanika\\Personal_Finance_Assistant\\spending_summaries")
documents = []

for path in summary_dir.glob("*.json"):
    loader = TextLoader(str(path))
    documents.extend(loader.load())


splitter = RecursiveCharacterTextSplitter(chunk_size=500, chunk_overlap=50)
document_chunks = splitter.split_documents(documents)

embeddings = OpenAIEmbeddings()
vector_store = FAISS.from_documents(document_chunks, embeddings)


retriever = vector_store.as_retriever(
	 search_type="similarity",
        search_kwargs={"k": 3}
	)


def retrieve_spending_summary(query: str) -> str:
    """
    Retrieve relevant information from the spending summary based on the user's query.
    """
    relevant_docs = retriever.invoke(query)
    return "\n".join([doc.page_content for doc in relevant_docs])



