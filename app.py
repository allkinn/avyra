from __future__ import annotations

import json
import os
import re
from datetime import date
from pathlib import Path

import pandas as pd
import streamlit as st
from dotenv import load_dotenv

from litreview.analyzer import analyze_research_document
from litreview.config import APP_NAME, DEFAULT_CLUSTERS, PDF_DIR, default_date_window
from litreview.db import (
    create_run, get_papers, get_runs, init_db, latest_analysis, latest_paper_file,
    save_analysis, save_paper_file, update_run_results, upsert_paper,
)
from litreview.document import extract_document_text, extract_pdf_pages
from litreview.exporters import export_bibtex, export_csv, export_xlsx
from litreview.llm import llm_configured
from litreview.paper_analysis import analyze_paper_fulltext
from litreview.scoring import score_relevance
from litreview.sources import deduplicate_papers, search_all

load_dotenv()

st.set_page_config(page_title=APP_NAME, page_icon="◈", layout="wide", initial_sidebar_state="expanded")
init_db()
os.makedirs(PDF_DIR, exist_ok=True)

AVYRA_CSS = """
<style>
:root {
  --avyra-bg: #0B1118; --avyra-surface: #111B25; --avyra-elevated: #1C2A36;
  --avyra-primary: #62E6D0; --avyra-secondary: #8AA9FF;
  --avyra-text: #E8EFF5; --avyra-muted: #91A2B1;
  --avyra-border: rgba(145,162,177,.16);
}
.stApp { background: radial-gradient(ellipse at 18% -12%, rgba(98,230,208,.10), transparent 34%), var(--avyra-bg); color: var(--avyra-text); }
[data-testid="stHeader"] { background: rgba(11,17,24,.72); }
[data-testid="stSidebar"] { background: #0E1720; border-right: 1px solid var(--avyra-border); }
html, body, [class*="css"] { font-family: 'Inter', 'Segoe UI', sans-serif; }
h1, h2, h3 { font-family: 'Space Grotesk', sans-serif !important; letter-spacing: -.035em; }
.avyra-brand { display:flex; align-items:center; gap:14px; padding:18px 0 22px; border-bottom:1px solid var(--avyra-border); margin-bottom:24px; }
.avyra-symbol { width:44px; height:44px; display:grid; place-items:center; border:1px solid rgba(98,230,208,.38); border-radius:13px; background:rgba(98,230,208,.08); color:var(--avyra-primary); font:700 25px 'Space Grotesk', 'Segoe UI', sans-serif; }
.avyra-name { color:var(--avyra-text); font:700 25px 'Space Grotesk', 'Segoe UI', sans-serif; letter-spacing:.14em; line-height:1.1; }
.avyra-kicker { color:var(--avyra-muted); font:500 10px 'IBM Plex Mono', 'Consolas', monospace; letter-spacing:.16em; margin-top:5px; }
.avyra-hero { padding:2px 0 20px; }
.avyra-hero h1 { font-size: clamp(2rem, 4vw, 2.8rem); margin:0; }
.avyra-hero p { color:var(--avyra-muted); margin:.45rem 0 0; font-size:.94rem; }
[data-testid="stMetric"] { background:linear-gradient(145deg, rgba(28,42,54,.88), rgba(17,27,37,.92)); border:1px solid var(--avyra-border); border-radius:14px; padding:14px 16px; }
[data-testid="stMetricLabel"] { color:var(--avyra-muted); }
[data-testid="stMetricValue"] { font-family:'Space Grotesk', 'Segoe UI', sans-serif; }
.stTabs [data-baseweb="tab-list"] { gap:7px; border-bottom:1px solid var(--avyra-border); }
.stTabs [data-baseweb="tab"] { border-radius:9px 9px 0 0; padding:10px 15px; }
.stTabs [aria-selected="true"] { color:var(--avyra-primary) !important; border-bottom-color:var(--avyra-primary) !important; }
.stButton > button[kind="primary"], .stDownloadButton > button { border-radius:10px; font-weight:600; }
.stButton > button[kind="primary"] { background:var(--avyra-primary); color:#071511; border:1px solid var(--avyra-primary); }
.stButton > button[kind="primary"]:hover { background:#8AF1E1; border-color:#8AF1E1; color:#071511; }
[data-testid="stDataFrame"] { border:1px solid var(--avyra-border); border-radius:12px; overflow:hidden; }
[data-testid="stExpander"] { border:1px solid var(--avyra-border); border-radius:11px; }
[data-testid="stFileUploader"] section { background:rgba(17,27,37,.7); border:1px dashed rgba(98,230,208,.35); }
code, pre { font-family:'IBM Plex Mono', 'Consolas', monospace !important; }
small, .stCaption { color:var(--avyra-muted); }
</style>
"""
st.markdown(AVYRA_CSS, unsafe_allow_html=True)

