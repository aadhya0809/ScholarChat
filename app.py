
import time
import re
import logging

logging.basicConfig(level=logging.INFO)


import streamlit as st


def render_content(body, unsafe_allow_html=False):
    if unsafe_allow_html:
        return st.html(body)

    return st.markdown(body)


from pdf_processor import (
    KIND_LABELS,
    MAX_FILE_MB,
    MAX_PAGES,
    SUPPORTED_EXTENSIONS,
    chunk_pages,
    extract_pages
)

from rag import (
    build_index,
    generate_answer,
    search,
    NOT_FOUND
)


# ==========================================
# APPLICATION SETTINGS
# ==========================================

DEVELOPER = "Aadhya"
FEEDBACK_URL = ""
GITHUB_URL = ""

MAX_REQUESTS = 30

SUMMARY = "Summarise this document."

ACTIONS = [
    SUMMARY,
    "Explain the research objectives.",
    "Identify the methodology.",
    "Extract the key findings.",
    "Identify the limitations.",
]

ACTION_LABELS = [
    "Summarise document",
    "Research objectives",
    "Identify methodology",
    "Key findings",
    "Identify limitations",
]

ACTION_ICONS = [
    ":material/description:",
    ":material/target:",
    ":material/account_tree:",
    ":material/analytics:",
    ":material/search:",
]


st.set_page_config(
    page_title="ScholarChat",
    page_icon="📖",
    layout="wide"
)

st.session_state.setdefault("uploader_key", 0)
st.session_state.setdefault("requests", 0)


# ==========================================
# WEBSITE DESIGN AND COLOUR PALETTE
# ==========================================

