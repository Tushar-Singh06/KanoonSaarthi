import streamlit as st
from ingestion import PDFIngestor
from app_graph import PdfChat

st.set_page_config(page_title="Chat with your PDF", page_icon="🤖")

if "messages" not in st.session_state:
    st.session_state.messages = [{"role": "assistant", "content": "Time to talk about PDFs!"}]
    st.session_state.app = None

with st.sidebar:
    st.info("🤖 Provide your Groq API key. Get one free at https://console.groq.com")
    groq_key = st.text_input("Groq API Key", type="password")

    if len(groq_key) < 1:
        st.error("Please enter your Groq API key")
        chat_active = True
    else:
        chat_active = False

    st.divider()
    pdf_files = st.file_uploader("Upload PDFs", type=["pdf"], accept_multiple_files=True)

    def initialize_ingestor(pdf_files):
        retriever = PDFIngestor(pdfs=pdf_files).get_retriever()  # no api_key needed
        st.success("PDFs successfully uploaded")
        app = PdfChat(groq_key, retriever).graph
        st.success("ChatBot successfully initialized")
        return app

    if st.button("Initialize ChatBot", type="primary"):
        st.session_state.app = initialize_ingestor(pdf_files)

app = st.session_state.app

def generate_response(question):
    return app.invoke(input={"question": question})["response"]

for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

if question := st.chat_input(placeholder="Ask a question", disabled=chat_active):
    st.chat_message("user").markdown(question)
    st.session_state.messages.append({"role": "user", "content": question})
    response = generate_response(question)
    with st.chat_message("assistant"):
        st.markdown(response)
    st.session_state.messages.append({"role": "assistant", "content": response})