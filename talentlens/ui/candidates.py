"""Candidates page: add CVs, browse and filter the base, edit a candidate."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from talentlens.cv_parser import parse_cv_file
from talentlens.storage import STATUSES
from talentlens.text_extract import SUPPORTED_TYPES, UnreadableFile, unpack_uploads
from talentlens.ui.common import (
    csv_bytes, flash, languages_text, notes_text, show_flash, status_label, store, t,
    table_key, vacancy_label, vocab,
)
from talentlens.vocab import format_languages

# Columns accepted when importing a table (lower case, without spaces).
IMPORT_ALIASES = {
    "name": ["name", "fullname", "candidate", "фио", "имя", "nombre", "nom", "nome", "姓名"],
    "position": ["position", "title", "desiredposition", "должность", "puesto", "poste", "职位"],
    "email": ["email", "e-mail", "mail", "почта", "correo", "邮箱"],
    "phone": ["phone", "telephone", "mobile", "телефон", "teléfono", "téléphone", "电话"],
    "experience": ["experience", "years", "опыт", "стаж", "experiencia", "expérience", "经验"],
    "skills": ["skills", "навыки", "habilidades", "compétences", "技能"],
    "languages": ["languages", "языки", "idiomas", "langues", "语言"],
    "status": ["status", "статус", "estado", "statut", "状态"],
    "source": ["source", "источник", "fuente", "来源"],
    "comment": ["comment", "comments", "notes", "комментарий", "comentario", "备注"],
}


@st.cache_data(show_spinner=False, max_entries=20)
def _parse(files: tuple, custom: tuple) -> tuple[list[dict], list[tuple[str, str]]]:
    """Read uploaded CVs. Returns (rows, problems as (file name, reason code))."""
    from talentlens.vocab import get_vocabulary

    voc = get_vocabulary({name: list(syn) for name, syn in custom})
    rows, problems = [], []
    for name, content in files:
        try:
            cv, text = parse_cv_file(name, content, voc)
        except UnreadableFile as error:
            problems.append((name, error.code))
            continue
        row = cv.as_row()
        row.update(file_name=name, cv_text=text, notes=",".join(cv.notes))
        rows.append(row)
    return rows, problems


def _open_vacancies():
    vac = store().vacancies()
    return vac, [""] + list(vac.loc[vac["state"] == "open", "id"])


# ===================================================================== adding


def upload_section(expanded: bool) -> None:
    s = store()
    vacancies, open_ids = _open_vacancies()
    round_ = st.session_state.get("upload_round", 0)

    with st.expander("📄 " + t("upload.title"), expanded=expanded):
        files = st.file_uploader(
            t("upload.files"), type=[*SUPPORTED_TYPES, "zip"], accept_multiple_files=True,
            key=f"cv_files_{round_}", help=t("upload.files_help"),
        )
        c1, c2 = st.columns(2)
        source = c1.text_input(t("field.source"), key="upload_source", placeholder=t("upload.source_placeholder"))
        vacancy_id = c2.selectbox(
            t("upload.vacancy"), open_ids, key="upload_vacancy",
            format_func=lambda v: vacancy_label(vacancies, v) if v else t("common.none"),
        )
        if not files:
            return

        custom = tuple(sorted((k, tuple(v)) for k, v in s.custom_skills().items()))
        with st.spinner(t("upload.reading")):
            uploads, problems = unpack_uploads([(f.name, f.getvalue()) for f in files])
            rows, unreadable = _parse(tuple(uploads), custom)
        for name, code in problems + unreadable:
            st.error(t("upload.unreadable", file=name, reason=t(f"unreadable.{code}")))
        if not rows:
            return

        st.caption(t("upload.check"))
        preview = pd.DataFrame(rows)[
            ["name", "position", "email", "phone", "experience", "skills", "languages", "notes", "file_name"]
        ]
        preview["notes"] = preview["notes"].map(notes_text)
        edited = st.data_editor(
            preview,
            key=table_key("cv_preview", preview),
            hide_index=True,
            num_rows="dynamic",
            width="stretch",
            disabled=["notes", "file_name"],
            column_config=candidate_columns(),
        )
        if st.button(t("upload.add", n=len(edited)), type="primary", disabled=edited.empty):
            by_file = {r["file_name"]: r for r in rows}
            contents = dict(uploads)
            new_rows = []
            for _, r in edited.iterrows():
                original = by_file.get(r.get("file_name"), {})
                new_rows.append(
                    {
                        **r.to_dict(),
                        "skills": ", ".join(vocab().parse_skills(r.get("skills"))),
                        "languages": format_languages(vocab().parse_languages(r.get("languages"))),
                        "notes": original.get("notes", ""),
                        "cv_text": original.get("cv_text", ""),
                        "file_data": contents.get(r.get("file_name")),
                        "source": source,
                        "vacancy_id": vacancy_id,
                    }
                )
            added, duplicates = s.add_candidates(new_rows)
            report_added(added, duplicates)
            st.session_state.upload_round = round_ + 1
            st.rerun()


def report_added(added: list[str], duplicates: list[tuple[str, str]]) -> None:
    flash(t("upload.added", n=len(added)))
    if duplicates:
        names = ", ".join(f"{name} ({cid})" for name, cid in duplicates)
        flash(t("upload.duplicates", names=names), "warning")


def import_section() -> None:
    round_ = st.session_state.get("upload_round", 0)
    with st.expander("📊 " + t("import.title")):
        st.caption(t("import.help"))
        file = st.file_uploader(t("import.file"), type=["csv", "xlsx"], key=f"import_{round_}")
        if file is None:
            return
        try:
            table = pd.read_excel(file, dtype=str) if file.name.lower().endswith(".xlsx") else _read_csv(file)
        except Exception as error:
            st.error(t("import.unreadable", reason=str(error)))
            return
        rows, missing = map_import_columns(table)
        if missing:
            st.error(t("import.no_name"))
            return
        st.caption(t("import.found", n=len(rows)))
        if st.button(t("import.button", n=len(rows)), type="primary"):
            for row in rows:
                row["skills"] = ", ".join(vocab().parse_skills(row.get("skills")))
                row["languages"] = format_languages(vocab().parse_languages(row.get("languages")))
                status = str(row.get("status", "")).strip().capitalize()
                row["status"] = status if status in STATUSES else "Applied"
            added, duplicates = store().add_candidates(rows)
            report_added(added, duplicates)
            st.session_state.upload_round = round_ + 1
            st.rerun()


def _read_csv(file) -> pd.DataFrame:
    raw = file.getvalue()
    for encoding in ("utf-8-sig", "cp1251", "latin-1"):
        try:
            text = raw.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    from io import StringIO

    return pd.read_csv(StringIO(text), sep=None, engine="python", dtype=str)


def map_import_columns(table: pd.DataFrame) -> tuple[list[dict], bool]:
    """Rows with the platform's field names. Returns (rows, name column missing)."""
    found = {}
    for column in table.columns:
        key = str(column).strip().lower().replace(" ", "").replace("_", "")
        for field, aliases in IMPORT_ALIASES.items():
            if key in aliases and field not in found:
                found[field] = column
    if "name" not in found:
        return [], True
    data = table[list(found.values())].rename(columns={v: k for k, v in found.items()})
    return data.fillna("").to_dict("records"), False


