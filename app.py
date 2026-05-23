import streamlit as st
from PyPDF2 import PdfReader
import anthropic
import json

st.set_page_config(page_title="GIS Assistant", page_icon="🗺️")
st.title("🗺️ GIS Document Assistant")

col1, col2 = st.columns([1, 5])
with col1:
    lang = st.radio("Language", ["EN", "AR"], horizontal=True, label_visibility="collapsed")

arabic = lang == "AR"

labels = {
    "upload":        "ارفع ملف PDF" if arabic else "Upload PDF",
    "api_key":       "Anthropic API Key",
    "loaded":        "تم تحميل {} صفحة" if arabic else "Loaded {} pages",
    "chunks":        "عدد الأجزاء: {}" if arabic else "Chunks: {}",
    "questions":     "عدد الأسئلة: {}" if arabic else "Questions asked: {}",
    "export":        "تصدير المحادثة" if arabic else "Export chat",
    "download":      "تحميل" if arabic else "Download",
    "input":         "اكتب سؤالك..." if arabic else "Ask a question...",
    "no_key":        "أدخل API Key أولاً" if arabic else "Enter your API Key first",
    "no_pdf":        "ارفع ملف PDF أولاً" if arabic else "Upload a PDF first",
    "pages":         "صفحات: {}" if arabic else "Pages: {}",
    "thinking":      "جاري التفكير..." if arabic else "Thinking...",
    "subtitle":      "ارفع PDF واسأل عنه" if arabic else "Upload a PDF and ask questions about it",
    "suggest_title": "أسئلة مقترحة:" if arabic else "Suggested questions:",
}

st.caption(labels["subtitle"])

api_key       = st.sidebar.text_input(labels["api_key"], type="password")
uploaded_file = st.sidebar.file_uploader(labels["upload"], type="pdf")


def read_pdf(file):
    reader = PdfReader(file)
    pages = []
    for i, page in enumerate(reader.pages):
        text = page.extract_text()
        if text:
            pages.append({"page": i + 1, "text": text})
    return pages


def make_chunks(pages, size=300):
    chunks = []
    for p in pages:
        words = p["text"].split()
        for i in range(0, len(words), size):
            chunk = " ".join(words[i:i + size])
            chunks.append({"page": p["page"], "text": chunk})
    return chunks


def find_chunks(question, chunks, top=4):
    q_words = question.lower().split()
    results = []
    for c in chunks:
        score = sum(1 for w in q_words if w in c["text"].lower())
        if score > 0:
            results.append((score, c))
    results.sort(reverse=True)
    return [c for _, c in results[:top]]


def ask_claude(question, chunks, api_key, arabic):
    context = "\n\n".join(f"Page {c['page']}:\n{c['text']}" for c in chunks)
    system  = (
        "أنت مساعد GIS. أجب على السؤال بالعربية بناءً على النص المعطى فقط."
        if arabic else
        "You are a GIS assistant. Answer the question in English using only the provided text."
    )
    client   = anthropic.Anthropic(api_key=api_key)
    response = client.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=800,
        system=system,
        messages=[
            {"role": "user", "content": f"Text:\n{context}\n\nQuestion: {question}"}
        ]
    )
    return response.content[0].text


if "chat" not in st.session_state:
    st.session_state.chat = []

if "chunks" not in st.session_state:
    st.session_state.chunks = []

if uploaded_file:
    if not st.session_state.chunks:
        pages = read_pdf(uploaded_file)
        st.session_state.chunks = make_chunks(pages)
        st.sidebar.success(labels["loaded"].format(len(pages)))

    st.sidebar.write(labels["chunks"].format(len(st.session_state.chunks)))
    st.sidebar.write(labels["questions"].format(len(st.session_state.chat) // 2))

    if st.sidebar.button(labels["export"]):
        data = json.dumps(st.session_state.chat, ensure_ascii=False, indent=2)
        st.sidebar.download_button(labels["download"], data, "chat.json", "application/json")

suggestions_ar = [
    "عم يتحدث هذا الملف؟",
    "ما أهم المفاهيم الواردة في المستند؟",
    "لخص محتوى الملف في نقاط",
]
suggestions_en = [
    "What is this document about?",
    "What are the main concepts in this document?",
    "Summarize the document in bullet points",
]
suggestions = suggestions_ar if arabic else suggestions_en

if st.session_state.chunks:
    st.write(labels["suggest_title"])
    cols = st.columns(3)
    for i, s in enumerate(suggestions):
        if cols[i].button(s, use_container_width=True):
            st.session_state["pending"] = s

for msg in st.session_state.chat:
    with st.chat_message(msg["role"]):
        st.write(msg["content"])
        if msg.get("sources"):
            st.caption(labels["pages"].format(", ".join(str(p) for p in msg["sources"])))

question = st.session_state.pop("pending", None) or st.chat_input(labels["input"])

if question:
    if not api_key:
        st.warning(labels["no_key"])
    elif not st.session_state.chunks:
        st.warning(labels["no_pdf"])
    else:
        with st.chat_message("user"):
            st.write(question)
        st.session_state.chat.append({"role": "user", "content": question})

        relevant = find_chunks(question, st.session_state.chunks)
        with st.chat_message("assistant"):
            with st.spinner(labels["thinking"]):
                answer = ask_claude(question, relevant, api_key, arabic)
            st.write(answer)
            pages = sorted(set(c["page"] for c in relevant))
            st.caption(labels["pages"].format(", ".join(str(p) for p in pages)))

        st.session_state.chat.append({
            "role": "assistant",
            "content": answer,
            "sources": pages
        })
        st.rerun()
