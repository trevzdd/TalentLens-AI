"""Shared pieces of the interface: settings, login, language, store, small helpers."""
from __future__ import annotations

import functools
import hmac
import os
import shutil
from pathlib import Path

import pandas as pd
import streamlit as st

from talentlens import i18n
from talentlens.storage import STATUSES, Store
from talentlens.vocab import LEVELS, Vocabulary, display_language, get_vocabulary

APP_DIR = Path(__file__).resolve().parents[2]
CHART_COLOR = "#338ced"  # one series per chart, validated for the dark surface

# Filled in by app.py, so pages can link to each other with st.switch_page.
PAGES: dict[str, st.Page] = {}


# ----------------------------------------------------------------- settings


def setting(secret_name: str, env_name: str, default=None):
    """A value from .streamlit/secrets.toml, or an environment variable."""
    try:
        value = st.secrets.get(secret_name)
    except Exception:  # no secrets file at all
        value = None
    return value or os.environ.get(env_name) or default


def password() -> str | None:
    return setting("app_password", "TALENTLENS_PASSWORD")


def data_dir() -> Path:
    path = Path(setting("data_dir", "TALENTLENS_DATA_DIR", APP_DIR / "data"))
    return path if path.is_absolute() else APP_DIR / path


@st.cache_resource
def _store(path: str) -> Store:
    return Store(path)


def store() -> Store:
    path = data_dir() / "talentlens.sqlite"
    legacy = APP_DIR / "candidate_base.sqlite"  # where version 1 kept the base
    if not path.exists() and legacy.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(legacy, path)
    return _store(str(path))


def vocab() -> Vocabulary:
    return get_vocabulary(store().custom_skills())


# ----------------------------------------------------------------- language


def lang() -> str:
    return st.session_state.get("lang", i18n.DEFAULT)


def t(key: str, **values) -> str:
    return i18n.translate(lang(), key, **values)


def init_language() -> None:
    """Choose the interface language once per visit: ?lang=, then the browser's."""
    if "lang" in st.session_state:
        return
    asked = st.query_params.get("lang")
    if asked in i18n.catalogs():
        st.session_state.lang = asked
        return
    try:
        browser = st.context.locale
    except Exception:
        browser = None
    # The browser's language if we have it, else the one set by the admin, else English.
    fallback = i18n.pick_language(setting("language", "TALENTLENS_LANGUAGE"))
    st.session_state.lang = i18n.pick_language(browser, fallback)


def language_selector() -> None:
    names = i18n.languages()
    st.sidebar.selectbox(
        "🌐 " + t("sidebar.language"),
        list(names),
        format_func=lambda code: names[code],
        key="lang",
    )


# ----------------------------------------------------------------- look


# Right-to-left languages: Streamlit sets "text-align: left" on headings,
# markdown and captions, so flipping "direction" alone is not enough.
# Tables, charts and code stay left-to-right so numbers, e-mails and chart
# labels read normally; a text box takes its direction from what is typed
# in it, so "+49 170 1234567" is not shown back to front.
_RTL_AREAS = "[data-testid='stMain'], [data-testid='stSidebarContent'], [role='dialog']"
_RTL_CSS = f"""
:is({_RTL_AREAS}) {{ direction: rtl; }}
:is({_RTL_AREAS}) :is(h1, h2, h3, h4, h5, h6, p, li, label,
  [data-testid='stHeadingWithActionElements'], [data-testid='stCaptionContainer'],
  [data-testid='stMarkdownContainer'], [data-testid='stWidgetLabel']) {{ text-align: right; }}
:is({_RTL_AREAS}) :is(ul, ol) {{ padding-right: 1.5em; padding-left: 0; }}
:is({_RTL_AREAS}) :is(pre, code, [data-testid='stDataFrame'], [data-testid='stDataFrameResizable'],
  [data-testid='stTable'], [data-testid='stVegaLiteChart'], .vega-embed) {{ direction: ltr; }}
:is({_RTL_AREAS}) :is(input, textarea):not(:placeholder-shown) {{
  direction: ltr; unicode-bidi: plaintext; text-align: right; }}
"""


def apply_style() -> None:
    rtl = lang() in i18n.RTL
    st.markdown(
        """
        <style>
        .block-container { max-width: 1400px; padding-top: 3rem; padding-bottom: 3rem; }
        [data-testid="stMetric"] {
            background: #191b22; border: 1px solid #303440; padding: 16px; border-radius: 12px;
        }
        div[data-testid="stDataFrame"] { border-radius: 10px; }
        .tl-muted { color: #9aa3b2; font-size: 0.9rem; }
        """
        + (_RTL_CSS if rtl else "")
        + "</style>",
        unsafe_allow_html=True,
    )


# ----------------------------------------------------------------- login