st.markdown("""
<div class="avyra-brand">
  <div class="avyra-symbol">
    <svg viewBox="0 0 120 120" width="35" height="35" aria-hidden="true">
      <path d="M22 91 55 25c2.2-4.5 6.8-4.5 9 0l34 66" fill="none" stroke="#62E6D0" stroke-width="8" stroke-linecap="round" stroke-linejoin="round"/>
      <path d="M39 72h42" fill="none" stroke="#E8EFF5" stroke-width="5.5" stroke-linecap="round"/>
      <circle cx="60" cy="51" r="5.5" fill="#62E6D0"/>
    </svg>
  </div>
  <div>
    <div class="avyra-name">AVYRA</div>
    <div class="avyra-kicker">AUTONOMOUS RESEARCH INTELLIGENCE</div>
  </div>
</div>
<div class="avyra-hero">
  <h1>Discover deeply. Decide with evidence.</h1>
  <p>Turn research documents into structured discovery, ranked literature, and verifiable evidence.</p>
</div>
""", unsafe_allow_html=True)

if "profile" not in st.session_state:
    st.session_state.profile = None
if "run_id" not in st.session_state:
    st.session_state.run_id = None
if "search_errors" not in st.session_state:
    st.session_state.search_errors = []


def compact_profile(profile: dict) -> dict:
    return {k: profile.get(k) for k in ["title", "topic", "objective", "object", "methods", "variables", "keywords", "clusters", "analysis_mode"]}


def safe_pdf_filename(paper_id: int, filename: str) -> str:
    stem = re.sub(r"[^a-zA-Z0-9_-]+", "_", Path(filename).stem)[:35] or "paper"
    return str(Path(PDF_DIR) / f"paper_{paper_id}_{stem}.pdf")


tab_setup, tab_search, tab_library, tab_analysis, tab_history = st.tabs([
    "Research Profile", "Discovery", "Library", "Evidence Review", "Activity"
])

with tab_setup:
    st.subheader("Masukkan dokumen rencana TA")
    uploaded = st.file_uploader("Upload rencana TA", type=["pdf", "docx", "txt"], key="ta_document")
    col_a, col_b = st.columns([1, 1])
    with col_a:
        manual_topic = st.text_input("Topik/judul (opsional, untuk koreksi hasil ekstraksi)")
        manual_objective = st.text_area("Tujuan penelitian (opsional)", height=100)
    with col_b:
        manual_methods = st.text_input("Metode utama, pisahkan dengan koma")
        manual_variables = st.text_input("Variabel/parameter, pisahkan dengan koma")

    use_llm = st.checkbox("Gunakan LLM untuk ekstraksi profil TA", value=False, disabled=not llm_configured(),
                          help="Memerlukan LLM_API_KEY dan LLM_MODEL pada file .env.")
    if not llm_configured():
        st.info("Mode lokal aktif. Ekstraksi awal memakai heuristik; konfigurasi LLM opsional tersedia di README.")

    if st.button("Analisis dokumen TA", type="primary", disabled=uploaded is None):
        try:
            text = extract_document_text(uploaded.name, uploaded.getvalue())
            with st.spinner("Menganalisis struktur dokumen..."):
                profile = analyze_research_document(text, use_llm=use_llm)
            if manual_topic.strip():
                profile["topic"] = manual_topic.strip()
                profile["title"] = manual_topic.strip()
            if manual_objective.strip():
                profile["objective"] = manual_objective.strip()
            if manual_methods.strip():
                profile["methods"] = [x.strip() for x in manual_methods.split(",") if x.strip()]
            if manual_variables.strip():
                profile["variables"] = [x.strip() for x in manual_variables.split(",") if x.strip()]
            st.session_state.profile = profile
            st.session_state.ta_text = text
            st.success(f"Profil TA berhasil dibuat ({profile.get('analysis_mode', 'heuristic')}).")
            if profile.get("analysis_warning"):
                st.warning(f"LLM gagal; sistem memakai ekstraksi lokal. Detail: {profile['analysis_warning']}")
        except Exception as exc:
            st.error(str(exc))

    profile = st.session_state.profile
    if profile:
        st.divider()
        st.subheader("Profil penelitian hasil ekstraksi")
        st.caption(f"Mode ekstraksi: {profile.get('analysis_mode', 'heuristic')}")
        profile["title"] = st.text_input("Judul kerja", value=profile.get("title", ""), key="profile_title")
        profile["topic"] = st.text_area("Topik penelitian", value=profile.get("topic", ""), height=70, key="profile_topic")
        profile["objective"] = st.text_area("Tujuan penelitian", value=profile.get("objective", ""), height=100, key="profile_objective")
        profile["object"] = st.text_input("Objek/sistem yang diteliti", value=profile.get("object", ""), key="profile_object")
        profile["methods"] = [x.strip() for x in st.text_input("Metode", value=", ".join(profile.get("methods", [])), key="profile_methods").split(",") if x.strip()]
        profile["variables"] = [x.strip() for x in st.text_input("Variabel/parameter", value=", ".join(profile.get("variables", [])), key="profile_variables").split(",") if x.strip()]
        profile["keywords"] = [x.strip() for x in st.text_area("Kata kunci", value=", ".join(profile.get("keywords", [])), height=80, key="profile_keywords").replace("\n", ",").split(",") if x.strip()]
        st.markdown("**Research clusters dan query**")
        cluster_json = st.text_area("Edit clusters (JSON)", value=json.dumps(profile.get("clusters", DEFAULT_CLUSTERS), ensure_ascii=False, indent=2), height=320)
        try:
            edited_clusters = json.loads(cluster_json)
            if isinstance(edited_clusters, list):
                profile["clusters"] = edited_clusters
                st.session_state.profile = profile
            else:
                st.warning("Format clusters harus berupa array JSON.")
        except json.JSONDecodeError as exc:
            st.warning(f"JSON clusters belum valid: {exc}")
        with st.expander("Ringkasan/abstrak yang diekstrak"):
            st.write(profile.get("abstract_or_summary") or "Tidak ditemukan bagian abstrak/summary secara otomatis.")

