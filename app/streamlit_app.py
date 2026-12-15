"""Streamlit view of the slope-map extractions (ported from the skipri "Plans extraits" page).

Reads only versioned files: data/imported/* and data/outputs/*.csv. No network, no API key.
Run: ./.venv/bin/python -m streamlit run app/streamlit_app.py
"""

import json
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
IMPORTED = ROOT / "data" / "imported"
OUTPUTS = ROOT / "data" / "outputs"

ITEM_FILES = {
    "slopes": "slopes.csv",
    "lifts": "lifts_on_maps.csv",
    "legend": "legend.csv",
    "activities": "activities.csv",
    "information": "other_information.csv",
}
ITEM_LABELS = {
    "slopes": "Pistes lues",
    "lifts": "Remontées lues",
    "legend": "Légende",
    "activities": "Activités",
    "information": "Informations",
}


@st.cache_data
def load() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    inventory = pd.read_csv(IMPORTED / "slope_map_inventory.csv", dtype=str)
    records = []
    with (IMPORTED / "extraction_records.jsonl").open(encoding="utf-8") as handle:
        for line in handle:
            record = json.loads(line)
            extraction = record.get("extraction") or {}
            records.append({
                "sha256": record["sha256"],
                "model": record.get("model"),
                "prompt_version": record.get("prompt_version"),
                "extracted_at": record.get("extracted_at"),
                "confidence": extraction.get("confidence"),
                "map_scope": extraction.get("map_scope"),
                "warnings": " · ".join(extraction.get("warnings") or []),
                "extracted": record.get("status") == "ok",
            })
    records = pd.DataFrame(records).drop_duplicates("sha256", keep="last")

    maps = inventory.merge(records, on="sha256", how="left")
    maps["extracted"] = maps["extracted"].fillna(False).astype(bool)
    maps["status"] = maps["extracted"].map({True: "Extrait", False: "À extraire"})

    for key, filename in ITEM_FILES.items():
        counts = pd.read_csv(OUTPUTS / filename, usecols=["plan_sha256"]).groupby("plan_sha256").size()
        maps[key] = maps["sha256"].map(counts).fillna(0).astype(int)

    comparison = pd.read_csv(OUTPUTS / "lift_comparison.csv")
    by_status = comparison.pivot_table(
        index="plan_sha256", columns="comparison_status", values="map_lift_name",
        aggfunc="size", fill_value=0,
    ).reindex(columns=["matched", "map_only", "db_only"], fill_value=0)
    for column in by_status.columns:
        maps[f"lifts_{column}"] = maps["sha256"].map(by_status[column]).fillna(0).astype(int)
    maps["db_lifts"] = maps["lifts_matched"] + maps["lifts_db_only"]
    maps["to_review"] = maps["sha256"].map(
        comparison.groupby("plan_sha256")["a_revoir"].sum()
    ).fillna(0).astype(int)
    return maps, comparison, records


def fmt(value: int) -> str:
    return f"{int(value):,}".replace(",", " ")


st.set_page_config(page_title="Plans extraits", page_icon="🗺️", layout="wide")
maps, comparison, _ = load()

st.title("🗺️ Plans extraits")

total = len(maps)
done = int(maps["extracted"].sum())
cols = st.columns(3)
cols[0].metric("Plans publiés", fmt(total), f"{maps['owner_slug'].nunique()} propriétaires", delta_color="off")
cols[1].metric("Extraits", fmt(done), f"{round(100 * done / total) if total else 0} % du corpus", delta_color="off")
cols[2].metric("À traiter", fmt(total - done))

st.progress(done / total if total else 0.0, text=f"Progression : {done}/{total} plans extraits")

latest = maps.dropna(subset=["extracted_at"]).sort_values("extracted_at").tail(1)
if not latest.empty:
    row = latest.iloc[0]
    st.caption(f"Dernière extraction : {row['model']} · prompt v{row['prompt_version']} · {row['extracted_at'][:16].replace('T', ' ')}")

cols = st.columns(5)
for column, key in zip(cols, ITEM_FILES):
    column.metric(ITEM_LABELS[key], fmt(maps[key].sum()))

st.info(
    f"**Comparaison des remontées** : {fmt(maps['lifts_matched'].sum())} rapprochées, "
    f"{fmt(maps['lifts_map_only'].sum())} vues seulement sur les plans et "
    f"{fmt(maps['lifts_db_only'].sum())} présentes seulement dans la base. "
    f"{fmt(maps['to_review'].sum())} à revoir."
)