render_content("""
<style>

/* ---------- Colour palette ---------- */

:root {
    --powder-blue: #99CDD8;
    --soft-mint: #DAEBE3;
    --warm-cream: #FDE8D3;
    --pastel-peach: #F3C3B2;
    --light-sage: #CFD6C4;
    --deep-sage: #657166;
    --background: #FFFCF8;
    --text-dark: #303D35;
    --text-muted: #526057;
    --professional-font: "Avenir Next", "Segoe UI",
                         Helvetica, Arial, sans-serif;
}


/* ---------- Main background ---------- */

.stApp,
[data-testid="stAppViewContainer"],
[data-testid="stMain"] {
    background-color: var(--background);
    color: var(--text-dark);
}

[data-testid="stHeader"] {
    background-color: var(--background);
}

.block-container {
    max-width: 1100px;
    padding-top: 3rem;
    padding-bottom: 3rem;
}


/* ---------- Professional typography ---------- */

html, body, .stApp,
h1, h2, h3, h4, h5, h6,
p, li, label, button,
input, textarea,
[data-testid="stMarkdownContainer"],
[data-testid="stCaptionContainer"] {
    font-family: var(--professional-font) !important;
}

p, li {
    font-size: 0.96rem;
    line-height: 1.75;
    color: var(--text-dark);
}

h1, h2, h3, h4 {
    color: var(--text-dark);
    font-weight: 600;
    letter-spacing: -0.025em;
}

[data-testid="stCaptionContainer"] p {
    font-size: 0.8rem;
    color: var(--text-muted);
}

[data-testid="stText"],
[data-testid="stText"] pre {
    font-family: var(--professional-font) !important;
    color: var(--text-dark);
    white-space: pre-wrap !important;
    overflow-wrap: anywhere;
}


/* ---------- Main ScholarChat header ---------- */

.scholar-header {
    background: linear-gradient(
        115deg,
        #657166 0%,
        #78877A 100%
    );

    padding: 2rem 2.2rem;
    border-radius: 20px;
    margin-bottom: 1rem;

    box-shadow:
        0 5px 18px rgba(65, 82, 69, 0.10);
}

.scholar-brand {
    font-family: Georgia, "Times New Roman", serif;
    font-size: 2.7rem;
    font-weight: 500;
    letter-spacing: -1.5px;
    line-height: 1.2;
    color: #FFFFFF;
}

.scholar-tagline {
    font-family: var(--professional-font);
    font-size: 0.95rem;
    letter-spacing: 0.3px;
    color: #F1F6F0;
    margin-top: 0.6rem;
}

.scholar-label {
    font-family: var(--professional-font);
    font-size: 0.68rem;
    letter-spacing: 2px;
    font-weight: 600;
    color: #DAEBE3;
    margin-bottom: 0.7rem;
}


/* ---------- Sidebar ---------- */

[data-testid="stSidebar"] {
    background-color: var(--soft-mint);
    border-right: 1px solid var(--light-sage);
}

[data-testid="stSidebarContent"] {
    background-color: var(--soft-mint);
}

[data-testid="stSidebar"] h2 {
    font-size: 1.35rem;
    font-weight: 600;
}

[data-testid="stSidebar"] h3 {
    font-size: 1rem;
    font-weight: 600;
}


/* ---------- PDF upload area ---------- */

[data-testid="stFileUploaderDropzone"] {
    background-color: #F6FAF5;
    border: 1.5px dashed #9EAD9C;
    border-radius: 15px;
}

[data-testid="stFileUploader"] button {
    border-radius: 10px;
}


/* ---------- Document information card ---------- */

.document-card {
    background-color: #F5F9F3;
    border: 1px solid #BCC9B9;
    border-radius: 15px;
    padding: 1rem;
    margin-top: 0.8rem;
    margin-bottom: 1rem;
}

.document-label {
    color: var(--text-muted);
    font-size: 0.65rem;
    font-weight: 600;
    letter-spacing: 1.5px;
    margin-bottom: 0.5rem;
}

.document-name {
    color: var(--text-dark);
    font-weight: 600;
    font-size: 0.92rem;
    overflow-wrap: anywhere;
}

.document-details {
    color: var(--text-muted);
    font-size: 0.8rem;
    margin-top: 0.4rem;
}

.document-status {
    color: #405E46;
    background-color: var(--soft-mint);
    border-radius: 20px;
    display: inline-block;
    font-size: 0.72rem;
    font-weight: 600;
    padding: 0.3rem 0.7rem;
    margin-top: 0.7rem;
}


/* ---------- Research action buttons ---------- */

[data-testid="stSidebar"] .stButton button {
    width: 100%;
    background-color: var(--light-sage);
    color: var(--text-dark);
    border: 1px solid #B9C5B6;
    border-radius: 11px;

    min-height: 2.8rem;

    font-size: 0.85rem;
    font-weight: 500;

    justify-content: flex-start;
    padding: 0.65rem 0.9rem;

    transition:
        background-color 0.2s ease,
        border-color 0.2s ease;
}

[data-testid="stSidebar"] .stButton button:hover {
    background-color: var(--powder-blue);
    border-color: var(--deep-sage);
    color: var(--text-dark);
}

[data-testid="stSidebar"] .stButton button:focus-visible {
    outline: 2px solid var(--deep-sage);
    outline-offset: 2px;
}


/* ---------- Chat messages ---------- */

[data-testid="stChatMessage"] {
    border-radius: 17px;
    padding: 1.2rem 1.3rem;
    margin-bottom: 0.7rem;
}

/* User messages */

[data-testid="stChatMessage"]:has(
    [data-testid="stChatMessageAvatarUser"]
) {
    background-color: var(--pastel-peach);
    border: 1px solid #E9B6A4;
}

/* AI messages */

[data-testid="stChatMessage"]:has(
    [data-testid="stChatMessageAvatarAssistant"]
) {
    background-color: #FFF3E6;
    border: 1px solid var(--warm-cream);
}

[data-testid="stChatMessageAvatarAssistant"] {
    background-color: var(--deep-sage);
    color: white;
}

[data-testid="stChatMessageAvatarUser"] {
    background-color: #AD7864;
    color: white;
}

[data-testid="stChatMessageContent"] p {
    font-size: 0.95rem;
    line-height: 1.8;
}

[data-testid="stChatMessageContent"] strong {
    font-weight: 650;
    color: var(--text-dark);
}


/* ---------- Single References box ---------- */

[data-testid="stExpander"] details {
    background-color: #F3F7F0;
    border: 1px solid #B8C6B6;
    border-radius: 12px;
    overflow: hidden;
}

[data-testid="stExpander"] summary {
    background-color: #E7EEE2;
    color: var(--text-dark);
    padding: 0.85rem 1rem;
    font-size: 0.9rem;
    font-weight: 600;

    transition: background-color 0.2s ease;
}

[data-testid="stExpander"] summary:hover {
    background-color: var(--light-sage);
}


/* ---------- Horizontal reference page boxes ---------- */

[data-testid="stTabs"] [role="tablist"] {
    display: flex;
    gap: 0.5rem;

    overflow-x: auto;
    padding-top: 0.5rem;
    padding-bottom: 0.6rem;
}

[data-testid="stTabs"] [role="tab"] {
    background-color: var(--soft-mint);

    border: 1px solid #B9C5B6;
    border-radius: 9px;

    padding: 0.5rem 0.9rem;

    color: var(--text-dark);
    font-size: 0.82rem;
    font-weight: 500;

    white-space: nowrap;
    flex-shrink: 0;

    transition: background-color 0.2s ease;
}

[data-testid="stTabs"] [role="tab"]:hover {
    background-color: var(--light-sage);
}

[data-testid="stTabs"] [role="tab"][aria-selected="true"] {
    background-color: var(--powder-blue);
    border-color: var(--deep-sage);

    color: var(--text-dark);
    font-weight: 650;
}

[data-testid="stTabs"] [role="tab"]:focus-visible {
    outline: 2px solid var(--deep-sage);
    outline-offset: 2px;
}

/* Remove the default tab underline */

[data-baseweb="tab-highlight"] {
    display: none;
}

[data-baseweb="tab-border"] {
    display: none;
}


/* ---------- Reference source text ---------- */

.reference-text {
    font-family: var(--professional-font);
    font-size: 0.86rem;
    line-height: 1.8;

    color: var(--text-dark);

    white-space: pre-wrap;
    overflow-wrap: anywhere;
}

.reference-citation {
    display: inline-block;
    background-color: var(--soft-mint);
    color: var(--text-dark);

    border-radius: 6px;
    padding: 0.25rem 0.6rem;

    font-size: 0.75rem;
    font-weight: 600;

    margin-bottom: 0.6rem;
}


/* ---------- Chat input ---------- */

[data-testid="stBottom"] {
    background-color: var(--background);
}

[data-testid="stChatInput"] {
    background-color: #FFFFFF;
    border-radius: 15px;
}

[data-testid="stChatInput"] [data-baseweb="textarea"] {
    background-color: #FFFFFF;
    border-radius: 15px;
    border: 1px solid #B8C6B6;
}

[data-testid="stChatInput"] textarea {
    font-family: var(--professional-font) !important;
    color: var(--text-dark);
    background-color: #FFFFFF;
    font-size: 0.92rem;
}

[data-testid="stChatInput"] textarea::placeholder {
    color: #657166;
}

[data-testid="stChatInput"] button {
    background-color: var(--deep-sage);
    border-radius: 9px;
    color: #FFFFFF;
}

[data-testid="stChatInput"] button:hover {
    background-color: #4E6052;
}

[data-testid="stChatInput"] button:disabled {
    background-color: var(--light-sage);
    color: var(--deep-sage);
}


/* ---------- Welcome screen ---------- */

.welcome-card {
    background-color: #F2F6EF;
    border: 1px solid var(--light-sage);
    border-radius: 20px;
    padding: 2rem;
    margin-top: 1.2rem;
}

.welcome-heading {
    font-family: Georgia, "Times New Roman", serif;
    font-size: 1.8rem;
    color: var(--text-dark);
    margin-bottom: 0.8rem;
}

.welcome-description {
    font-size: 0.95rem;
    line-height: 1.8;
    color: var(--text-muted);
}

.feature-card {
    background-color: #FFFFFF;
    border: 1px solid var(--light-sage);
    border-radius: 13px;
    padding: 1.2rem;
    min-height: 140px;
}

.feature-number {
    font-size: 0.72rem;
    font-weight: 650;
    letter-spacing: 1.5px;
    color: var(--deep-sage);
}

.feature-title {
    font-size: 1rem;
    font-weight: 600;
    color: var(--text-dark);
    margin-top: 0.5rem;
    margin-bottom: 0.4rem;
}

.feature-description {
    font-size: 0.83rem;
    line-height: 1.6;
    color: var(--text-muted);
}


/* ---------- Dividers ---------- */

hr {
    border-color: var(--light-sage);
}


/* ---------- Research tools (main page) ---------- */

.st-key-research_tools {
    flex-wrap: wrap;
    gap: 0.6rem;
}

.st-key-research_tools .stButton button {
    background-color: var(--light-sage);
    color: var(--text-dark);
    border: 1px solid #B9C5B6;
    border-radius: 11px;
    min-height: 2.8rem;
    font-size: 0.85rem;
    font-weight: 500;
    padding: 0.65rem 0.9rem;
    transition:
        background-color 0.2s ease,
        border-color 0.2s ease;
}

.st-key-research_tools .stButton button:hover {
    background-color: var(--powder-blue);
    border-color: var(--deep-sage);
    color: var(--text-dark);
}

.st-key-research_tools .stButton button:focus-visible {
    outline: 2px solid var(--deep-sage);
    outline-offset: 2px;
}

.st-key-doc_actions {
    flex-wrap: wrap;
    gap: 0.5rem;
    margin-top: 0.4rem;
}

.st-key-doc_actions .stButton button {
    background-color: transparent;
    color: var(--text-muted);
    border: 1px solid #C9D3C6;
    border-radius: 10px;
    font-size: 0.8rem;
}

.st-key-doc_actions .stButton button:hover {
    background-color: var(--soft-mint);
    border-color: var(--deep-sage);
    color: var(--text-dark);
}


/* ---------- Mobile responsiveness ---------- */

@media (max-width: 640px) {

    .block-container {
        padding-left: 1rem;
        padding-right: 1rem;
        padding-top: 2.5rem;
    }

    .scholar-header {
        padding: 1.4rem;
        border-radius: 15px;
    }

    .scholar-brand {
        font-size: 2rem;
    }

    .scholar-tagline {
        font-size: 0.85rem;
    }

    .welcome-card {
        padding: 1.3rem;
    }

    [data-testid="stChatMessage"] {
        padding: 0.8rem;
    }

    /* Research tools: two tappable buttons per row on phones */

    .st-key-research_tools [data-testid="stElementContainer"] {
        flex: 1 1 calc(50% - 0.6rem);
    }

    .st-key-research_tools .stButton button {
        width: 100%;
        justify-content: flex-start;
    }
}

</style>
""", unsafe_allow_html=True)


