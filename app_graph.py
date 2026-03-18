from langgraph.graph import StateGraph, END
from langchain_groq import ChatGroq
from typing import TypedDict, List
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import PromptTemplate
from langchain_community.chat_message_histories import ChatMessageHistory
from langchain_core.chat_history import BaseChatMessageHistory

from router import route, RouteQuery
from ingestion import PDFIngestor


class GraphState(TypedDict):
    question: str
    response: str
    documents: List[str]


class PdfChat:
    def __init__(self, api_key, retriever):
        self.model = ChatGroq(api_key=api_key, model="llama-3.1-8b-instant", temperature=0)
        builder = StateGraph(GraphState)
        builder.add_node("retrieve", self.retrieve_node)
        builder.add_node("boost_question", self.boost_question)
        builder.add_node("structer_document", self.structer_document)
        builder.add_node("generate_with_rag", self.generate_with_doc)
        builder.add_node("generate", self.generate_wo_doc)

        builder.set_entry_point("boost_question")
        builder.add_conditional_edges(
            "boost_question",
            self.decide_retrieve,
            {
                "retrieve": "retrieve",
                "generate": "generate"
            }
        )
        builder.add_edge("retrieve", "structer_document")
        builder.add_edge("structer_document", "generate_with_rag")
        builder.add_edge("generate_with_rag", END)
        builder.add_edge("generate", END)

        self.retriever = retriever
        self.graph = builder.compile()
        self.memory = [] 

    def decide_retrieve(self, state: GraphState):
        question = state["question"]
        memory = self.memory 
        source: RouteQuery = route(self.model, memory).invoke({"question": question})
        if source.datasource == "vectorstore":
            return "retrieve"
        else:
            return "generate"

    def boost_question(self, state: GraphState):
        question = state["question"]
        memory = self.memory 
        prompt = """You are an assistant in a question-answering tasks.
                    You have to boost the question to help search in vectorstore.
                    Don't make up random names.
                    Return a better structured question for vectorstore search, but don't make it longer.
                    Conversation history: {memory}
                    Question: {question}
                """
        prompt = PromptTemplate.from_template(prompt)
        chain = prompt | self.model | StrOutputParser()
        question = chain.invoke({"question": question, "memory": memory})
        return {"question": question}

    def retrieve_node(self, state: GraphState):
        question = state["question"]
        documents = self.retriever.invoke(question)
        if not documents:
            return {"response": "I couldn't find any relevant documents. Can you please rephrase your question?"}
        return {"documents": documents}

    def structer_document(self, state: GraphState):
        documents = state["documents"]
        question = state["question"]
        documents = [doc.page_content for doc in documents]
        prompt = """You are an expert assistant for question-answering tasks. 
                    Restructure the documents keeping only knowledge relevant to the question.
                    Don't make up random names.
                    Return a better structured document for better understanding.
                    Documents: {documents}
                    Question: {question}
                """
        prompt = PromptTemplate.from_template(prompt)
        chain = prompt | self.model | StrOutputParser()
        document = chain.invoke({"question": question, "documents": documents})
        return {"documents": document}

    def generate_with_doc(self, state: GraphState):
        documents = state["documents"]
        question = state["question"]
        memory = self.memory 
        prompt = """You are an expert assistant for question-answering tasks. 
                    Use the provided documents as context to answer the question. 
                    If the answer is not in the context, respond with 'I don't know.'
                    Keep your answer to three sentences maximum.
                    Conversation history: {memory}
                    Context: {context}
                    Question: {question}
                    Answer:
                """
        prompt = PromptTemplate.from_template(prompt)
        chain = prompt | self.model | StrOutputParser()
        response = chain.invoke({"memory": memory, "question": question, "context": documents})
        self.memory.append({"input": question, "output": response})
        return {"response": response}

    def generate_wo_doc(self, state: GraphState):
        question = state["question"]
        memory = self.memory 
        prompt = """You are an assistant for question-answering tasks. 
                    If you don't know the answer, just say that you don't know.
                    Use three sentences maximum and keep the answer concise.
                    Conversation history: {memory}
                    Question: {question}
                """
        prompt = PromptTemplate.from_template(prompt)
        chain = prompt | self.model | StrOutputParser()
        response = chain.invoke({"memory": memory, "question": question})
        self.memory.append({"input": question, "output": response})
        return {"response": response}