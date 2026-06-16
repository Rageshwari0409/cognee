"""
graph_utils.py – pyvis-based graph rendering utilities.

Two renderers:
  • render_full_graph_html(exercise_nodes)   – all exercises + related nodes
  • render_subgraph_html(trace)              – retrieved subgraph after a search
Both return an HTML string suitable for st.components.v1.html().
"""
import logging
import pathlib
from pyvis.network import Network

logger = logging.getLogger("exercise_poc.graph_utils")

# ── Visual style constants ───────────────────────────────────────────────────
_COLOURS = {
    "ExerciseType": "#4A90D9",  # blue  – hub
    "Exercise":     "#27AE60",  # green
    "BodyPart":     "#E67E22",  # orange
    "Category":     "#8E44AD",  # purple
    "Equipment":    "#C0392B",  # red
    "MuscleGroup":  "#16A085",  # teal
    "Muscle":       "#F39C12",  # amber
    "Unknown":      "#95A5A6",  # grey
}
_SIZES = {
    "ExerciseType": 40, "Exercise": 30,
    "BodyPart": 25,  "Category": 22,
    "Equipment": 20, "MuscleGroup": 20, "Muscle": 18,
}
_PHYSICS_OPTS = """{
  "physics":{
    "forceAtlas2Based":{"gravitationalConstant":-60,"springLength":160},
    "solver":"forceAtlas2Based"
  },
  "edges":{"smooth":{"type":"dynamic"},
           "font":{"size":10,"color":"#cccccc"}}
}"""


def _make_network() -> Network:
    net = Network(height="680px", width="100%",
                  bgcolor="#1a1a2e", font_color="white",
                  directed=True, notebook=False, cdn_resources="in_line")
    net.set_options(_PHYSICS_OPTS)
    return net


def render_full_graph_html(exercise_nodes: list) -> str:
    """
    Build a full knowledge-graph HTML from Exercise DataPoint objects.
    Shared nodes (same BodyPart, Muscle, etc.) appear once with all edges.
    """
    from schema import ExerciseType
    hub   = ExerciseType()
    net   = _make_network()
    added: set = set()

    def _add_node(dp, ntype: str):
        nid = str(dp.id)
        if nid in added:
            return nid
        added.add(nid)
        attrs  = dp.model_dump()
        label  = attrs.get("name", ntype)
        if ntype == "Exercise":
            label = f"{label}\n(L{attrs.get('level','?')})"
        tooltip = "<br>".join(
            f"<b>{k}</b>: {v}" for k, v in attrs.items()
            if k not in {"id", "metadata"} and not isinstance(v, (dict, list))
        )
        net.add_node(nid, label=label, title=tooltip,
                     color=_COLOURS.get(ntype, _COLOURS["Unknown"]),
                     size=_SIZES.get(ntype, 18), shape="dot")
        return nid

    hub_id = _add_node(hub, "ExerciseType")
    for ex in exercise_nodes:
        ex_id = _add_node(ex, "Exercise")
        net.add_edge(hub_id, ex_id, label="is_type", color=_COLOURS["ExerciseType"])
        for child, etype in [
            (ex.belongs_to,    "BodyPart"),
            (ex.falls_under,   "Category"),
            (ex.requires,      "Equipment"),
            (ex.primary_group, "MuscleGroup"),
            (ex.targets,       "Muscle"),
        ]:
            cid = _add_node(child, etype)
            net.add_edge(ex_id, cid, label=etype.lower(), color=_COLOURS[etype])
        for sm in ex.works_secondary:
            sid = _add_node(sm, "Muscle")
            net.add_edge(ex_id, sid, label="secondary", color="#BDC3C7", dashes=True)

    logger.info("Full graph rendered: %d nodes", len(net.nodes))
    return net.generate_html()


def render_subgraph_html(trace: dict) -> str:
    """
    Render the retrieved subgraph returned by `search.retrieve_subgraph()`.
    Seed nodes are highlighted in bright red and drawn larger.
    """
    net      = _make_network()
    seed_ids = trace["seed_ids"]

    for node_id, props in trace["nodes"].items():
        ntype   = props.get("type", "Unknown")
        label   = props.get("name") or props.get("exercise_id") or node_id
        is_seed = node_id in seed_ids
        colour  = "#FF4136" if is_seed else _COLOURS.get(ntype, _COLOURS["Unknown"])
        size    = 35 if is_seed else _SIZES.get(ntype, 18)
        tooltip = (
            f"<b>{'⭐ SEED – ' if is_seed else ''}{ntype}</b><br>"
            + "<br>".join(
                f"<b>{k}</b>: {v}" for k, v in props.items()
                if k in ("name", "exercise_id", "instructions", "type", "level")
            )
        )
        net.add_node(node_id,
                     label=f"{ntype}\n{label}",
                     title=tooltip,
                     color=colour, size=size, shape="dot")

    for e in trace["edges"]:
        src, tgt = str(e[0]), str(e[1])
        rel = e[2] if len(e) > 2 else ""
        if src in trace["nodes"] and tgt in trace["nodes"]:
            net.add_edge(src, tgt, label=rel, color="#888888")

    logger.info("Subgraph rendered: %d nodes, %d edges", len(net.nodes), len(net.edges))
    return net.generate_html()


def save_graph_html(html: str, filename: str = ".artifacts/graph.html") -> pathlib.Path:
    out = pathlib.Path(filename).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")
    logger.info("Graph HTML saved: %s", out)
    return out
