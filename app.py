"""
app.py – Streamlit UI for the Cognee Exercise Knowledge Graph POC.

Run:
    streamlit run app.py
"""
import asyncio
import logging
import threading

import streamlit as st
import streamlit.components.v1 as components

# ── Logging ──────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s – %(message)s",
)
logger = logging.getLogger("exercise_poc.app")

# ── Async bridge (Streamlit is sync; cognee is async) ────────────────────────
_bg_loop: asyncio.AbstractEventLoop | None = None
_bg_thread: threading.Thread | None = None


def _get_loop() -> asyncio.AbstractEventLoop:
    global _bg_loop, _bg_thread
    if _bg_loop is None or not _bg_loop.is_running():
        _bg_loop = asyncio.new_event_loop()
        _bg_thread = threading.Thread(target=_bg_loop.run_forever, daemon=True)
        _bg_thread.start()
    return _bg_loop


def run_async(coro):
    """Submit a coroutine to the background event loop and block until done."""
    future = asyncio.run_coroutine_threadsafe(coro, _get_loop())
    return future.result(timeout=300)


# ── Page config ──────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Exercise Knowledge Graph",
    page_icon="🏋️",
    layout="wide",
)

# ── Session state defaults ───────────────────────────────────────────────────
for key, default in {
    "cognee_ready":    False,
    "user_email":      None,
    "user_obj":        None,
    "dataset_name":    None,
    "exercise_nodes":  None,
    "ingested":        False,
}.items():
    if key not in st.session_state:
        st.session_state[key] = default


# ── Sidebar – User login / create ────────────────────────────────────────────
with st.sidebar:
    st.title("🏋️ Exercise Graph POC")
    st.subheader("User Account")

    email    = st.text_input("Email",    placeholder="user@example.com")
    password = st.text_input("Password", type="password", placeholder="••••••••")

    if st.button("Connect / Register", use_container_width=True):
        if not email or not password:
            st.error("Enter both email and password.")
        else:
            with st.spinner("Initialising cognee…"):
                try:
                    from config import initialise_cognee
                    run_async(initialise_cognee(prune_all=False))
                    st.session_state.cognee_ready = True
                except Exception as e:
                    st.error(f"Cognee init failed: {e}")
                    logger.exception("Cognee init error")
                    st.stop()

            with st.spinner("Creating / fetching user…"):
                try:
                    from cognee.modules.users.methods import create_user, get_default_user
                    try:
                        user = run_async(create_user(email=email, password=password))
                        logger.info("User created: %s", email)
                    except Exception:
                        logger.info("User exists, falling back to default user")
                        user = run_async(get_default_user())

                    st.session_state.user_obj    = user
                    st.session_state.user_email  = email
                    safe_name = email.replace("@", "_").replace(".", "_")
                    st.session_state.dataset_name = f"exercises_{safe_name}"
                    st.success(f"Connected as **{email}**")
                except Exception as e:
                    st.error(f"User setup failed: {e}")
                    logger.exception("User setup error")

    if st.session_state.user_email:
        st.info(f"Logged in: {st.session_state.user_email}")

    st.divider()
    st.caption("Data & graph are isolated per user session.")


# ── Guard: must be connected ─────────────────────────────────────────────────
if not st.session_state.cognee_ready or st.session_state.user_obj is None:
    st.info("👈 Enter your email & password in the sidebar to get started.")
    st.stop()

# ── Tabs ─────────────────────────────────────────────────────────────────────
tab_ingest, tab_full, tab_search = st.tabs([
    "📥 Ingest Exercises",
    "🌐 Full Graph",
    "🔍 Ask & Explore",
])


# ═══════════════════════════════════════════════════════════════════════════
# TAB 1 – Ingest
# ═══════════════════════════════════════════════════════════════════════════
with tab_ingest:
    st.header("Ingest exercises into the knowledge graph")
    st.write(
        "This builds the DataPoint graph objects and loads them into cognee "
        "for the current user.  Run once per session (or after a prune)."
    )

    col1, col2 = st.columns(2)
    with col1:
        if st.button("▶ Ingest Exercises", use_container_width=True,
                     disabled=st.session_state.ingested):
            with st.spinner("Ingesting… this may take a minute."):
                try:
                    from ingest import ingest_for_user
                    nodes = run_async(ingest_for_user(
                        st.session_state.user_obj,
                        st.session_state.dataset_name,
                    ))
                    st.session_state.exercise_nodes = nodes
                    st.session_state.ingested       = True
                    st.success(f"✅ {len(nodes)} exercises ingested!")
                except Exception as e:
                    st.error(f"Ingestion failed: {e}")
                    logger.exception("Ingestion error")

    with col2:
        if st.button("🔄 Re-ingest (prune first)", use_container_width=True):
            with st.spinner("Pruning and re-ingesting…"):
                try:
                    from config import initialise_cognee
                    from ingest import ingest_for_user
                    run_async(initialise_cognee(prune_all=True))
                    nodes = run_async(ingest_for_user(
                        st.session_state.user_obj,
                        st.session_state.dataset_name,
                    ))
                    st.session_state.exercise_nodes = nodes
                    st.session_state.ingested       = True
                    st.success(f"✅ Re-ingested {len(nodes)} exercises!")
                except Exception as e:
                    st.error(f"Re-ingestion failed: {e}")
                    logger.exception("Re-ingestion error")

    if st.session_state.ingested and st.session_state.exercise_nodes:
        st.subheader("Ingested exercises")
        from data import SAMPLE_EXERCISES
        for ex in SAMPLE_EXERCISES:
            with st.expander(f"💪 {ex['name']}  (Level {ex['level']})"):
                cols = st.columns(3)
                cols[0].metric("Body Part",    ex["body_part"])
                cols[1].metric("Equipment",    ex["equipment"])
                cols[2].metric("Target",       ex["target"])
                st.write(f"**Category:** {ex['category']}   "
                         f"**Muscle group:** {ex['muscle_group']}")
                st.write(f"**Secondary muscles:** {', '.join(ex['secondary_muscles'])}")
                st.write(f"**Instructions:** {ex['instructions_en']}")