# ==========================================
# HELPER FUNCTIONS
# ==========================================

from html import escape


def safe_name(name):
    """Keep file names simple so they are safe to display."""
    return re.sub(r"[^\w.\- ]", "_", name)[:100] or "document"


def remove_document():

    st.session_state.uploader_key += 1
    st.session_state.pop("document", None)


def clear_chat():

    if "document" in st.session_state:
        st.session_state.document["messages"] = []


# ==========================================
# ANSWER GENERATION
# ==========================================

def answer_question(question, document, api_key):
    """Answer questions using document context and RAG."""

    # Repeated button questions reuse the earlier answer (saves API quota)
    if question in ACTIONS:

        messages = document["messages"]

        for i, m in enumerate(messages[:-1]):

            if m["role"] == "user" and m["text"] == question:

                return messages[i + 1]["text"], messages[i + 1]["sources"]

    all_passages = [
        {
            "text": p["text"],
            "page": p["page"],
            "unit": p.get("unit", "page"),
            "filename": document["name"]
        }
        for p in document["pages"]
        if p["text"].strip()
    ]

    total_chars = sum(
        len(p["text"]) for p in all_passages
    )

    expanded_actions = {

        SUMMARY: (
            "Summarise the entire document, including its "
            "objectives, methodology, findings and conclusion."
        ),

        "Explain the research objectives.": (
            "Explain the research objectives, motivation, "
            "problem statement and proposed contributions."
        ),

        "Identify the methodology.": (
            "Explain the research methodology, proposed approach, "
            "model architecture, algorithms, datasets, training "
            "procedures, experimental setup and evaluation methods "
            "where applicable."
        ),

        "Extract the key findings.": (
            "Extract the key findings, experimental results, "
            "performance metrics, comparisons and conclusions."
        ),

        "Identify the limitations.": (
            "Identify explicitly stated limitations, weaknesses, "
            "challenges and future work. Distinguish stated "
            "limitations from supported inferences."
        ),
    }

    query = expanded_actions.get(question, question)

    # Use the full document for broad research questions.

    if question in ACTIONS and total_chars <= 100000:

        return generate_answer(
            query,
            all_passages,
            api_key
        )

    # Detect genuine follow-up questions.

    asked = [
        m["text"]
        for m in document["messages"]
        if m["role"] == "user"
    ]

    follow_up = re.match(
        r"^(what about|how about|why is that|why was that|"
        r"explain (that|this|it)|elaborate|tell me more|"
        r"give more details|can you explain (that|this|it))\b",
        question.strip(),
        re.IGNORECASE,
    )

    if asked and follow_up and question not in ACTIONS:

        query = (
            f"Previous question: {asked[-1]}\n"
            f"Follow-up question: {question}"
        )

    # Retrieve relevant document passages.

    top_k = 16 if question in ACTIONS else 10

    passages = search(
        query,
        document["chunks"],
        document["index"],
        top_k=top_k
    )

    logging.info(
        "Retrieved pages: %s",
        [p["page"] for p in passages]
    )

    answer, sources = generate_answer(
        query,
        passages,
        api_key
    )

    # Fallback when the initial search is insufficient.

    if answer == NOT_FOUND:

        if total_chars <= 100000:

            fallback = all_passages

        else:

            fallback = search(
                query,
                document["chunks"],
                document["index"],
                top_k=24
            )

        original_context = [
            (p["page"], p["text"])
            for p in passages
        ]

        fallback_context = [
            (p["page"], p["text"])
            for p in fallback
        ]

        if fallback_context != original_context:

            logging.info(
                "Using expanded document context."
            )

            answer, sources = generate_answer(
                query,
                fallback,
                api_key
            )

    return answer, sources