st.subheader("Détail par plan")
left, right, scope = st.columns([3, 1, 1])
query = left.text_input("Recherche", placeholder="Station, domaine, source…", label_visibility="collapsed")
status = right.selectbox("État", ["Tous les états", "Extrait", "À extraire"], label_visibility="collapsed")
only_review = scope.checkbox("Avec remontées à revoir")

view = maps
if query.strip():
    haystack = (view["owner_name"].fillna("") + " " + view["title"].fillna("") + " " + view["source"].fillna("")).str.lower()
    view = view[haystack.str.contains(query.strip().lower(), regex=False)]
if status != "Tous les états":
    view = view[view["status"] == status]
if only_review:
    view = view[view["to_review"] > 0]
view = view.sort_values(["owner_name", "title"], key=lambda s: s.str.lower())

st.caption(f"{fmt(len(view))} plan{'s' if len(view) > 1 else ''} affiché{'s' if len(view) > 1 else ''}")
st.dataframe(
    view.assign(confidence=view["confidence"].astype(float))[[
        "owner_name", "owner_kind", "title", "source_url", "status", "confidence",
        "slopes", "lifts", "lifts_matched", "db_lifts", "legend", "activities",
        "information", "to_review", "warnings",
    ]],
    hide_index=True,
    width="stretch",
    column_config={
        "owner_name": "Station ou domaine",
        "owner_kind": "Type",
        "title": "Plan",
        "source_url": st.column_config.LinkColumn("Source", display_text="ouvrir"),
        "status": "Extraction",
        "confidence": st.column_config.NumberColumn("Confiance", format="percent"),
        "slopes": "Pistes",
        "lifts": "Remontées",
        "lifts_matched": "Rapprochées",
        "db_lifts": "En base",
        "legend": "Légende",
        "activities": "Activités",
        "information": "Infos",
        "to_review": "À revoir",
        "warnings": "Avertissements",
    },
)

with st.expander("Remontées d'un plan"):
    options = view[view["extracted"]]
    if options.empty:
        st.write("Aucun plan extrait dans la sélection.")
    else:
        labels = (options["owner_name"] + " — " + options["title"].fillna("sans titre")).tolist()
        chosen = st.selectbox("Plan", range(len(options)), format_func=lambda i: labels[i])
        detail = comparison[comparison["plan_sha256"] == options.iloc[chosen]["sha256"]]
        st.dataframe(
            detail[["comparison_status", "map_lift_name", "map_lift_type", "db_lift_name", "db_lift_type", "match_score", "a_revoir", "review_reason"]],
            hide_index=True, width="stretch",
        )

st.divider()
st.subheader("Lancer une extraction")
MANIFEST = ROOT / "data" / "working" / "slope_map_manifest.csv"
if not MANIFEST.exists():
    st.warning(f"Manifeste absent : générer `{MANIFEST.relative_to(ROOT)}` avec "
               "`skipri/scripts/export_slope_map_manifest.py`.")
else:
    import os
    import subprocess
    import sys

    def run_script(*args: str):
        return subprocess.Popen(
            [sys.executable, "-u", str(ROOT / "scripts" / "extract_plans.py"), *args],
            cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
            env={**os.environ, "PYTHONIOENCODING": "utf-8"},
        )

    slugs = st.text_input("Propriétaires (slugs séparés par des virgules, vide = tous)")
    slug_args = [arg for slug in slugs.split(",") if slug.strip() for arg in ("--slug", slug.strip())]
    count = st.number_input("Nombre de plans à envoyer (3 pour un premier essai)", 1, 1000, 3)
    everything = st.checkbox("Tous les plans en attente (sans limite)")
    confirmed = st.checkbox("Je confirme l'appel payant au modèle OpenAI")
    left, right = st.columns(2)
    dry = left.button("Compter (gratuit)")
    go = right.button("Lancer l'extraction", type="primary", disabled=not confirmed)

    if dry or go:
        args = slug_args + (["--all"] if everything else ["--limit", str(int(count))]) + (["--dry-run"] if dry else [])
        log = st.empty()
        lines: list[str] = []
        process = run_script(*args)
        for line in process.stdout:
            lines.append(line.rstrip())
            log.code("\n".join(lines[-40:]))
        code = process.wait()
        if code == 0 and go:
            st.success("Terminé. CSV dans `data/working/exports/`.")
            st.cache_data.clear()
        elif code != 0:
            st.error(f"Le script a échoué (code {code}).")
