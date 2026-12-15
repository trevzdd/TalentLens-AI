"""TalentLens: build a candidate base from CVs and find the right people for a vacancy.

Run with:  streamlit run app.py
"""
import streamlit as st

from talentlens.ui import analytics_page, candidates, common, search, settings_page, vacancies
from talentlens.ui.common import t

st.set_page_config(page_title="TalentLens", page_icon="🔎", layout="wide")

common.init_language()
common.apply_style()
common.require_login()

common.PAGES.update(
    candidates=st.Page(candidates.render, title=t("nav.candidates"), icon=":material/group:",
                       url_path="candidates", default=True),
    vacancies=st.Page(vacancies.render, title=t("nav.vacancies"), icon=":material/work:", url_path="vacancies"),
    search=st.Page(search.render, title=t("nav.search"), icon=":material/person_search:", url_path="search"),
    analytics=st.Page(analytics_page.render, title=t("nav.analytics"), icon=":material/monitoring:",
                      url_path="analytics"),
    settings=st.Page(settings_page.render, title=t("nav.settings"), icon=":material/settings:",
                     url_path="settings"),
)
page = st.navigation(list(common.PAGES.values()))
st.sidebar.title("TalentLens")
common.sidebar()
page.run()
