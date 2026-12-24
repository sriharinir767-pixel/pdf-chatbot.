import base64
from pathlib import Path
import streamlit as st
from agent import chat, make, TEXT_TOOLS, JSON_TOOLS
from rag import load_chunks

HERE = Path(__file__).parent
st.set_page_config(page_title="PageWise", page_icon=str(HERE / "logo.svg"), layout="wide")
LOGO = "data:image/svg+xml;base64," + base64.b64encode((HERE / "logo.svg").read_bytes()).decode()

st.markdown("""<style>
.stApp{background:#F3F6FA}
.block-container{max-width:100%;padding:3.5rem 1.5rem 1rem}
.brand{display:flex;align-items:center;gap:12px;font-size:1.7rem;font-weight:700;color:#14315C}
.brand img{width:44px}
.hero{text-align:center;padding:2rem 0 1rem}.hero img{width:84px}
.hero h1{color:#14315C;font-size:3rem;margin:0;padding:.3rem}.hero p{color:#52647D;font-size:1.15rem}
div[data-testid="stVerticalBlockBorderWrapper"]{background:#fff;border-radius:14px}
.stButton button{border-radius:10px;border:1px solid #CBD6E5}
.stButton button:hover{border-color:#0F8B8D;color:#0F8B8D}
[data-testid="stFileUploaderDropzone"]{border:2px dashed #2457A6;background:#fff;padding:2rem}
</style>""", unsafe_allow_html=True)

s = st.session_state
for name, default in [("chunks", []), ("messages", []), ("outputs", []), ("round", 0)]:
    s.setdefault(name, default)

# ---------- Upload screen ----------
if not s.chunks:
    st.markdown(f'<div class="hero"><img src="{LOGO}"><h1>PageWise</h1>'
                '<p>Turn your PDFs into answers, quizzes and study notes.</p></div>',
                unsafe_allow_html=True)
    _, mid, _ = st.columns([1, 2, 1])
    with mid:
        mode = st.radio("Upload", ["PDF files", "A whole folder"], horizontal=True)
        files = st.file_uploader("Drop your study material here", type="pdf",
                                 key=f"up{s.round}{mode}",
                                 accept_multiple_files=True if mode == "PDF files" else "directory")
        if files and st.button("Create my notebook", type="primary", width="stretch"):
            try:
                with st.spinner("Reading your PDFs"):
                    s.chunks = load_chunks(files)
            except Exception as e:
                st.error(f"Couldn't read a PDF: {e}")
            else:
                if s.chunks:
                    st.rerun()
                st.error("No text found. Scanned PDFs need OCR first.")
    st.stop()

# ---------- Workspace ----------
head, new = st.columns([5, 1], vertical_alignment="center")
head.markdown(f'<div class="brand"><img src="{LOGO}">PageWise</div>', unsafe_allow_html=True)
if new.button("New notebook", width="stretch"):
    s.chunks, s.messages, s.outputs, s.round = [], [], [], s.round + 1
    st.rerun()

left, centre, right = st.columns([1.1, 2.6, 1.6])

with left, st.container(border=True, height=680):
    st.subheader("Sources")
    names = list(dict.fromkeys(c["file"] for c in s.chunks))
    chosen = [n for n in names if st.checkbox(n, True, key=f"src{s.round}{n}")]
    active = [c for c in s.chunks if c["file"] in chosen]
    pages = len({(c["file"], c["page"]) for c in active})
    st.metric("Pages in use", pages)
    topic = st.text_input("Focus topic (optional)", placeholder="e.g. constructors")

quick = None
with centre, st.container(border=True, height=680):
    st.subheader("Chat")
    log = st.container(height=470, border=False)
    with log:
        if not s.messages:
            st.write("Ask anything about your sources, or start with one of these.")
            for q in ["What are the main ideas?", "Explain the hardest concept",
                      "Give me an example from the document"]:
                if st.button(q):
                    quick = q
        for m in s.messages:
            st.chat_message(m["role"]).markdown(m["content"])
    question = st.chat_input("Ask about your sources", disabled=not active) or quick
    if question and active:
        try:
            with st.spinner("Thinking"):
                answer, _ = chat(question, s.messages, active)
        except Exception as e:
            st.error(f"Request failed: {e}")
        else:
            s.messages += [{"role": "user", "content": question},
                           {"role": "assistant", "content": answer}]
            st.rerun()


def show(i, tool, data):
    if tool in TEXT_TOOLS:
        st.markdown(data)
        st.download_button("Download", data, f"{tool}.md", key=f"d{i}")
    elif tool == "Quiz":
        picks = [st.radio(x["q"], x["options"], index=None, key=f"q{s.round}-{i}-{n}")
                 for n, x in enumerate(data["items"])]
        if st.button("Check answers", key=f"c{i}"):
            score = 0
            for x, pick in zip(data["items"], picks):
                right_one = x["options"][x["answer"]]
                score += pick == right_one
                st.write(f"{'✅' if pick == right_one else '❌'} {right_one}. {x['why']}")
            st.success(f"Score: {score}/{len(picks)}")
    elif tool == "Flashcards":
        for x in data["items"]:
            with st.expander(x["q"]):
                st.write(x["a"])
    else:
        def clean(t):
            return str(t).replace("\\", "").replace('"', "'")
        dot = ['digraph{rankdir=LR;node[shape=box,style="rounded,filled",fillcolor="#E3F2F2"]']
        for b in data["branches"]:
            dot.append(f'"{clean(data["topic"])}"->"{clean(b["name"])}"')
            dot += [f'"{clean(b["name"])}"->"{clean(p)}"' for p in b["points"]]
        st.graphviz_chart("\n".join(dot) + "}")


with right, st.container(border=True, height=680):
    st.subheader("Studio")
    grid = st.columns(3)
    icons = ["📝", "📘", "🔑", "💡", "🎓", "🧭", "❓", "🗂️", "🧠"]
    for n, tool in enumerate([*TEXT_TOOLS, *JSON_TOOLS]):
        if grid[n % 3].button(f"{icons[n]} {tool}", width="stretch", disabled=not active):
            try:
                with st.spinner(f"Creating {tool.lower()}"):
                    s.outputs.append((tool, make(tool, active, topic)))
            except Exception as e:
                st.error(f"Couldn't create it, try again. {e}")
    for i in reversed(range(len(s.outputs))):
        tool, data = s.outputs[i]
        with st.expander(f"{tool} #{i + 1}", expanded=i == len(s.outputs) - 1):
            try:
                show(i, tool, data)
            except (KeyError, IndexError, TypeError):
                st.warning("The AI returned an incomplete result. Please create it again.")
