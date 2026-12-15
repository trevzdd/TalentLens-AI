"""Vacancies page: create a vacancy from a job description, edit, close, delete."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from talentlens.job_parser import parse_job, parse_job_file
from talentlens.text_extract import SUPPORTED_TYPES, UnreadableFile
from talentlens.ui.common import (
    PAGES, flash, languages_text, language_options, level_label, level_options, show_flash,
    skill_options, store, t, vocab,
)
from talentlens.vocab import display_language, format_languages


def _k(vid: str, name: str) -> str:
    return f"vac_{vid}_{name}"


def _languages_frame(items: list[tuple[str, str | None]]) -> pd.DataFrame:
    return pd.DataFrame({"language": [n for n, _ in items], "level": [lv or "" for _, lv in items]}, dtype=object)


def _load(vid: str, vacancy: dict | None) -> None:
    """Put a vacancy's values into the form fields (once)."""
    if st.session_state.get(_k(vid, "loaded")):
        return
    v = vocab()
    vacancy = vacancy or {}
    st.session_state[_k(vid, "title")] = vacancy.get("title", "")
    st.session_state[_k(vid, "description")] = vacancy.get("description", "")
    st.session_state[_k(vid, "must")] = v.parse_skills(vacancy.get("must_skills", ""))
    st.session_state[_k(vid, "nice")] = v.parse_skills(vacancy.get("nice_skills", ""))
    st.session_state[_k(vid, "langs")] = _languages_frame(v.parse_languages(vacancy.get("languages", "")))
    st.session_state[_k(vid, "min_exp")] = float(vacancy.get("min_experience") or 0)
    st.session_state[_k(vid, "langs_version")] = 0
    st.session_state[_k(vid, "loaded")] = True


def _forget(vid: str) -> None:
    for key in [k for k in st.session_state if str(k).startswith(f"vac_{vid}_")]:
        del st.session_state[key]


def _extract(vid: str) -> None:
    """Button callback: fill the form from the pasted or uploaded job description."""
    file = st.session_state.get(_k(vid, "file"))
    text = st.session_state.get(_k(vid, "description"), "")
    try:
        if file is not None:
            job, text = parse_job_file(file.name, file.getvalue(), vocab())
            st.session_state[_k(vid, "description")] = text
        elif text.strip():
            job = parse_job(text, vocab())
        else:
            st.session_state[_k(vid, "notes")] = [t("vacancy.paste_first")]
            return
    except UnreadableFile as error:
        st.session_state[_k(vid, "notes")] = [t("upload.unreadable", file=file.name, reason=t(f"unreadable.{error.code}"))]
        return
    if job.title:
        st.session_state[_k(vid, "title")] = job.title
    st.session_state[_k(vid, "must")] = job.must_skills
    st.session_state[_k(vid, "nice")] = job.nice_skills
    st.session_state[_k(vid, "langs")] = _languages_frame(job.languages)
    st.session_state[_k(vid, "langs_version")] = st.session_state.get(_k(vid, "langs_version"), 0) + 1
    st.session_state[_k(vid, "min_exp")] = float(job.min_experience)
    st.session_state[_k(vid, "notes")] = [t("vacancy.extracted")] + [t(f"jobnote.{n}") for n in job.notes]


