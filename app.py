
import streamlit as st
import numpy as np
import pandas as pd
import joblib
import requests
from sklearn.metrics.pairwise import cosine_similarity


# ==========================================
# PAGE CONFIGURATION
# ==========================================

st.set_page_config(
    page_title="AI Teaching Assistant",
    page_icon="🎓",
    layout="centered"
)


# ==========================================
# CUSTOM UI DESIGN
# ==========================================

st.markdown("""
<style>

.stApp {
    background: linear-gradient(
        135deg,
        #0f172a 0%,
        #17143a 50%,
        #111827 100%
    );
    color: #f8fafc;
}

.block-container {
    max-width: 1000px;
    padding-top: 2rem;
    padding-bottom: 3rem;
}

h1, h2, h3 {
    color: #e0e7ff;
}

[data-testid="stChatMessage"] {
    background: rgba(255,255,255,0.06);
    border: 1px solid rgba(167,139,250,0.25);
    border-radius: 18px;
    padding: 18px;
    margin-bottom: 15px;
}

[data-testid="stChatInput"] {
    border: 1px solid #818cf8;
    border-radius: 18px;
    background: #1e1b3a;
}

[data-testid="stChatInput"]:focus-within {
    border-color: #c084fc;
    box-shadow: 0 0 15px rgba(192,132,252,0.3);
}

[data-testid="stExpander"] {
    background: rgba(99,102,241,0.10);
    border: 1px solid rgba(129,140,248,0.3);
    border-radius: 14px;
}

[data-testid="stDataFrame"] {
    border: 1px solid #6366f1;
    border-radius: 12px;
}

.stButton button {
    background: linear-gradient(90deg,#6366f1,#a855f7);
    color: white;
    border: none;
    border-radius: 12px;
}

hr {
    border-color: rgba(167,139,250,0.25);
}

::-webkit-scrollbar {
    width: 7px;
}

::-webkit-scrollbar-thumb {
    background: #6366f1;
    border-radius: 10px;
}

header[data-testid="stHeader"] {
    background: transparent;
}

</style>
""", unsafe_allow_html=True)


# ==========================================
# HEADER
# ==========================================

st.html("""
<div style="text-align:center; padding:15px 0 30px 0;">

    <div style="font-size:60px;">🎓</div>

    <h1 style="
        font-size:42px;
        font-weight:800;
        background:linear-gradient(90deg,#60a5fa,#a78bfa,#f472b6);
        -webkit-background-clip:text;
        -webkit-text-fill-color:transparent;
        margin:0;
    ">
        AI Teaching Assistant
    </h1>

    <p style="color:#cbd5e1;font-size:17px;margin-top:12px;">
        Your Personal AI-Powered Learning Companion
    </p>

    <div style="
        display:inline-block;
        background:rgba(99,102,241,0.15);
        border:1px solid rgba(167,139,250,0.4);
        border-radius:30px;
        padding:9px 22px;
        color:#c4b5fd;
        font-size:13px;
        margin-top:10px;
    ">
        ✨ Powered by RAG + Llama 3.2 + BGE-M3
    </div>

</div>
""")


# ==========================================
# LOAD EXISTING EMBEDDINGS
# ==========================================

@st.cache_resource
def load_data():
    return joblib.load("embeddings.joblib")


try:
    df = load_data()

except Exception as e:
    st.error(f"Could not load embeddings.joblib: {e}")
    st.stop()


# ==========================================
# TIMESTAMP CONVERSION
# ==========================================

def format_time(seconds):

    seconds = int(float(seconds))

    minutes = seconds // 60
    seconds = seconds % 60

    return f"{minutes:02d}:{seconds:02d}"


# ==========================================
# CREATE QUESTION EMBEDDING
# ==========================================

def create_embedding(text):

    r = requests.post(
        "http://localhost:11434/api/embeddings",
        json={
            "model": "bge-m3",
            "prompt": text
        },
        timeout=120
    )

    r.raise_for_status()

    data = r.json()

    if "embedding" not in data:
        raise Exception("Could not generate embedding.")

    return data["embedding"]


# ==========================================
# GENERATE LLM RESPONSE
# ==========================================

def inference(prompt):

    r = requests.post(
        "http://localhost:11434/api/generate",
        json={
            "model": "llama3.2",
            "prompt": prompt,
            "stream": False
        },
        timeout=300
    )

    r.raise_for_status()

    return r.json()["response"]


# ==========================================
# RAG QUESTION ANSWERING
# ==========================================