# ===================================================================== table


def candidate_columns() -> dict:
    return {
        "id": st.column_config.TextColumn(t("field.id"), width="small"),
        "name": st.column_config.TextColumn(t("field.name")),
        "position": st.column_config.TextColumn(t("field.position")),
        "email": st.column_config.TextColumn(t("field.email")),
        "phone": st.column_config.TextColumn(t("field.phone")),
        "experience": st.column_config.NumberColumn(t("field.experience"), min_value=0, max_value=60, step=0.5, format="%.1f"),
        "skills": st.column_config.TextColumn(t("field.skills"), help=t("field.comma_separated")),
        "languages": st.column_config.TextColumn(t("field.languages"), help=t("field.languages_help")),
        "status": st.column_config.TextColumn(t("field.status")),
        "vacancy": st.column_config.TextColumn(t("field.vacancy")),
        "source": st.column_config.TextColumn(t("field.source")),
        "added": st.column_config.TextColumn(t("field.added")),
        "notes": st.column_config.TextColumn(t("field.notes")),
        "file_name": st.column_config.TextColumn(t("field.file")),
    }


def filter_candidates(df: pd.DataFrame, vacancies: pd.DataFrame) -> pd.DataFrame:
    vacancy_ids = sorted(set(df["vacancy_id"]) - {""})
    source_names = sorted(set(df["source"]) - {""})
    # Filters with nothing to choose are left out, and the others close up the gap.
    widths = [2, 1] + [1] * (bool(vacancy_ids) + bool(source_names))
    cols = iter(st.columns(widths + [1] * (5 - len(widths))))
    query = next(cols).text_input(t("filter.search"), placeholder=t("filter.search_placeholder"), key="cand_search")
    choose = t("common.choose")
    statuses = next(cols).multiselect(t("field.status"), STATUSES, format_func=status_label, key="cand_status",
                                      placeholder=choose)
    chosen_vac = next(cols).multiselect(
        t("field.vacancy"), vacancy_ids, key="cand_vacancy", format_func=lambda v: vacancy_label(vacancies, v),
        placeholder=choose,
    ) if vacancy_ids else []
    sources = next(cols).multiselect(
        t("field.source"), source_names, key="cand_source", placeholder=choose
    ) if source_names else []

    mask = pd.Series(True, index=df.index)
    if query:
        hay = df[["id", "name", "position", "email", "phone", "skills", "languages", "comment"]].agg(" ".join, axis=1)
        hay = hay + " " + df["languages"].map(languages_text)  # "английский" finds "English" too
        for word in query.lower().split():
            mask &= hay.str.lower().str.contains(word, regex=False)
    if statuses:
        mask &= df["status"].isin(statuses)
    if chosen_vac:
        mask &= df["vacancy_id"].isin(chosen_vac)
    if sources:
        mask &= df["source"].isin(sources)
    return df[mask]