def vacancy_form(vacancy: dict | None) -> None:
    """Create (vacancy None) or edit a vacancy."""
    vid = vacancy["id"] if vacancy else "new"
    _load(vid, vacancy)

    st.text_area(t("vacancy.description"), key=_k(vid, "description"), height=160,
                 placeholder=t("vacancy.description_placeholder"))
    st.file_uploader(t("vacancy.file"), type=SUPPORTED_TYPES, key=_k(vid, "file"), help=t("vacancy.file_help"))
    st.button("✨ " + t("vacancy.extract"), on_click=_extract, args=(vid,), key=_k(vid, "extract_btn"))
    for note in st.session_state.get(_k(vid, "notes"), []):
        st.caption("• " + note)

    st.text_input(t("vacancy.title"), key=_k(vid, "title"))
    must = st.session_state[_k(vid, "must")]
    nice = st.session_state[_k(vid, "nice")]
    c1, c2 = st.columns(2)
    c1.multiselect(t("vacancy.must"), skill_options(must, nice), key=_k(vid, "must"),
                   accept_new_options=True, help=t("vacancy.must_help"), placeholder=t("common.choose"))
    c2.multiselect(t("vacancy.nice"), skill_options(must, nice), key=_k(vid, "nice"),
                   accept_new_options=True, help=t("vacancy.nice_help"), placeholder=t("common.choose"))

    c1, c2 = st.columns([2, 1])
    with c1:
        st.markdown(t("vacancy.languages"))
        names = language_options()
        langs = st.data_editor(
            st.session_state[_k(vid, "langs")],
            key=_k(vid, f"langs_editor_{st.session_state[_k(vid, 'langs_version')]}"),
            num_rows="dynamic",
            hide_index=True,
            width="stretch",
            column_config={
                "language": st.column_config.SelectboxColumn(
                    t("vacancy.language"), options=names, required=True,
                ),
                "level": st.column_config.SelectboxColumn(
                    t("vacancy.min_level"), options=level_options(), help=t("vacancy.level_help"),
                ),
            },
        )
        st.caption(", ".join(display_language(n, st.session_state.get("lang", "en")) for n in langs["language"].dropna()))
    c2.number_input(t("vacancy.min_experience"), min_value=0.0, max_value=40.0, step=0.5, format="%.1f",
                    key=_k(vid, "min_exp"))

    title = st.session_state[_k(vid, "title")].strip()
    if st.button(t("vacancy.save"), type="primary", key=_k(vid, "save"), disabled=not title):
        lang_items = [
            (row["language"], row["level"] or None)
            for _, row in langs.dropna(subset=["language"]).iterrows()
            if row["language"]
        ]
        saved_id = store().save_vacancy(
            {
                "id": vacancy["id"] if vacancy else "",
                "title": title,
                "description": st.session_state[_k(vid, "description")],
                "must_skills": ", ".join(st.session_state[_k(vid, "must")]),
                "nice_skills": ", ".join(st.session_state[_k(vid, "nice")]),
                "languages": format_languages(lang_items),
                "min_experience": st.session_state[_k(vid, "min_exp")],
                "state": vacancy["state"] if vacancy else "open",
                "created": vacancy["created"] if vacancy else "",
            }
        )
        _forget(vid)
        flash(t("vacancy.saved", id=saved_id, title=title))
        st.rerun()
    if not title:
        st.caption(t("vacancy.need_title"))


def render() -> None:
    s = store()
    st.title(t("vacancies.title"))
    st.caption(t("vacancies.caption"))
    show_flash()

    vacancies = s.vacancies()
    with st.expander("➕ " + t("vacancies.new"), expanded=vacancies.empty):
        vacancy_form(None)

    st.divider()
    if vacancies.empty:
        st.info(t("vacancies.empty"))
        return

    linked = s.candidates()["vacancy_id"].value_counts()
    table = pd.DataFrame(
        {
            "id": vacancies["id"],
            "title": vacancies["title"],
            "state": vacancies["state"].map(lambda x: t(f"vacancy.state_{x}")),
            "candidates": vacancies["id"].map(linked).fillna(0).astype(int),
            "must": vacancies["must_skills"],
            "languages": vacancies["languages"].map(languages_text),
            "min_experience": vacancies["min_experience"],
            "created": vacancies["created"].str[:10],
        }
    )
    st.caption(t("vacancies.select_hint"))
    event = st.dataframe(
        table,
        key="vac_table",
        hide_index=True,
        width="stretch",
        on_select="rerun",
        selection_mode="single-row",
        column_config={
            "id": st.column_config.TextColumn(t("field.id"), width="small"),
            "title": t("vacancy.title"),
            "state": t("vacancy.state"),
            "candidates": st.column_config.NumberColumn(t("vacancies.linked")),
            "must": t("vacancy.must"),
            "languages": t("vacancy.languages_short"),
            "min_experience": st.column_config.NumberColumn(t("vacancy.min_experience"), format="%.1f"),
            "created": t("field.added"),
        },
    )
    if not event.selection.rows:
        return

    vacancy = s.vacancy(table.iloc[event.selection.rows[0]]["id"])
    st.divider()
    st.subheader(f"💼 {vacancy['id']} · {vacancy['title']}")
    c1, c2, c3 = st.columns(3)
    if c1.button("🔎 " + t("vacancies.find"), type="primary"):
        st.session_state.search_vacancy = vacancy["id"]
        st.switch_page(PAGES["search"])
    is_open = vacancy["state"] == "open"
    if c2.button(t("vacancies.close") if is_open else t("vacancies.reopen")):
        s.save_vacancy({**vacancy, "state": "closed" if is_open else "open"})
        flash(t("vacancies.state_changed"))
        st.rerun()
    with c3:
        sure = st.checkbox(t("vacancies.confirm_delete"))
        if st.button(t("vacancies.delete"), disabled=not sure):
            s.delete_vacancy(vacancy["id"])
            _forget(vacancy["id"])
            flash(t("vacancies.deleted", id=vacancy["id"]))
            st.rerun()

    with st.expander("✏️ " + t("vacancies.edit"), expanded=True):
        vacancy_form(vacancy)

    st.caption(t("vacancy.level_note", any=level_label(None)))