with tab_search:
    st.subheader("Pencarian literatur multi-database")
    st.caption("OpenAlex dapat berjalan tanpa API key untuk pemakaian dasar. Key gratis direkomendasikan untuk kuota personal yang lebih besar; pengaturan ada di file .env.")
    profile = st.session_state.profile
    if not profile:
        st.warning("Analisis dokumen TA terlebih dahulu di tab Setup TA.")
    else:
        start_default, end_default = default_date_window()
        col1, col2, col3 = st.columns(3)
        with col1:
            start_date = st.date_input("Dari tanggal", value=start_default)
        with col2:
            end_date = st.date_input("Sampai tanggal", value=end_default)
        with col3:
            max_per_query = st.number_input("Maksimum hasil per query per sumber", min_value=5, max_value=100, value=25, step=5)
        sources = st.multiselect("Database", ["OpenAlex", "Crossref", "Semantic Scholar"], default=["OpenAlex", "Crossref", "Semantic Scholar"])
        clusters = profile.get("clusters", [])
        all_queries = []
        for cluster in clusters:
            for query in cluster.get("queries", []):
                if query and query not in all_queries:
                    all_queries.append(query)
        default_query_text = "\n".join(all_queries)
        query_text = st.text_area("Search queries (satu query per baris)", value=default_query_text, height=180)
        query_list = [q.strip() for q in query_text.splitlines() if q.strip()]
        st.caption(f"{len(query_list)} query aktif · {len(sources)} database dipilih")
        if st.button("Mulai autonomous search", type="primary", disabled=not query_list or not sources or start_date > end_date):
            run_id = create_run(compact_profile(profile), start_date.isoformat(), end_date.isoformat(), query_list, sources)
            all_records = []
            errors = []
            progress = st.progress(0.0)
            status = st.empty()
            total_steps = len(query_list)
            for index, query in enumerate(query_list, start=1):
                status.text(f"Mencari query {index}/{total_steps}: {query}")
                records, query_errors = search_all(query, start_date, end_date, int(max_per_query), sources)
                for record in records:
                    record["_query"] = query
                all_records.extend(records)
                errors.extend([f"Query [{query}] — {err}" for err in query_errors])
                progress.progress(index / total_steps)
            unique_records = deduplicate_papers(all_records)
            saved = 0
            for paper in unique_records:
                relevance = score_relevance(paper, profile)
                upsert_paper(paper, run_id, "; ".join(paper.get("matched_queries", [])), relevance)
                saved += 1
            update_run_results(run_id, saved, "\n".join(errors))
            st.session_state.run_id = run_id
            st.session_state.search_errors = errors
            st.success(f"Pencarian selesai. {len(all_records)} record mentah → {saved} paper unik disimpan.")
            if errors:
                with st.expander(f"{len(errors)} pesan dari database"):
                    for err in errors:
                        st.warning(err)

        if st.session_state.run_id:
            st.caption(f"Run aktif: #{st.session_state.run_id}")
            if st.button("Muat hasil run aktif"):
                st.rerun()
            papers = get_papers(st.session_state.run_id)
            if papers:
                st.subheader("Hasil ranking")
                view = pd.DataFrame([{
                    "Title": p["title"], "Year": p["year"], "Publication date": p.get("publication_date"),
                    "Date uncertain": bool(p.get("date_filter_uncertain")), "Relevance": p["relevance_score"],
                    "Venue": p["venue"], "DOI": p["doi"], "Sources": ", ".join(json.loads(p["sources_json"] or "[]")),
                    "Retracted": bool(p["is_retracted"]),
                } for p in papers])
                st.dataframe(view, use_container_width=True, hide_index=True)