def require_login() -> None:
    """Stop the page until the right password is entered (if one is set)."""
    secret = password()
    if not secret or st.session_state.get("logged_in"):
        return
    st.title("TalentLens")
    language_selector()
    with st.form("login"):
        typed = st.text_input(t("login.password"), type="password")
        if st.form_submit_button(t("login.button"), type="primary"):
            if hmac.compare_digest(typed.encode("utf-8"), str(secret).encode("utf-8")):
                st.session_state.logged_in = True
                st.rerun()
            st.error(t("login.wrong"))
    st.stop()


def sidebar() -> None:
    language_selector()
    st.sidebar.caption(t("sidebar.base_size", n=store().count()))
    if password():
        if st.sidebar.button(t("sidebar.logout")):
            st.session_state.logged_in = False
            st.rerun()
    else:
        st.sidebar.warning(t("sidebar.no_password"))


# ----------------------------------------------------------------- messages


def flash(message: str, kind: str = "success") -> None:
    """Show a message once, after the next rerun."""
    st.session_state.setdefault("_flash", []).append((kind, message))


def show_flash() -> None:
    # Always one container, even when empty: the elements below keep their place,
    # so an open panel (e.g. the CV upload) does not collapse on the next click.
    box = st.container()
    for kind, message in st.session_state.pop("_flash", []):
        getattr(box, kind)(message)


# ----------------------------------------------------------------- labels


def status_label(code: str) -> str:
    return t(f"status.{code}") if code in STATUSES else (code or "—")


def level_label(level: str | None) -> str:
    if not level:
        return t("level.any")
    return t("level.native") if level == "Native" else level  # A1-C2 are the same in every language


def languages_text(value) -> str:
    """'English (B2), Russian' shown in the interface language."""
    return _languages_text(str(value or ""), lang())


@functools.lru_cache(maxsize=20000)
def _languages_text(value: str, ui_lang: str) -> str:
    # Language names do not depend on HR's own skills, so the plain vocabulary is enough;
    # cached because a table of thousands of candidates repeats the same few values.
    native = i18n.translate(ui_lang, "level.native")
    return ", ".join(
        f"{display_language(name, ui_lang)} ({native if level == 'Native' else level})" if level
        else display_language(name, ui_lang)
        for name, level in get_vocabulary().parse_languages(value)
    )


def notes_text(codes: str | list) -> str:
    if isinstance(codes, str):
        codes = [c.strip() for c in codes.split(",") if c.strip()]
    return "; ".join(t(f"note.{c}") for c in codes) or t("note.ok")


def vacancy_label(vacancies: pd.DataFrame, vacancy_id: str) -> str:
    row = vacancies[vacancies["id"] == vacancy_id]
    return f"{vacancy_id} · {row.iloc[0]['title']}" if len(row) else (vacancy_id or "—")


def csv_bytes(df: pd.DataFrame) -> bytes:
    """CSV that Excel opens correctly in any language (UTF-8 with BOM)."""
    return df.to_csv(index=False).encode("utf-8-sig")


def table_key(prefix: str, df: pd.DataFrame) -> str:
    """A widget key that changes whenever a table's content changes."""
    if df.empty:
        return f"{prefix}_empty"
    return f"{prefix}_{int(pd.util.hash_pandas_object(df.astype(str), index=False).sum())}"


def skill_options(*extra: list[str]) -> list[str]:
    names = set(vocab().skill_names)
    for items in extra:
        names |= set(items)
    return sorted(names, key=str.lower)


def language_options() -> list[str]:
    return vocab().language_names


def level_options() -> list[str]:
    return [""] + LEVELS


def chart_bars(data: pd.DataFrame, category: str, value: str, title_category: str, title_value: str,
               horizontal: bool = False, keep_order: bool = True, fmt: str = "d"):
    """A single-series bar chart (one colour, rounded ends, tooltips)."""
    import altair as alt

    whole = fmt == "d"  # counts: no 0.5 ticks
    order = list(data[category]) if keep_order else ("-x" if horizontal else "-y")
    cat = alt.Y if horizontal else alt.X
    val = alt.X if horizontal else alt.Y
    chart = (
        alt.Chart(data)
        .mark_bar(color=CHART_COLOR, cornerRadiusEnd=4, size=22 if horizontal else 32)
        .encode(
            cat(f"{category}:N", sort=order, title=title_category,
                axis=alt.Axis(labelLimit=220, labelOverlap=False, labelAngle=0)),
            val(f"{value}:Q", title=title_value,
                axis=alt.Axis(grid=True, gridOpacity=0.15, format=fmt, tickMinStep=1 if whole else alt.Undefined)),
            tooltip=[alt.Tooltip(f"{category}:N", title=title_category),
                     alt.Tooltip(f"{value}:Q", title=title_value, format=fmt)],
        )
    )
    height = 40 * len(data) + 50 if horizontal else 280
    st.altair_chart(chart.properties(height=height), width="stretch")


def number_text(value, fmt: str = "{:.1f}", empty: str = "—") -> str:
    """A number for a table cell, or a dash when there is none."""
    try:
        if value is None or value != value:
            return empty
        return fmt.format(value)
    except (TypeError, ValueError):
        return empty