def display_table(df: pd.DataFrame, vacancies: pd.DataFrame) -> pd.DataFrame:
    out = df[["id", "name", "position", "experience", "skills", "languages", "status", "vacancy_id", "source",
              "email", "phone", "added"]].copy()
    out["status"] = out["status"].map(status_label)
    out["vacancy"] = out.pop("vacancy_id").map(lambda v: vacancy_label(vacancies, v) if v else "")
    out["languages"] = out["languages"].map(languages_text)
    out["added"] = out["added"].str[:10]
    return out[["id", "name", "position", "experience", "skills", "languages", "status", "vacancy", "source",
                "email", "phone", "added"]]


# ===================================================================== actions


def bulk_actions(ids: list[str], vacancies: pd.DataFrame) -> None:
    s = store()
    st.markdown(f"**{t('bulk.selected', n=len(ids))}**")
    c1, c2, c3 = st.columns(3)
    with c1:
        status = st.selectbox(t("bulk.status"), STATUSES, format_func=status_label, key="bulk_status")
        if st.button(t("bulk.apply_status"), key="bulk_status_btn"):
            s.set_status(ids, status)
            flash(t("bulk.status_done", n=len(ids), status=status_label(status)))
            st.rerun()
    with c2:
        options = [""] + list(vacancies["id"])
        vacancy_id = st.selectbox(
            t("bulk.vacancy"), options, key="bulk_vacancy",
            format_func=lambda v: vacancy_label(vacancies, v) if v else t("common.none"),
        )
        if st.button(t("bulk.apply_vacancy"), key="bulk_vacancy_btn"):
            for cid in ids:
                s.update_candidate(cid, {"vacancy_id": vacancy_id})
            flash(t("bulk.vacancy_done", n=len(ids)))
            st.rerun()
    with c3:
        sure = st.checkbox(t("bulk.confirm_delete", n=len(ids)), key="bulk_delete_sure")
        if st.button(t("bulk.delete"), disabled=not sure, key="bulk_delete_btn"):
            s.delete_candidates(ids)
            flash(t("bulk.deleted", n=len(ids)))
            st.rerun()