# ==========================================
# COMPACT REFERENCES WITH PAGE TABS
# ==========================================

def show_sources(sources):
    """Display all references in one expandable box."""

    if not sources:
        return

    # Group references belonging to the same page, slide or part.

    by_page = {}

    for source in sources:

        page = source["page"]

        unit = source.get("unit", "page")

        by_page.setdefault(
            page,
            []
        ).append(source)

    pages = sorted(by_page)

    page_word = unit if len(pages) == 1 else unit + "s"

    # One collapsed References box.

    with st.expander(
        f"References · {len(pages)} {page_word}",
        expanded=False,
        icon=":material/menu_book:"
    ):

        st.caption(
            "Select a tab to explore the supporting passages."
        )

        # Horizontal clickable page boxes.

        tabs = st.tabs([
            f"{unit.title()} {page}"
            for page in pages
        ])

        for tab, page in zip(tabs, pages):

            with tab:

                page_sources = by_page[page]

                render_content(
                    f"**{unit.title()} {page}**"
                )

                st.caption(
                    page_sources[0]["filename"]
                )

                # Scrollable source preview.

                with st.container(
                    height=280,
                    border=True
                ):

                    for i, source in enumerate(
                        page_sources
                    ):

                        if i:
                            st.divider()

                        citation_number = escape(
                            str(source["number"])
                        )

                        safe_text = escape(
                            source["text"]
                        )

                        render_content(
                            f'<div class="reference-citation">'
                            f'Citation [{citation_number}]'
                            f'</div>'
                            f'<div class="reference-text">'
                            f'{safe_text}'
                            f'</div>',
                            unsafe_allow_html=True
                        )