with tab_library:
    st.subheader("Paper library")
    papers = get_papers(st.session_state.run_id) if st.session_state.run_id else get_papers()
    if not papers:
        st.info("Belum ada paper. Jalankan pencarian terlebih dahulu.")
    else:
        col1, col2, col3, col4 = st.columns(4)
        col1.metric("Paper", len(papers))
        col2.metric("Dengan DOI", sum(bool(p.get("doi")) for p in papers))
        col3.metric("Ditandai retracted", sum(bool(p.get("is_retracted")) for p in papers))
        col4.metric("Ada OA PDF", sum(bool(p.get("open_access_pdf")) for p in papers))
        min_score = st.slider("Minimum relevance score", 0, 100, 0)
        filtered = [p for p in papers if (p.get("relevance_score") or 0) >= min_score]
        table = pd.DataFrame([{
            "Title": p["title"], "Year": p["year"], "Publication date": p.get("publication_date"),
            "Date uncertain": bool(p.get("date_filter_uncertain")), "Relevance": p["relevance_score"],
            "Venue": p["venue"], "DOI": p["doi"], "Retracted": bool(p["is_retracted"]),
        } for p in filtered])
        st.subheader("Shortlists otomatis")
        top20 = filtered[:20]
        top10 = filtered[:10]
        top5 = filtered[:5]
        metric_cols = st.columns(3)
        metric_cols[0].metric("Top 20 relevan", len(top20))
        metric_cols[1].metric("Top 10 shortlist", len(top10))
        metric_cols[2].metric("Top 5 prioritas baca", len(top5))
        shortlist_tabs = st.tabs(["20 paper relevan", "10 shortlist", "5 prioritas baca"])
        for shortlist_tab, shortlist_rows, label in [
            (shortlist_tabs[0], top20, "top20"),
            (shortlist_tabs[1], top10, "top10"),
            (shortlist_tabs[2], top5, "top5"),
        ]:
            with shortlist_tab:
                shortlist_df = pd.DataFrame([{
                    "Title": p["title"], "Year": p["year"], "Relevance": p["relevance_score"],
                    "Venue": p["venue"], "DOI": p["doi"], "Retracted": bool(p["is_retracted"]),
                } for p in shortlist_rows])
                st.dataframe(shortlist_df, use_container_width=True, hide_index=True)
                st.download_button(
                    f"Export {label.upper()} XLSX", export_xlsx(shortlist_rows),
                    f"avyra_{label}.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    key=f"download_{label}",
                )
        st.download_button("Export seluruh hasil XLSX", export_xlsx(filtered), "avyra_all_ranked_papers.xlsx", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        st.download_button("Export seluruh hasil CSV", export_csv(filtered), "avyra_all_ranked_papers.csv", mime="text/csv")
        st.download_button("Export seluruh hasil BibTeX", export_bibtex(filtered), "avyra_references.bib", mime="application/x-bibtex")
        st.caption("Top 20/10/5 adalah shortlist berbasis relevance score, bukan putusan akhir bahwa paper wajib dikutip. Skor relevansi dihitung dari metadata dan abstrak, bukan penilaian ahli.")
        with st.expander("Rincian alasan ranking"):
            for p in filtered[:30]:
                relevance = json.loads(p.get("relevance_json") or "{}")
                st.markdown(f"**{p['relevance_score'] or 0:.1f} — {p['title']}**")
                st.json({"components": relevance.get("relevance_components"), "matched_terms": relevance.get("relevance_explanations"), "note": relevance.get("relevance_note")})

with tab_analysis:
    st.subheader("Analisis full-text paper")
    if not llm_configured():
        st.warning("Analisis full-text berbasis AI membutuhkan LLM_API_KEY dan LLM_MODEL. Impor PDF dan simpan file tetap tersedia setelah LLM dikonfigurasi.")
    papers = get_papers(st.session_state.run_id) if st.session_state.run_id else get_papers()
    if not papers:
        st.info("Belum ada paper di library.")
    else:
        choices = {f"{p['title'][:110]} ({p.get('year') or 'n.d.'}) — ID {p['id']}": p for p in papers}
        selected_label = st.selectbox("Pilih paper", list(choices.keys()))
        selected_paper = choices[selected_label]
        existing_file = latest_paper_file(selected_paper["id"])
        if selected_paper.get("open_access_pdf"):
            st.markdown(f"[Buka tautan Open Access PDF]({selected_paper['open_access_pdf']})")
        if existing_file and os.path.exists(existing_file):
            st.success(f"PDF sudah terpasang: {Path(existing_file).name}")
        pdf_upload = st.file_uploader("Import PDF paper", type=["pdf"], key=f"paper_pdf_{selected_paper['id']}")
        if pdf_upload and st.button("Simpan PDF untuk paper ini"):
            target = safe_pdf_filename(selected_paper["id"], pdf_upload.name)
            Path(target).write_bytes(pdf_upload.getvalue())
            save_paper_file(selected_paper["id"], target)
            st.success("PDF tersimpan di folder data/pdfs.")
        latest = latest_analysis(selected_paper["id"])
        if latest:
            st.metric("Evidence Quality Score", latest["evidence_score"] if latest["evidence_score"] is not None else "Belum cukup bukti terverifikasi")
            analysis = latest["analysis"]
            analysis_sections = [
                ("Tujuan penelitian", "objective"),
                ("Experimental setup", "experimental_setup"),
                ("Hardware dan sensor", "hardware_and_sensors"),
                ("Metode dan algoritma", "methods_and_algorithms"),
                ("Gangguan yang diuji", "disturbances_tested"),
                ("Parameter dan metrik", "parameters_and_metrics"),
                ("Hasil utama", "main_results"),
                ("Keterbatasan", "limitations"),
                ("Hubungan terhadap TA", "relation_to_target_research"),
            ]
            for label, field in analysis_sections:
                value = analysis.get(field)
                if value:
                    with st.expander(label):
                        st.write(value)
            st.markdown("**Evidence per dimensi**")
            for dimension in analysis.get("dimensions", []):
                score = dimension.get("score")
                score_label = f"{score}/100" if score is not None else "Belum dinilai"
                st.markdown(f"**{dimension.get('key', 'Dimension')} — {score_label}**")
                st.write(dimension.get("rationale", ""))
                for evidence in dimension.get("verified_evidence", []):
                    st.caption(f"PDF halaman {evidence.get('page')}: “{evidence.get('quote')}”")
                if not dimension.get("evidence_verified"):
                    st.caption("Tidak ada kutipan yang berhasil diverifikasi untuk dimensi ini.")
        current_file = latest_paper_file(selected_paper["id"])
        if st.button("Analisis PDF dengan LLM", type="primary", disabled=(not llm_configured() or not current_file or not os.path.exists(current_file))):
            try:
                pdf_bytes = Path(current_file).read_bytes()
                pages = extract_pdf_pages(pdf_bytes)
                with st.spinner("Menganalisis isi paper dan memverifikasi kutipan halaman..."):
                    analysis, score = analyze_paper_fulltext(pages, selected_paper, st.session_state.profile or {})
                save_analysis(selected_paper["id"], analysis, score)
                st.success("Analisis selesai. Kutipan yang tidak ditemukan persis pada halaman PDF diabaikan.")
                st.rerun()
            except Exception as exc:
                st.error(f"Analisis gagal: {exc}")

with tab_history:
    st.subheader("Riwayat pencarian")
    runs = get_runs()
    if not runs:
        st.info("Belum ada riwayat pencarian.")
    else:
        history = []
        for run in runs:
            history.append({
                "Run": run["id"], "Created": run["created_at"], "From": run["start_date"], "To": run["end_date"],
                "Papers": run["result_count"], "Queries": len(json.loads(run["queries_json"])),
                "Sources": ", ".join(json.loads(run["sources_json"])),
            })
        st.dataframe(pd.DataFrame(history), use_container_width=True, hide_index=True)
        run_choice = st.selectbox("Pilih run untuk dibuka", [r["id"] for r in runs])
        if st.button("Buka run"):
            st.session_state.run_id = int(run_choice)
            st.rerun()
        selected_run = next(r for r in runs if r["id"] == run_choice)
        if selected_run.get("error_log"):
            with st.expander("Log error dari run ini"):
                st.code(selected_run["error_log"])

st.divider()
st.caption("AVYRA MVP · Data disimpan lokal di folder data/. Verifikasi manual tetap diperlukan sebelum paper dikutip sebagai dasar klaim ilmiah.")
