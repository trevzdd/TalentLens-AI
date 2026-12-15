"""Analytics page: the hiring funnel and results, from the real candidate base."""
from __future__ import annotations

from datetime import date

import pandas as pd
import streamlit as st

from talentlens import analytics
from talentlens.storage import STATUSES
from talentlens.ui.common import chart_bars, number_text, status_label, store, t, vacancy_label


def render() -> None:
    s = store()
    st.title(t("analytics.title"))
    st.caption(t("analytics.caption"))

    candidates = s.candidates()
    if candidates.empty:
        st.info(t("analytics.empty"))
        return
    history = s.history()
    vacancies = s.vacancies()

    added = pd.to_datetime(candidates["added"], errors="coerce").dt.date
    first, last = added.min() or date.today(), max(added.max() or date.today(), date.today())
    c1, c2 = st.columns(2)
    period = c1.date_input(t("analytics.period"), (first, last), min_value=first, max_value=last, key="an_period")
    vac_ids = ["", *vacancies["id"]]
    vacancy_id = c2.selectbox(
        t("field.vacancy"), vac_ids, key="an_vacancy",
        format_func=lambda v: vacancy_label(vacancies, v) if v else t("analytics.all_vacancies"),
    )
    start, end = (period if isinstance(period, tuple) and len(period) == 2 else (first, last))
    data = analytics.filter_period(candidates, start, end)
    if vacancy_id:
        data = data[data["vacancy_id"] == vacancy_id]
    if data.empty:
        st.info(t("analytics.nothing_in_period"))
        return

    in_process = int(data["status"].isin(["Screening", "Interview", "Offer"]).sum())
    tth = analytics.time_to_hire(data, history)
    k1, k2, k3, k4 = st.columns(4)
    k1.metric(t("analytics.kpi_candidates"), len(data))
    k2.metric(t("analytics.kpi_in_process"), in_process)
    k3.metric(t("analytics.kpi_hired"), int((data["status"] == "Hired").sum()))
    k4.metric(t("analytics.kpi_time_to_hire"), t("analytics.days", n=f"{tth.median():.0f}") if len(tth) else "—")

    st.divider()
    left, right = st.columns(2)
    with left:
        st.subheader(t("analytics.funnel"))
        funnel = analytics.funnel(data, history)
        funnel["label"] = funnel["stage"].map(status_label)
        chart_bars(funnel, "label", "reached", t("analytics.stage"), t("analytics.reached"), horizontal=True)
        st.dataframe(
            pd.DataFrame({
                t("analytics.stage"): funnel["label"],
                t("analytics.reached"): funnel["reached"],
                t("analytics.from_previous"): funnel["from_previous"].map(lambda v: number_text(v, "{:.1f}%")),
                t("analytics.from_start"): funnel["from_start"].map(lambda v: number_text(v, "{:.1f}%")),
            }),
            hide_index=True,
            width="stretch",
        )
        st.caption(t("analytics.funnel_note"))
    with right:
        st.subheader(t("analytics.status_now"))
        counts = data["status"].value_counts().reindex(STATUSES, fill_value=0).reset_index()
        counts.columns = ["status", "n"]
        counts["label"] = counts["status"].map(status_label)
        chart_bars(counts, "label", "n", t("field.status"), t("analytics.count"), horizontal=True)

        st.subheader(t("analytics.per_month"))
        months = analytics.added_per_month(data).reset_index()
        months.columns = ["month", "n"]
        chart_bars(months, "month", "n", t("analytics.month"), t("analytics.count"))

    st.divider()
    st.subheader(t("analytics.durations"))
    durations = analytics.stage_durations(data, history)
    durations["step"] = durations["from"].map(status_label) + " → " + durations["to"].map(status_label)
    st.dataframe(
        pd.DataFrame({
            t("analytics.step"): durations["step"],
            t("analytics.count"): durations["candidates"],
            t("analytics.median_days"): durations["median_days"].map(number_text),
            t("analytics.mean_days"): durations["mean_days"].map(number_text),
        }),
        hide_index=True,
        width="stretch",
    )

    def group_table(df: pd.DataFrame, group_title: str) -> None:
        st.dataframe(
            pd.DataFrame({
                group_title: df["group"],
                t("analytics.count"): df["candidates"],
                status_label("Interview"): df["interview"],
                status_label("Offer"): df["offer"],
                status_label("Hired"): df["hired"],
                t("analytics.hire_rate"): df["hire_rate"].map(lambda v: number_text(v, "{:.1f}%")),
                t("analytics.kpi_time_to_hire"): df["median_days_to_hire"].map(number_text),
            }),
            hide_index=True,
            width="stretch",
        )

    left, right = st.columns(2)
    with left:
        st.subheader(t("analytics.by_source"))
        by_source = analytics.by_group(data, history, "source")
        group_table(by_source, t("field.source"))
        if len(by_source) > 1:
            chart_bars(by_source, "group", "hire_rate", t("field.source"), t("analytics.hire_rate"),
                       horizontal=True, keep_order=False, fmt=".1f")
    with right:
        st.subheader(t("analytics.by_vacancy"))
        by_vac = analytics.by_group(data, history, "vacancy_id")
        by_vac["group"] = by_vac["group"].map(lambda v: vacancy_label(vacancies, v) if v != "—" else "—")
        group_table(by_vac, t("field.vacancy"))
    st.caption(t("analytics.small_groups"))