# ==========================================
# WEBSITE HEADER
# ==========================================

render_content("""
<div class="scholar-header">

    <div class="scholar-label">
        AI-POWERED RESEARCH WORKSPACE
    </div>

    <div class="scholar-brand">
        ScholarChat
    </div>

    <div class="scholar-tagline">
        Read smarter. Research deeper. Discover more.
    </div>

</div>
""", unsafe_allow_html=True)


with st.container(horizontal=True):

    with st.popover(
        "About ScholarChat",
        icon=":material/info:"
    ):

        render_content(
            "**Your personal AI research companion.**"
        )

        st.write(
            "ScholarChat helps you understand research papers "
            "and academic documents by providing AI-generated "
            "answers supported by references from your PDF."
        )

        st.caption(
            "Powered by Google Gemini and semantic document retrieval."
        )

    if FEEDBACK_URL:

        st.link_button(
            "Give feedback",
            FEEDBACK_URL
        )


# ==========================================
# UPLOAD (in the main page, so phones and tablets see it first)
# ==========================================

action = None

has_document = "document" in st.session_state

with st.expander(
    "Upload or replace your document",
    expanded=not has_document,
    icon=":material/upload_file:"
):

    st.caption(
        f"PDF, Word (.docx), PowerPoint (.pptx), .txt or .md · "
        f"Max {MAX_FILE_MB} MB, {MAX_PAGES} pages or slides"
    )

    uploaded = st.file_uploader(
        "Choose a document",
        type=SUPPORTED_EXTENSIONS,
        key=f"pdf_{st.session_state.uploader_key}",
    )

    if uploaded is None:

        st.session_state.pop(
            "document",
            None
        )

    else:

        saved = st.session_state.get(
            "document"
        )

        if saved is None or saved["id"] != uploaded.file_id:

            st.session_state.pop(
                "document",
                None
            )

            file_name = safe_name(uploaded.name)

            try:

                with st.spinner(
                    "Preparing your research document..."
                ):

                    pages = extract_pages(
                        uploaded.getvalue(),
                        file_name
                    )

                    chunks = chunk_pages(
                        pages,
                        file_name
                    )

                    index = build_index(chunks)

                st.session_state.document = {

                    "id": uploaded.file_id,

                    "name": file_name,

                    "kind": KIND_LABELS[
                        file_name.lower().rsplit(".", 1)[-1]
                    ],

                    "unit": pages[0].get("unit", "page"),

                    "size_mb": (
                        uploaded.size / (1024 * 1024)
                    ),

                    "pages": pages,

                    "chunks": chunks,

                    "index": index,

                    "messages": [],
                }

            except ValueError as error:

                st.error(str(error))

            except Exception:

                logging.exception(
                    "Document analysis failed"
                )

                st.error(
                    "The document could not be analysed. "
                    "Check the terminal for details."
                )


