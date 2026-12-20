"""Streamlit fallback UI (B11): queue, evidence, ring view links off/on, disclosure curve, tables.

Run: streamlit run ui_fallback/app.py   (reads data/ and results/ in process through api.store.Store;
set AXENTRA_MOCK=1 to use the mock store.)
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from api.cases import CaseBook, CaseError  # noqa: E402
from api.store import NotFound, Store  # noqa: E402

SPINE_RING = "FR0077"     # results/spine_demo.md: split_shared R172 rejoined with links on
BAND_COLOUR = {"clear": "#9ca3af", "monitor": "#facc15", "freeze": "#f97316", "escalate": "#dc2626"}
NOVELTY = ("A mule operator who splits the ring, slows it down, cashes out several ways and picks any size "
           "from 3 to 100 is still caught, across two banks joined without either exposing its customer list, "
           "and we measure what each evasion costs us.")
SPEED_FRAMES = ("plain", "slow_days", "slow_weeks", "slow_months")
SIZE_FRAMES = ("size_3_5", "size_6_20", "size_50_100")
LINK_COLOUR = {"common_exit": "#2563eb", "common_source": "#16a34a", "shared_fingerprint": "#9333ea",
               "opening_cohort": "#0891b2", "sync_timing": "#db2777"}

st.set_page_config(page_title="Axentra FIN06", layout="wide")


@st.cache_resource
def store() -> Store:
    if os.environ.get("AXENTRA_MOCK"):
        return Store.mock()
    return Store(ROOT / "results", ROOT / "data")


@st.cache_data(show_spinner=False)
def queue(bank: str) -> list[dict]:
    return store().queue(bank, limit=200)


@st.cache_data(show_spinner=False)
def ring(ring_id: str, view: str, links: str, bank: str | None) -> dict:
    return store().ring(ring_id, view, links, bank)


def cases() -> CaseBook:
    if "cases" not in st.session_state:
        st.session_state.cases = CaseBook()
    return st.session_state.cases


def dot(r: dict) -> str:
    """Graphviz DOT for a ring payload: money edges grey and directed, link edges coloured by type."""
    short = {n["token"]: n["token"][:6] for n in r["nodes"]}
    lines = ["graph G {", 'layout=neato; overlap=false; splines=true; node [style=filled, fontsize=10];']
    for n in r["nodes"]:
        label = f'{short[n["token"]]}\\n{n["bank"]} p={n["p"]:.2f}'
        if r["links"] == "off":
            label += f'\\n{n["ring_links_off"] or "no ring"}'
        lines.append(f'"{n["token"]}" [label="{label}", fillcolor="{BAND_COLOUR.get(n["band"], "#fff")}"];')
    seen = set()
    for e in r["edges"]:
        if e["kind"] == "money":
            key = tuple(sorted((e["source"], e["target"])))
            if key in seen:
                continue
            seen.add(key)
            lines.append(f'"{e["source"]}" -- "{e["target"]}" [color="#555555", penwidth=2.5];')
        else:
            c = LINK_COLOUR.get(e["type"], "#000")
            tip = f'{e["type"]} {e["weight"]}: {", ".join(e["evidence"][:3])}'
            lines.append(f'"{e["source"]}" -- "{e["target"]}" [color="{c}", style=dashed, tooltip="{tip}"];')
    lines.append("}")
    return "\n".join(lines)


def csv(name: str) -> pd.DataFrame | None:
    path = ROOT / "results" / name
    return pd.read_csv(path) if path.exists() else None


def cell(row: dict) -> str:
    """kind=count rows (< 30 rings) as "k of n", rates with their Wilson interval."""
    if row.get("kind") == "count":
        return f"{int(row.get('detected') or 0)} of {int(row.get('n_rings') or 0)}"
    return f"{row['ring_detection_rate']:.1%} [{row['lo']:.1%}, {row['hi']:.1%}]"


def frame_panel(label: str, rows: list[dict], options: tuple[str, ...], key: str) -> None:
    by = {r["scenario"]: r for r in rows}
    opts = [o for o in options if o in by] or [r["scenario"] for r in rows]
    if not opts:
        return
    pick = st.select_slider(label, opts, key=key)
    r = by[pick]
    c1, c2, c3 = st.columns(3)
    c1.metric("Ring detection", cell(r))
    c2.metric("Precision", "n/a" if r.get("precision") is None else f"{r['precision']:.2f}")
    tc = r.get("time_to_catch_hours")
    c3.metric("Median time to catch", "n/a" if tc is None or pd.isna(tc) else f"{tc:.0f} h")
    tl = pd.DataFrame(r.get("timeline") or [])
    if len(tl):
        st.line_chart(tl.set_index("date")["caught"], height=180)


def results_table(name: str) -> pd.DataFrame | None:
    try:
        return pd.DataFrame(store().table(name))
    except NotFound:
        return None


st.title("Axentra: cross-bank mule rings")
tab_q, tab_ring, tab_disc, tab_att, tab_cases = st.tabs(
    ["Queue + evidence", "Ring view", "Results + disclosure", "Attacker + cross-bank", "Cases + cost"])

with tab_q:
    bank = st.radio("Bank", ["A", "B"], horizontal=True)
    rows = queue(bank)
    st.caption(f"{len(rows)} actioned alerts (freeze/escalate, joined score), ranked by money still reachable "
               "in their ring. Tokens only: no account ids leave the bank.")
    qdf = pd.DataFrame(rows)
    st.dataframe(qdf, width="stretch", height=300)
    if rows:
        tok = st.selectbox("Open alert (token)", [r["token"] for r in rows])
        acc = store().account(tok)
        c1, c2 = st.columns([3, 2])
        with c1:
            st.subheader(f"Evidence: {acc['band']} (alone {acc['score_alone']:.3f} / joined {acc['score_joined']:.3f})")
            st.write(f"Ring: **{acc['ring_id'] or 'none'}**")
            for r in acc["reasons"]:
                tag = "" if r["fired"] else " (model flag, weak rule support)"
                with st.expander(f"{r['code']}  ·  strength {r['strength']:.2f}{tag}"):
                    st.write(r["text"])
                    st.code(", ".join(r["txn_ids"]))
        with c2:
            st.subheader("Counter-evidence checked")
            for c in acc["counter_evidence"]:
                st.write(f"{'✔ fired' if c['fired'] else '✘ not seen'} **{c['check']}**: {c['detail']}")
            if st.button("Request hold (maker = analyst1)"):
                cb = cases()
                cid = cb.flag(tok, acc["band"], [r["code"] for r in acc["reasons"]], bank=acc["bank"])
                cb.request_hold(cid, "analyst1")
                st.success(f"Case {cid} opened: hold requested. Approve it in the Cases tab.")

    st.divider()
    st.subheader("Left out: the honest lookalike")
    try:
        lk = store().lookalike()
        st.write(f"Merchant `{lk['token'][:12]}` (bank {lk['bank']}): band **{lk['band']}**, "
                 f"score {lk['score_joined']:.3f}. {lk['why']}.")
        pp = lk["passport"]
        if pp:
            st.write(f"Passport: {pp['claim']} issued {str(pp['issued'])[:10]}, "
                     + ("active (links through it x0.4)" if pp["active"]
                        else f"withdrawn {str(pp['withdrawn_at'])[:10]} ({pp['withdraw_reason']})"))
        for c in lk["counter_evidence"]:
            st.write(f"{'✔' if c['fired'] else '✘'} **{c['check']}**: {c['detail']}")
    except NotFound as e:
        st.info(str(e))

with tab_ring:
    rid = st.text_input("Ring id", SPINE_RING,
                        help="FR0077 = the spine demo: planted split_shared ring R172 cut into 6 pairs + 1")
    c1, c2 = st.columns(2)
    links_on = c1.toggle("Link edges on", value=False)
    joined = c2.toggle("Joined view (both banks)", value=True)
    try:
        r = ring(rid, "joined" if joined else "alone", "on" if links_on else "off", None)
        s = r["stats"]
        if links_on:
            st.markdown(f"**One ring {rid}**: {len(r['nodes'])} accounts, ring score {s.get('ring_score', 0):.3f} "
                        f"({s.get('band', '')}), money still reachable Rs {s.get('money_reachable', 0):,.0f}.")
        else:
            st.markdown(f"**Links off**: the same {len(r['nodes'])} accounts fall into "
                        f"{len(s['rings_links_off'])} separate rings ({', '.join(s['rings_links_off'])}) "
                        f"+ {s['accounts_in_no_ring_links_off']} in none. No money edge crosses a pair.")
        st.graphviz_chart(dot(r), width="stretch")
        st.caption("FR0077 is all bank B, so the alone/joined toggle changes nothing there; it matters on "
                   "two-bank rings such as FR0006.")
        st.caption("Grey = money edge; dashed = link edge (blue common_exit, green common_source, "
                   "purple shared_fingerprint, teal opening_cohort, pink sync_timing). Node colour = band.")
        le = [e for e in r["edges"] if e["kind"] == "link"]
        if le:
            st.dataframe(pd.DataFrame([{"a": e["source"][:8], "b": e["target"][:8], "type": e["type"],
                                        "weight": e["weight"], "evidence": ", ".join(e["evidence"])} for e in le]),
                         width="stretch", height=250)
    except NotFound as e:
        st.warning(str(e))

with tab_disc:
    st.info(NOVELTY)
    png = ROOT / "results" / "disclosure_curve.png"
    if png.exists():
        st.image(str(png))
    d = results_table("disclosure")
    if d is not None:
        st.dataframe(d, width="stretch")

with tab_att:
    st.subheader("Attacker sliders (precomputed frames)")
    try:
        fr = store().animation()
        a1, a2 = st.columns(2)
        with a1:
            frame_panel("Speed", fr.get("speed", []), SPEED_FRAMES, "speed")
        with a2:
            frame_panel("Size", fr.get("size", []), SIZE_FRAMES, "size")
    except NotFound:
        st.info("results/attacker_frames.json not written yet (P6).")
    at = csv("attacker_table.csv")
    if at is not None and "ring_detection_rate" in at:
        st.subheader("Detection by scenario (Wilson 95%; < 30 rings shown as k of n)")
        at = at.assign(label=[cell(r) for r in at.to_dict("records")])
        rates = at[at.kind != "count"] if "kind" in at else at
        base = alt.Chart(rates).encode(y=alt.Y("scenario:N", sort=None))
        chart = (base.mark_bar().encode(x=alt.X("ring_detection_rate:Q", scale=alt.Scale(domain=[0, 1]),
                                                 title="ring detection rate"))
                 + base.mark_errorbar().encode(x="lo:Q", x2="hi:Q"))
        st.altair_chart(chart, width="stretch")
        counts = at[at.kind == "count"] if "kind" in at else at.iloc[0:0]
        if len(counts):
            st.write("Counts: " + "; ".join(f"{r.scenario}: {r.label}" for r in counts.itertuples()))
    for name, title in (("attacker", "Attacker table: detection by evasion"),
                        ("crossbank", "Cross-bank table"), ("metrics", "Metrics (test months)")):
        st.subheader(title)
        t = results_table(name)
        if t is None:
            st.info(f"results for '{name}' not written yet (P6).")
        else:
            st.dataframe(t, width="stretch")

with tab_cases:
    st.subheader("Cost panel")
    ct = csv("crossbank_table.csv")
    k1, k2 = st.columns(2)
    with k1:
        st.markdown("**False positives added by the join, passports off vs on**")
        if ct is None:
            st.info("results/crossbank_table.csv not written yet (P6).")
        else:
            st.dataframe(ct, width="stretch", hide_index=True)
    with k2:
        st.markdown("**Disclosure curves: honest accounts added per rule**")
        curves = {"strict, passports on": csv("disclosure_curve.csv"),
                  "strict, passports off": csv("disclosure_curve_passports_off.csv"),
                  "loose rule": csv("disclosure_curve_loose.csv")}
        cdf = pd.concat([d.assign(variant=k) for k, d in curves.items() if d is not None], ignore_index=True) \
            if any(d is not None for d in curves.values()) else None
        if cdf is None:
            st.info("disclosure curves not written yet.")
        else:
            st.dataframe(cdf.pivot_table(index="threshold", columns="variant", values="false_positives_added")
                         .sort_index(ascending=False), width="stretch")
            loose = curves["loose rule"]
            if loose is not None:
                worst = loose.loc[loose.ring_detection_rate.idxmax()]
                st.caption(f"The loose rule reaches {worst.ring_detection_rate:.1%} of rings at "
                           f"{worst.pct_customers_disclosed:.1f}% disclosed but adds "
                           f"{int(worst.false_positives_added):,} honest accounts to freeze+; the strict rule adds 0-5.")
    st.divider()
    cb = cases()
    st.caption("flagged → hold_requested → held → challenged → reversed | upheld. Approver must differ.")
    all_cases = [cb.get(c) for c in cb._cases]
    if not all_cases:
        st.info("No cases yet: request a hold from the Queue tab.")
    for c in all_cases:
        with st.expander(f"{c['case_id']} · {c['state']} · token {c['token'][:8]}"):
            st.json(c)
            user = st.text_input("Your user", "analyst2", key=f"u{c['case_id']}")
            b1, b2, b3, b4 = st.columns(4)
            try:
                if b1.button("Approve", key=f"a{c['case_id']}"):
                    cb.approve(c["case_id"], user); st.rerun()
                if b2.button("Customer challenge", key=f"c{c['case_id']}"):
                    cb.challenge(c["case_id"], "customer: this is my restaurant"); st.rerun()
                if b3.button("Reverse", key=f"r{c['case_id']}"):
                    cb.reverse(c["case_id"], user, "restaurant lookalike")
                    st.session_state["ring_rescored"] = store().mark_reversed(c["token"])
                    st.rerun()
                if b4.button("Uphold", key=f"h{c['case_id']}"):
                    cb.uphold(c["case_id"], user); st.rerun()
            except CaseError as e:
                st.error(f"409: {e}")
    if st.session_state.get("ring_rescored"):
        st.subheader("Last reversal: ring rescored without the account (model not re-run)")
        st.json(st.session_state["ring_rescored"])
    st.subheader("Reversal notices sent to the other bank")
    st.dataframe(pd.DataFrame(cb.notices()), width="stretch")
    st.subheader("Dashboard")
    st.json(cb.dashboard())
