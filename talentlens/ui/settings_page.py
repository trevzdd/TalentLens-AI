"""Settings page: own skills, backup and restore, access, about."""
from __future__ import annotations

from datetime import date

import pandas as pd
import streamlit as st

from talentlens import __version__
from talentlens.storage import InvalidBackup
from talentlens.ui.common import (
    csv_bytes, flash, lang, password, show_flash, status_label, store, t, table_key, vocab,
)
from talentlens.vocab import SKILLS


def skills_section() -> None:
    s = store()
    st.subheader("🧩 " + t("settings.skills"))
    st.caption(t("settings.skills_help", n=len(SKILLS)))
    current = s.custom_skills()
    table = pd.DataFrame(
        {"name": list(current), "synonyms": [", ".join(v) for v in current.values()]}
    ).astype(str)  # an empty table must still be text, not numbers
    edited = st.data_editor(
        table,
        key=table_key("skills_editor", table),
        num_rows="dynamic",
        hide_index=True,
        width="stretch",
        column_config={
            "name": st.column_config.TextColumn(t("settings.skill_name"), required=True),
            "synonyms": st.column_config.TextColumn(t("settings.skill_synonyms"), help=t("field.comma_separated")),
        },
    )
    c1, c2 = st.columns(2)
    if c1.button(t("settings.save_skills"), type="primary"):
        skills = {
            str(r["name"]).strip(): [x.strip() for x in str(r["synonyms"] or "").split(",") if x.strip()]
            for _, r in edited.dropna(subset=["name"]).iterrows()
            if str(r["name"]).strip()
        }
        s.save_custom_skills(skills)
        flash(t("settings.skills_saved", n=len(skills)))
        st.rerun()
    if c2.button(t("settings.rescan"), help=t("settings.rescan_help")):
        n = rescan_skills()
        flash(t("settings.rescanned", n=n))
        st.rerun()
    with st.expander(t("settings.builtin")):
        st.write(", ".join(sorted(SKILLS, key=str.lower)))


def rescan_skills() -> int:
    """Add skills found by the current dictionary to every saved CV. Nothing is removed."""
    s, v = store(), vocab()
    changed = 0
    for cid in s.candidates()["id"]:
        c = s.candidate(cid)
        if not c or not c["cv_text"]:
            continue
        have = v.parse_skills(c["skills"])
        new = [x for x in v.find_skills(c["cv_text"]) if x.lower() not in {h.lower() for h in have}]
        if new:
            s.update_candidate(cid, {"skills": ", ".join(have + new)})
            changed += 1
    return changed


def backup_section() -> None:
    s = store()
    st.subheader("💾 " + t("settings.backup"))
    st.caption(t("settings.backup_help"))
    st.download_button(
        "⬇ " + t("settings.download_backup"),
        s.backup_bytes(),
        f"talentlens_backup_{date.today():%Y-%m-%d}.sqlite",
        "application/octet-stream",
    )
    candidates = s.candidates()
    if not candidates.empty:
        export = candidates.drop(columns=["notes"]).assign(status=candidates["status"].map(status_label))
        st.download_button("⬇ " + t("settings.export_csv"), csv_bytes(export), "candidates.csv", "text/csv")

    with st.expander(t("settings.restore")):
        st.warning(t("settings.restore_warning"))
        file = st.file_uploader(t("settings.restore_file"), type=["sqlite", "db"], key="restore_file")
        sure = st.checkbox(t("settings.restore_confirm"), key="restore_sure")
        if st.button(t("settings.restore_button"), disabled=not (file and sure)):
            try:
                n = s.restore_bytes(file.getvalue())
            except InvalidBackup:
                st.error(t("settings.restore_invalid"))
            else:
                flash(t("settings.restored", n=n))
                st.rerun()


def access_section() -> None:
    st.subheader("🔒 " + t("settings.access"))
    if password():
        st.success(t("settings.password_set"))
    else:
        st.warning(t("sidebar.no_password"))
    st.markdown(t("settings.password_how"))


def ocr_section() -> None:
    from talentlens import ocr

    st.subheader("📷 " + t("settings.ocr"))
    if ocr.available():
        st.success(t("settings.ocr_on", langs=", ".join(ocr.language_names(lang()))))
    else:
        st.info(t("settings.ocr_off"))


def about_section() -> None:
    st.subheader("ℹ️ " + t("settings.about"))
    st.markdown(t("settings.about_text", version=__version__))
    with st.expander(t("search.how_title")):
        st.markdown(t("search.how"))


def render() -> None:
    st.title(t("settings.title"))
    show_flash()
    skills_section()
    st.divider()
    backup_section()
    st.divider()
    access_section()
    st.divider()
    ocr_section()
    st.divider()
    about_section()