# ═══════════════════════════════════════════════════════════════════════════
# TAB 2 – Full graph
# ═══════════════════════════════════════════════════════════════════════════
with tab_full:
    st.header("Full Exercise Knowledge Graph")

    if not st.session_state.ingested:
        st.warning("Ingest exercises first (Tab 1).")
    else:
        if st.button("🌐 Render Full Graph", use_container_width=True):
            with st.spinner("Rendering…"):
                try:
                    from graph_utils import render_full_graph_html
                    html = render_full_graph_html(st.session_state.exercise_nodes)
                    st.session_state["full_graph_html"] = html
                except Exception as e:
                    st.error(f"Render failed: {e}")
                    logger.exception("Full graph render error")

        if "full_graph_html" in st.session_state:
            components.html(st.session_state["full_graph_html"], height=700, scrolling=False)
            st.caption(
                "**Node colours:** 🔵 ExerciseType hub | 🟢 Exercise | 🟠 BodyPart | "
                "🟣 Category | 🔴 Equipment | 🩵 MuscleGroup | 🟡 Muscle  "
                "| dashed = secondary muscle"
            )


# ═══════════════════════════════════════════════════════════════════════════
# TAB 3 – Ask & Explore
# ═══════════════════════════════════════════════════════════════════════════
with tab_search:
    st.header("Ask a question – retrieve answer + subgraph")

    if not st.session_state.ingested:
        st.warning("Ingest exercises first (Tab 1).")
    else:
        question = st.text_input(
            "Your question",
            placeholder="e.g. Which exercises target the abs?  /  Show me chest exercises",
        )
        col_search, col_opts = st.columns([3, 1])
        with col_opts:
            collection = st.selectbox(
                "Vector collection",
                ["Muscle_name", "Exercise_name", "BodyPart_name",
                 "Equipment_name", "MuscleGroup_name"],
                index=0,
            )
            top_k = st.slider("Top-K seeds", 1, 10, 5)

        with col_search:
            run_btn = st.button("🔍 Search", use_container_width=True,
                                disabled=not question.strip())

        if run_btn and question.strip():
            # ── Entity extraction ──────────────────────────────────────────
            with st.spinner("Extracting entities…"):
                try:
                    from search import extract_entities
                    entities = run_async(extract_entities(question))
                    ent_dict = entities.as_display_dict()
                except Exception as e:
                    st.error(f"Entity extraction failed: {e}")
                    logger.exception("Entity extraction error")
                    ent_dict = {}
                    entities = None

            if ent_dict:
                st.subheader("🧩 Extracted Entities")
                ecols = st.columns(len(ent_dict))
                for i, (k, v) in enumerate(ent_dict.items()):
                    ecols[i].metric(k.replace("_", " ").title(), v)
            else:
                st.info("No specific entities extracted – running a broad search.")

            # ── Cognee GRAPH_COMPLETION answer ─────────────────────────────
            with st.spinner("Querying knowledge graph…"):
                try:
                    from search import ask_question
                    results = run_async(ask_question(question, st.session_state.dataset_name))
                    st.subheader("💬 Answer")
                    if isinstance(results, list):
                        for r in results:
                            st.write(r)
                    else:
                        st.write(results)
                except Exception as e:
                    st.error(f"Search failed: {e}")
                    logger.exception("Search error")

            # ── Subgraph retrieval + visualisation ─────────────────────────
            with st.spinner("Retrieving and rendering subgraph…"):
                try:
                    from search import retrieve_subgraph
                    from graph_utils import render_subgraph_html
                    trace = run_async(retrieve_subgraph(question, top_k, collection))
                    html  = render_subgraph_html(trace)

                    st.subheader("🔗 Retrieved Subgraph")
                    st.caption(
                        f"Seed nodes (⭐ red): {len(trace['seed_ids'])} | "
                        f"Total nodes: {len(trace['nodes'])} | "
                        f"Edges: {len(trace['edges'])}"
                    )
                    components.html(html, height=700, scrolling=False)
                    st.caption(
                        "The red nodes are the direct vector-search matches. "
                        "All connected nodes show the 1-hop context used to generate the answer."
                    )
                except Exception as e:
                    st.error(f"Subgraph rendering failed: {e}")
                    logger.exception("Subgraph error")