def get_answer(question):

    # Generate question embedding
    question_embedding = create_embedding(question)

    # Calculate cosine similarity
    similarities = cosine_similarity(
        np.vstack(df["embedding"]),
        [question_embedding]
    ).flatten()

    # Retrieve top 5 matching chunks
    top_results = 5

    max_indx = similarities.argsort()[::-1][:top_results]

    new_df = df.iloc[max_indx].copy()

    # Convert timestamps into MM:SS
    new_df["start"] = new_df["start"].apply(format_time)
    new_df["end"] = new_df["end"].apply(format_time)

    # Prepare context
    context = new_df[
        ["title", "number", "start", "end", "text"]
    ].to_json(orient="records")

    # RAG prompt
    prompt = f"""
You are an AI Teaching Assistant teaching a basic AI course.

Use ONLY the following retrieved video chunks to answer
the student's question.

VIDEO CONTEXT:
{context}

STUDENT QUESTION:
{question}

INSTRUCTIONS:

1. Give a clear and simple explanation.
2. Structure your answer using Markdown headings.
3. Explain the concept properly.
4. Mention the relevant video number and video title.
5. ALWAYS display timestamps in MM:SS format (minutes:seconds).
6. Never display raw seconds.
7. Explain what the student should watch at those timestamps.
8. Use only the timestamps provided in the video context.
9. Do not invent information or timestamps.
10. If the question is unrelated to the AI course,
    politely say you can only answer questions related to the course.
11. If the retrieved context is insufficient,
    clearly mention that the available videos do not provide
    enough information.

Use this output structure:

## Answer

Explain the concept.

## Where to Learn

Mention the relevant video and its title.

## Important Timestamps

Mention timestamps in MM:SS format and explain
what is discussed there.

## Recommendation

Briefly guide the student on what to watch.

"""

    # Generate answer using Llama 3.2
    answer = inference(prompt)

    return answer, new_df


# ==========================================
# CHAT SESSION
# ==========================================

if "messages" not in st.session_state:
    st.session_state.messages = []


# ==========================================
# WELCOME SECTION
# ==========================================

if not st.session_state.messages:

    st.html("""
    <div style="
        background:linear-gradient(
            120deg,
            rgba(99,102,241,0.20),
            rgba(168,85,247,0.16)
        );
        border:1px solid rgba(167,139,250,0.35);
        border-radius:20px;
        padding:25px;
        margin:10px 0 25px 0;
    ">

        <h3 style="color:#c4b5fd;margin-top:0;">
            👋 Welcome, Learner!
        </h3>

        <p style="color:#e2e8f0;line-height:1.7;">
            I'm your AI Teaching Assistant. Ask me anything
            about your AI course videos.
        </p>

        <div style="
            background:rgba(15,23,42,0.4);
            padding:15px;
            border-radius:12px;
            margin-top:15px;
        ">

            <p style="color:#93c5fd;margin:0;">
                💡 What I can help you with:
            </p>

            <p style="color:#cbd5e1;margin:8px 0 0 0;">
                📚 Understand difficult concepts
                <br>
                🎯 Find relevant video explanations
                <br>
                ⏱️ Locate important timestamps
                <br>
                🧠 Learn through contextual AI answers
            </p>

        </div>

    </div>
    """)


# ==========================================
# DISPLAY CHAT HISTORY
# ==========================================

for message in st.session_state.messages:

    with st.chat_message(message["role"]):

        st.markdown(message["content"])

        if "sources" in message:

            with st.expander("📚 View Retrieved Video Chunks"):

                st.dataframe(
                    message["sources"],
                    use_container_width=True
                )


# ==========================================
# QUESTION INPUT
# ==========================================

question = st.chat_input(
    "💬 Ask something about your AI course..."
)


# ==========================================
# PROCESS QUESTION
# ==========================================

if question:

    # Display user question
    st.session_state.messages.append({
        "role": "user",
        "content": question
    })

    with st.chat_message("user"):
        st.markdown(question)

    # Generate AI response
    with st.chat_message("assistant"):

        with st.spinner(
            "🔍 Searching videos and generating your answer..."
        ):

            try:

                answer, sources = get_answer(question)

                # Display answer
                st.markdown(answer)

                # Display retrieved chunks
                with st.expander("📚 View Retrieved Video Chunks"):

                    st.dataframe(
                        sources[
                            ["title", "number", "start", "end", "text"]
                        ],
                        use_container_width=True
                    )

                # Save conversation
                st.session_state.messages.append({
                    "role": "assistant",
                    "content": answer,
                    "sources": sources[
                        ["title", "number", "start", "end", "text"]
                    ].to_dict("records")
                })

            except Exception as e:

                st.error(f"Something went wrong: {e}")


# ==========================================
# FOOTER
# ==========================================

st.html("""
<div style="
    text-align:center;
    padding:30px 0 10px 0;
    margin-top:35px;
    border-top:1px solid rgba(167,139,250,0.25);
">

    <div style="font-size:25px;margin-bottom:8px;">
        🎓
    </div>

    <p style="
        color:#c4b5fd;
        font-size:15px;
        font-weight:600;
        margin:0;
    ">
        AI Teaching Assistant
    </p>

    <p style="color:#94a3b8;font-size:12px;margin-top:8px;">
        Built with Retrieval Augmented Generation (RAG),
        Ollama and Streamlit.
    </p>

    <p style="color:#64748b;font-size:11px;">
        Learn Smarter. Explore Deeper. ✨
    </p>

</div>
""")
