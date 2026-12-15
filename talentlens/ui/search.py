"""Find candidates page: rank the base against a vacancy and build a shortlist."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from talentlens.matching import Requirements, rank_candidates
from talentlens.storage import STATUSES
from talentlens.ui.common import (
    PAGES, csv_bytes, flash, languages_text, show_flash, status_label, store, t, table_key,
    vacancy_label, vocab,
)
from talentlens.vocab import get_vocabulary


@st.cache_data(show_spinner=False, max_entries=30)
def _rank(pool: pd.DataFrame, vacancy: dict, custom: tuple) -> pd.DataFrame:
    voc = get_vocabulary({name: list(syn) for name, syn in custom})
    return rank_candidates(pool, Requirements.from_vacancy(vacancy, voc), voc)


def requirements_summary(vacancy: dict) -> None:
    rows = [
        (t("vacancy.must"), vacancy["must_skills"] or "—"),
        (t("vacancy.nice"), vacancy["nice_skills"] or "—"),
        (t("vacancy.languages_short"), languages_text(vacancy["languages"]) or "—"),
        (t("vacancy.min_experience"), f"{float(vacancy['min_experience'] or 0):.1f}"),
    ]
    st.markdown("\n".join(f"- **{label}:** {value}" for label, value in rows))


def explain(row: pd.Series) -> None:
    """Why a candidate got this score."""
    c1, c2, c3, c4 = st.columns(4)
    c1.metric(t("result.must_points"), f"{row['must_points']:.0f}")
    c2.metric(t("result.nice_points"), f"{row['nice_points']:.0f}")
    c3.metric(t("result.language_points"), f"{row['language_points']:.0f}")
    c4.metric(t("result.experience_points"), f"{row['experience_points']:.0f}")
    lines = [
        ("✅", t("result.matched_skills"), row["matched_skills"]),
        ("❌", t("result.missing_skills"), row["missing_skills"]),
        ("➕", t("result.matched_nice"), row["matched_nice"]),
        ("✅", t("result.matched_languages"), languages_text(row["matched_languages"])),
        ("❔", t("result.languages_to_check"), languages_text(row["languages_to_check"])),
        ("❌", t("result.missing_languages"), languages_text(row["missing_languages"])),
    ]
    st.markdown("\n".join(f"- {icon} {label}: {value}" for icon, label, value in lines if value))
    exp_icon = "✅" if row["meets_experience"] else "❌"
    st.markdown(f"- {exp_icon} {t('field.experience')}: {float(row['experience']):.1f}")
    contacts = " · ".join(x for x in [row["email"], row["phone"]] if x)
    if contacts:
        st.markdown(f"📇 {contacts}")
    file = store().cv_file(row["id"])
    if file:
        st.download_button(f"⬇ {file[0]}", file[1], file[0], key=f"search_cv_{row['id']}")


def render() -> None:
    s = store()
    st.title(t("search.title"))
    st.caption(t("search.caption"))
    show_flash()

    vacancies = s.vacancies()
    open_vac = vacancies[vacancies["state"] == "open"]
    candidates = s.candidates()
    if open_vac.empty:
        st.info(t("search.no_vacancies"))
        if st.button(t("search.go_vacancies"), type="primary"):
            st.switch_page(PAGES["vacancies"])
        return
    if candidates.empty:
        st.info(t("candidates.empty"))
        if st.button(t("search.go_candidates"), type="primary"):
            st.switch_page(PAGES["candidates"])
        return

    ids = list(open_vac["id"])
    if st.session_state.get("search_vacancy") not in ids:
        st.session_state.search_vacancy = ids[-1]
    vacancy_id = st.selectbox(
        t("search.vacancy"), ids, key="search_vacancy", format_func=lambda v: vacancy_label(vacancies, v)
    )
    vacancy = s.vacancy(vacancy_id)
    requirements_summary(vacancy)
    if Requirements.from_vacancy(vacancy, vocab()).is_empty():
        st.warning(t("search.empty_requirements"))
        return

    with st.expander("⚙️ " + t("search.settings"), expanded=False):
        c1, c2, c3 = st.columns(3)
        excluded = c1.multiselect(
            t("search.exclude"), STATUSES, default=["Hired", "Rejected"], format_func=status_label, placeholder=t("common.choose"),
            key="search_exclude",
        )
        min_score = c2.slider(t("search.min_score"), 0, 100, 50, step=5, key="search_min_score")
        top_n = c3.number_input(t("search.top_n"), min_value=1, max_value=1000, value=20, key="search_top_n")
        only_must = st.checkbox(t("search.only_must"), key="search_only_must")

    pool = candidates[~candidates["status"].isin(excluded)]
    custom = tuple(sorted((k, tuple(v)) for k, v in s.custom_skills().items()))
    ranked = _rank(pool, vacancy, custom)
    shown = ranked[ranked["score"] >= min_score]
    below = len(ranked) - len(shown)
    if only_must:
        shown = shown[shown["has_all_must"]]
    no_must = len(ranked) - below - len(shown)
    shown = shown.head(int(top_n)).reset_index(drop=True)

    parts = [t("search.summary", shown=len(shown), total=len(candidates))]
    if excluded:
        parts.append(t("search.summary_excluded", n=len(candidates) - len(pool)))
    parts.append(t("search.summary_below", n=below))
    if only_must:
        parts.append(t("search.summary_no_must", n=no_must))
    st.caption(" · ".join(parts))

    if shown.empty:
        st.info(t("search.nobody"))
        return

    table = pd.DataFrame(
        {
            "select": False,
            "name": shown["name"],
            "score": shown["score"],
            "has_all_must": shown["has_all_must"],
            "matched_skills": shown["matched_skills"],
            "missing_skills": shown["missing_skills"],
            "matched_nice": shown["matched_nice"],
            "languages": shown["matched_languages"].map(languages_text),
            "to_check": shown["languages_to_check"].map(languages_text),
            "experience": shown["experience"],
            "status": shown["status"].map(status_label),
            "email": shown["email"],
            "phone": shown["phone"],
            "id": shown["id"],
        }
    )
    picked = st.data_editor(
        table,
        key=table_key("shortlist", table),
        hide_index=True,
        width="stretch",
        disabled=[c for c in table.columns if c != "select"],
        column_config={
            "select": st.column_config.CheckboxColumn("✔", help=t("search.select_help"), width="small"),
            "name": t("field.name"),
            "score": st.column_config.ProgressColumn(t("result.score"), min_value=0, max_value=100, format="%.0f"),
            "has_all_must": st.column_config.CheckboxColumn(t("result.has_all_must")),
            "matched_skills": t("result.matched_skills"),
            "missing_skills": t("result.missing_skills"),
            "matched_nice": t("result.matched_nice"),
            "languages": t("result.matched_languages"),
            "to_check": t("result.languages_to_check"),
            "experience": st.column_config.NumberColumn(t("field.experience"), format="%.1f"),
            "status": t("field.status"),
            "email": t("field.email"),
            "phone": t("field.phone"),
            "id": st.column_config.TextColumn(t("field.id"), width="small"),
        },
    )
    selected = list(picked.loc[picked["select"], "id"])

    c1, c2, c3 = st.columns([1, 1, 1])
    new_status = c1.selectbox(t("search.move_to"), STATUSES, index=1, format_func=status_label, key="search_status")
    c2.write("")
    c2.write("")
    if c2.button(t("search.move", n=len(selected)), type="primary", disabled=not selected):
        s.set_status(selected, new_status, vacancy_id)
        flash(t("search.moved", n=len(selected), status=status_label(new_status), vacancy=vacancy["title"]))
        st.rerun()
    c3.write("")
    c3.write("")
    c3.download_button("⬇ " + t("search.export"), csv_bytes(table.drop(columns="select")), "shortlist.csv", "text/csv")

    st.divider()
    who = st.selectbox(
        t("search.explain"), list(shown.index),
        format_func=lambda i: f"{shown.loc[i, 'name']} — {shown.loc[i, 'score']:.0f}",
        key=table_key("search_explain", table),
    )
    explain(shown.loc[who])

    with st.expander(t("search.how_title")):
        st.markdown(t("search.how"))