def candidate_card(candidate_id: str, vacancies: pd.DataFrame) -> None:
    s = store()
    c = s.candidate(candidate_id)
    if not c:
        return
    st.subheader(f"👤 {c['name']} · {candidate_id}")

    with st.form(f"card_{candidate_id}"):
        a, b, d = st.columns(3)
        name = a.text_input(t("field.name"), c["name"])
        position = b.text_input(t("field.position"), c["position"])
        experience = d.number_input(
            t("field.experience"), min_value=0.0, max_value=60.0, step=0.5, format="%.1f",
            value=float(c["experience"] or 0),
        )
        a, b, d = st.columns(3)
        email = a.text_input(t("field.email"), c["email"])
        phone = b.text_input(t("field.phone"), c["phone"])
        source = d.text_input(t("field.source"), c["source"])
        a, b = st.columns(2)
        status = a.selectbox(
            t("field.status"), STATUSES, format_func=status_label,
            index=STATUSES.index(c["status"]) if c["status"] in STATUSES else 0,
        )
        vac_options = [""] + list(vacancies["id"])
        vacancy_id = b.selectbox(
            t("field.vacancy"), vac_options,
            index=vac_options.index(c["vacancy_id"]) if c["vacancy_id"] in vac_options else 0,
            format_func=lambda v: vacancy_label(vacancies, v) if v else t("common.none"),
        )
        skills = st.text_area(t("field.skills"), c["skills"], help=t("field.comma_separated"), height=80)
        languages = st.text_input(t("field.languages"), languages_text(c["languages"]), help=t("field.languages_help"))
        comment = st.text_area(t("field.comment"), c["comment"], height=80)
        if st.form_submit_button(t("card.save"), type="primary"):
            s.update_candidate(
                candidate_id,
                {
                    "name": name, "position": position, "experience": experience, "email": email,
                    "phone": phone, "source": source, "status": status, "vacancy_id": vacancy_id,
                    "skills": ", ".join(vocab().parse_skills(skills)),
                    "languages": format_languages(vocab().parse_languages(languages)),
                    "comment": comment,
                },
            )
            flash(t("card.saved", name=name))
            st.rerun()

    if c["notes"]:
        st.caption(t("card.notes") + ": " + notes_text(c["notes"]))

    left, right = st.columns(2)
    with left:
        st.markdown(f"**{t('card.history')}**")
        hist = s.history(candidate_id)
        hist = pd.DataFrame(
            {t("card.date"): hist["changed_at"].str[:16], t("field.status"): hist["status"].map(status_label)}
        )
        st.dataframe(hist, hide_index=True, width="stretch")
    with right:
        st.markdown(f"**{t('card.cv')}**")
        file = s.cv_file(candidate_id)
        if file:
            st.download_button(f"⬇ {file[0]}", file[1], file[0], key=f"cv_{candidate_id}")
        else:
            st.caption(t("card.no_file"))
        if c["cv_text"]:
            with st.expander(t("card.cv_text")):
                st.text(c["cv_text"])


# ===================================================================== page


def render() -> None:
    s = store()
    st.title(t("candidates.title"))
    st.caption(t("candidates.caption"))
    show_flash()

    df = s.candidates()
    upload_section(expanded=df.empty)
    import_section()

    st.divider()
    if df.empty:
        st.info(t("candidates.empty"))
        return

    vacancies = s.vacancies()
    filtered = filter_candidates(df, vacancies)
    st.caption(t("candidates.shown", shown=len(filtered), total=len(df)) + " " + t("candidates.select_hint"))

    table = display_table(filtered, vacancies)
    event = st.dataframe(
        table,
        key=table_key("cand_table", table),
        hide_index=True,
        width="stretch",
        on_select="rerun",
        selection_mode="multi-row",
        column_config=candidate_columns(),
    )
    st.download_button(
        "⬇ " + t("candidates.export"), csv_bytes(table), "candidates.csv", "text/csv", key="export_candidates"
    )

    selected = [table.iloc[i]["id"] for i in event.selection.rows if i < len(table)]
    if selected:
        st.divider()
        bulk_actions(selected, vacancies)
    if len(selected) == 1:
        st.divider()
        candidate_card(selected[0], vacancies)