# ==========================================
# DOCUMENT AND RESEARCH TOOLS
# (on the main page, so phones and tablets see them)
# ==========================================

document = st.session_state.get(
    "document"
)

if document:

    info_col, tools_col = st.columns(
        [1, 2],
        gap="medium"
    )

    with info_col:

        # Document information card.

        safe_filename = escape(
            document["name"]
        )

        page_count = len(
            document["pages"]
        )

        file_size = document["size_mb"]

        render_content(
            f"""
            <div class="document-card">

                <div class="document-label">
                    CURRENT DOCUMENT
                </div>

                <div class="document-name">
                    {safe_filename}
                </div>

                <div class="document-details">
                    {page_count} {document["unit"]}s
                    &nbsp;·&nbsp;
                    {file_size:.1f} MB
                    &nbsp;·&nbsp; {escape(document["kind"])}
                </div>

                <div class="document-status">
                    &#10003; Ready to explore
                </div>

            </div>
            """,
            unsafe_allow_html=True
        )

    with tools_col:

        st.subheader("Research tools")

        st.caption(
            "Explore your document with one click."
        )

        with st.container(
            horizontal=True,
            key="research_tools"
        ):

            for question_text, label, icon in zip(
                ACTIONS,
                ACTION_LABELS,
                ACTION_ICONS
            ):

                if st.button(
                    label,
                    icon=icon
                ):

                    action = question_text

        with st.container(
            horizontal=True,
            key="doc_actions"
        ):

            st.button(
                "Clear conversation",
                icon=":material/restart_alt:",
                on_click=clear_chat
            )

            st.button(
                "Remove document",
                icon=":material/delete:",
                on_click=remove_document
            )


# ==========================================
# WELCOME SCREEN
# ==========================================

