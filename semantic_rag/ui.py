"""Local-only Streamlit client. Run via python -m semantic_rag.demo."""
import json
import os
import uuid
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

import streamlit as st


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def submit(question: str, mode: str, count: int, ask: bool) -> dict:
    port = int(os.environ["RAG_PORT"])
    endpoint = "ask" if ask else "search"
    headers = {"Authorization": "Bearer " + os.environ["RAG_LOCAL_TOKEN"],
               "Content-Type": "application/json", "X-Request-ID": uuid.uuid4().hex}
    body = json.dumps(dict(query=question, mode=mode, top_k=count)).encode()
    req = Request(f"http://127.0.0.1:{port}/v2/{endpoint}", data=body, headers=headers)
    try:
        with build_opener(ProxyHandler({}), NoRedirect()).open(req, timeout=30) as response:
            return json.load(response)
    except HTTPError as exc:
        with exc:
            return {"code": f"HTTP {exc.code}"}
    except (URLError, TimeoutError):
        return {"code": "LOCAL_SERVICE_UNAVAILABLE"}


st.set_page_config(page_title="Evidence desk", layout="wide")
st.title("Enterprise Knowledge Assistant")
session = os.getenv("RAG_SESSION")
if session == "official":
    st.warning("OpenAI · Approved synthetic queries only · Metered session")
else:
    st.caption("Offline demo · Synthetic documents · Simulated embeddings and answers · $0")
    st.info("离线模拟 · 仅限合成资料。试试 recovery checklist、最小权限、退款进度在哪里看？")
with st.form("search"):
    if session in ("official", "simulated"):
        from semantic_rag.cases import QUESTIONS
        question = st.selectbox("Approved question / 合成问题", QUESTIONS)
    else:
        question = st.text_input("Question / 问题", "recovery checklist", max_chars=500)
    left, middle, right = st.columns(3)
    mode = left.selectbox("Retrieval", ["hybrid", "keyword", "semantic"])
    count = middle.slider("Top K", 1, 3, 3)
    ask = right.checkbox("Answer with evidence", value=True)
    if st.form_submit_button("Search / 查询", type="primary"):
        st.session_state["last"] = (mode, submit(question, mode, count, ask))

if "last" in st.session_state:
    selected, result = st.session_state["last"]
    st.text(result["code"])
    if "results" in result:
        st.caption(f"{selected} · {result['elapsed_ms']} ms · "
                   f"query embedding: {result['embedding_called']} · "
                   f"backend: {'simulation' if result['offline'] else 'OpenAI'} · generation: {result['generation_called']}")
        if result["message"]:
            st.text(result["message"])
        for claim in result["claims"]:
            st.text(claim["text"])
            st.text("Citations: " + ", ".join(e["id"] for e in claim["evidence"]))
        for hit in result["results"]:
            source = hit["source"]
            with st.expander(f"Evidence {hit['id']}", expanded=True):
                st.text(f"{source['path']} · chunk {source['chunk_id']} · "
                        f"lines {source['start_line']}–{source['end_line']} · "
                        f"chars [{source['start_char']}, {source['end_char']})")
                st.text(f"Keyword rank {hit['keyword_rank']} · Vector rank "
                        f"{hit['semantic_rank']} · Score {hit['score']:.5f}")
                st.text(source["text"])