if not document:

    render_content("""
    <div class="welcome-card">

        <div class="welcome-heading">
            Make research simpler.
        </div>

        <div class="welcome-description">
            Turn complex research papers into clear,
            meaningful insights. Upload your document,
            ask questions and explore answers supported
            by the original document.
        </div>

    </div>
    """, unsafe_allow_html=True)

    st.write("")

    col1, col2, col3 = st.columns(3)

    with col1:

        render_content("""
        <div class="feature-card">

            <div class="feature-number">
                01 / UPLOAD
            </div>

            <div class="feature-title">
                Add your document
            </div>

            <div class="feature-description">
                Upload a research paper,
                academic article or lecture notes.
            </div>

        </div>
        """, unsafe_allow_html=True)

    with col2:

        render_content("""
        <div class="feature-card">

            <div class="feature-number">
                02 / EXPLORE
            </div>

            <div class="feature-title">
                Ask your questions
            </div>

            <div class="feature-description">
                Discover objectives, methodology,
                findings and important concepts.
            </div>

        </div>
        """, unsafe_allow_html=True)

    with col3:

        render_content("""
        <div class="feature-card">

            <div class="feature-number">
                03 / VERIFY
            </div>

            <div class="feature-title">
                Explore references
            </div>

            <div class="feature-description">
                Review supporting passages and
                verify information against the original.
            </div>

        </div>
        """, unsafe_allow_html=True)

    st.write("")

    st.caption(
        "Start by choosing a document in the upload box above."
    )


# ==========================================
# MAIN CHAT WORKSPACE
# ==========================================

else:

    # Empty conversation screen.

    if not document["messages"]:

        render_content("""
        <div class="welcome-card">

            <div class="welcome-heading">
                What would you like to explore?
            </div>

            <div class="welcome-description">
                Your document is ready.
                Choose a research tool above
                or ask your own question below.
            </div>

        </div>
        """, unsafe_allow_html=True)

    # Display previous conversation.

    for message in document["messages"]:

        with st.chat_message(
            message["role"]
        ):

            if message["role"] == "user":

                st.text(
                    message["text"]
                )

            else:

                render_content(
                    message["text"]
                )

                show_sources(
                    message["sources"]
                )

    # Question input.

    typed = st.chat_input(
        "Ask anything about your document...",
        max_chars=500
    )

    question = action or (typed or "").strip()

    if question:

        try:

            api_key = st.secrets[
                "GEMINI_API_KEY"
            ]

        except (KeyError, FileNotFoundError):

            api_key = None

        if not api_key:

            st.error(
                "No API key found. "
                "Check .streamlit/secrets.toml."
            )

        elif st.session_state.requests >= MAX_REQUESTS:

            st.warning(
                "You have reached the question limit "
                "for this session."
            )

        elif time.time() - st.session_state.get(
            "last_call", 0
        ) < 5:

            st.warning(
                "Please wait a few seconds before "
                "asking another question."
            )

        else:

            st.session_state.last_call = time.time()

            st.session_state.requests += 1

            with st.chat_message("user"):

                st.text(question)

            with st.chat_message("assistant"):

                try:

                    with st.spinner(
                        "Exploring your document..."
                    ):

                        answer, sources = answer_question(
                            question,
                            document,
                            api_key
                        )

                    render_content(answer)

                    show_sources(sources)

                    document["messages"] += [

                        {
                            "role": "user",
                            "text": question
                        },

                        {
                            "role": "assistant",
                            "text": answer,
                            "sources": sources
                        },
                    ]

                except RuntimeError as error:

                    st.error(str(error))

                except Exception as error:

                    logging.error(
                        "Answer generation failed: %s",
                        type(error).__name__
                    )

                    st.error(
                        "An unexpected error occurred. "
                        "Check the terminal."
                    )


# ==========================================
# FOOTER
# ==========================================

st.divider()

st.caption(
    "Privacy: Files are not permanently saved by this app. "
    "Text from your document is sent to Google Gemini, which may "
    "use free-tier data to improve its products. "
    "Use only public documents. "
    "Always verify AI-generated answers against the original sources."
)

footer = f"Designed & developed by {DEVELOPER}"

if GITHUB_URL:

    footer += f" · [GitHub]({GITHUB_URL})"

if FEEDBACK_URL:

    footer += f" · [Feedback]({FEEDBACK_URL})"

st.caption(footer)
