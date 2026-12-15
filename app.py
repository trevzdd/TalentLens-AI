import hmac
import os
from datetime import date
from io import StringIO
from pathlib import Path

import pandas as pd
import streamlit as st

from attrition import (
    AUDIT_COLUMNS,
    REQUIRED as EMP_REQUIRED,
    load_employees,
    train_and_evaluate,
)
from data import (
    DATA_DIR,
    REQUIRED_COLUMNS,
    STATUS_ORDER,
    load_candidates,
    sample_candidates_source,
)
from fairness import age_groups, flag_rate_ratio, group_report
from funnel import (
    REQUIRED as FUNNEL_REQUIRED,
    STAGE_NAMES,
    by_source,
    load_funnel,
    stage_counts,
    stage_durations,
    time_to_hire,
)
from job_parser import parse_job, parse_job_file
from matching import rank_candidates, split_items
from resume_parser import (
    LANGUAGE_NAMES,
    SKILL_NAMES,
    SUPPORTED_TYPES,
    canonical_language,
    canonical_skill,
    parse_files,
)
from storage import CandidateBase
from synthetic import generate_employees, generate_hiring_funnel


# ---------------------------------------------------------
# PAGE CONFIGURATION
# ---------------------------------------------------------

st.set_page_config(
    page_title="TalentLens AI",
    page_icon="🔎",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------------------------------------------------------

# ---------------------------------------------------------
# DESIGN SYSTEM
# ---------------------------------------------------------

st.markdown("""
<style>

    /* Main layout */
    .block-container {
        max-width: 1450px;
        padding-top: 4rem;
        padding-bottom: 3rem;
    }

    /* Main headings */
    h1 {
        color: #f3f4f6 !important;
        font-size: 2.5rem !important;
        font-weight: 750 !important;
        letter-spacing: -1px;
    }

    h2, h3 {
        color: #f3f4f6 !important;
        font-weight: 650;
    }

    /* Metric cards */
    [data-testid="stMetric"] {
        background-color: #191b22 !important;
        border: 1px solid #303440 !important;
        padding: 18px;
        border-radius: 12px;
    }

    [data-testid="stMetric"] label,
    [data-testid="stMetric"] [data-testid="stMetricValue"],
    [data-testid="stMetric"] [data-testid="stMetricLabel"],
    [data-testid="stMetric"] [data-testid="stMetricDelta"] {
        color: #f3f4f6 !important;
    }

    /* Sidebar */
    [data-testid="stSidebar"] {
        background-color: #191b22 !important;
    }

    /* Tabs */
    .stTabs [data-baseweb="tab"] {
        font-weight: 600;
    }

    /* Dataframes */
    div[data-testid="stDataFrame"] {
        border: 1px solid #303440;
        border-radius: 10px;
    }

    /* Hero section */
    .hero-label {
        color: #94a3b8;
        font-size: 12px;
        font-weight: 700;
        letter-spacing: 2px;
    }

    .hero-description {
        color: #94a3b8;
        font-size: 16px;
        margin-top: -8px;
    }

    .section-note {
        color: #94a3b8;
        font-size: 13px;
    }

</style>
""", unsafe_allow_html=True)


# ---------------------------------------------------------
# SETTINGS AND LOGIN
# ---------------------------------------------------------


def setting(secret_name, env_name):
    """A value from Streamlit secrets, or else from an environment variable."""
    try:
        value = st.secrets.get(secret_name)
    except Exception:  # no secrets file at all
        value = None
    return value or os.environ.get(env_name)


APP_PASSWORD = setting("app_password", "TALENTLENS_PASSWORD")
DB_PATH = setting("db_path", "TALENTLENS_DB") or (
    Path(__file__).parent / "candidate_base.sqlite"
)


def require_login():
    """Stop the page here until the right password is entered (if one is set)."""
    if not APP_PASSWORD or st.session_state.get("logged_in"):
        return

    st.title("TalentLens AI")

    with st.form("login"):
        password = st.text_input("Password", type="password")

        if st.form_submit_button("Log in", type="primary"):
            if hmac.compare_digest(
                password.encode("utf-8"), str(APP_PASSWORD).encode("utf-8")
            ):
                st.session_state.logged_in = True
                st.rerun()

            st.error("Wrong password.")

    st.stop()


require_login()


# ---------------------------------------------------------
# HEADER
# ---------------------------------------------------------

st.markdown('<div class="hero-label">PEOPLE ANALYTICS PLATFORM</div>',
            unsafe_allow_html=True)

st.title("TalentLens AI")

st.markdown(
    '<div class="hero-description">'
    'Recruitment intelligence · Workforce analytics · Responsible AI'
    '</div>',
    unsafe_allow_html=True,
)

st.write("")

st.caption(
    "An interactive platform for exploring recruitment performance, "
    "candidate-job alignment, workforce trends and model fairness."
)

st.divider()


# ---------------------------------------------------------
# DATA HELPERS
# ---------------------------------------------------------

EMPLOYEES_PATH = DATA_DIR / "employees_synthetic.csv"
FUNNEL_PATH = DATA_DIR / "hiring_funnel_synthetic.csv"


def sample_or_generate(path, make_df):
    if path.exists():
        return path
    return StringIO(
        make_df().to_csv(index=False, date_format="%Y-%m-%d")
    )


@st.cache_resource
def get_base(path):
    return CandidateBase(path)


base = get_base(str(DB_PATH))


def flash(message, where="base"):
    """Show a message once, after the next rerun."""
    st.session_state.setdefault(f"flash_{where}", []).append(message)


def show_flash(where):
    for message in st.session_state.pop(f"flash_{where}", []):
        st.success(message)


def table_key(prefix, df):
    """A widget key that changes whenever the table's content changes."""
    if df.empty:
        return f"{prefix}_empty"
    return f"{prefix}_{int(pd.util.hash_pandas_object(df, index=False).sum())}"


def added_message(added, skipped):
    text = f"Added {added} candidate(s) to the base."
    if skipped:
        text += f" Skipped {skipped} already in the base."
    return text


CANDIDATE_COLUMNS = {
    "Experience": st.column_config.NumberColumn(
        "Experience", min_value=0, max_value=60, step=0.5, format="%.1f",
        help="Years of work experience",
    ),
    "Skills": st.column_config.TextColumn(help="Comma-separated"),
    "Languages": st.column_config.TextColumn(help="Comma-separated"),
}


@st.cache_data(show_spinner="Reading CV files...")
def cached_parse_cvs(files):
    return parse_files(list(files))


@st.cache_data(show_spinner="Scoring candidates...")
def cached_rank(df, must, languages, min_exp, title, nice):
    return rank_candidates(df, must, languages, min_exp, title, nice)


def read_backup(file):
    """Read a backup CSV made by the Download button (all columns as text)."""
    file.seek(0)
    df = pd.read_csv(file, dtype=str).fillna("")
    df.columns = [c.strip() for c in df.columns]
    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        raise ValueError("Missing required columns: " + ", ".join(missing))
    return df


def pick_source(label, sample_path, key, hint):
    with st.sidebar.expander(label, expanded=False):
        mode = st.radio(
            "Data source",
            ["Built-in example dataset", "Upload your own CSV"],
            key=f"{key}_mode",
        )

        if mode == "Upload your own CSV":
            st.caption(hint)
            return st.file_uploader(
                "Upload CSV file",
                type="csv",
                key=f"{key}_file",
            ), False

        return sample_path, True


def safe_load(loader, source):
    if source is None:
        return None, [], None

    try:
        if hasattr(source, "seek"):
            source.seek(0)

        df, warnings = loader(source)
        return df, warnings, None

    except Exception as error:
        return None, [], str(error)


@st.cache_data(show_spinner="Training model...")
def cached_train(df):
    return train_and_evaluate(df)


def numbered(labels):
    return {
        label: f"{i + 1}. {label}"
        for i, label in enumerate(labels)
    }


# ---------------------------------------------------------
# SIDEBAR
# ---------------------------------------------------------

st.sidebar.title("TalentLens AI")
st.sidebar.caption("Analytics workspace")
st.sidebar.divider()

st.sidebar.subheader("Data sources")

st.sidebar.caption(f"Candidate base: {len(base)} candidates")

if APP_PASSWORD:
    if st.sidebar.button("Log out"):
        st.session_state.logged_in = False
        st.rerun()
else:
    st.sidebar.warning(
        "No password is set, so anyone with the link can open the "
        "candidate base. Set one before adding real CVs (see README)."
    )

st.sidebar.caption("Example data for the analytics tabs:")

funnel_src, funnel_is_sample = pick_source(
    "Hiring funnel",
    sample_or_generate(FUNNEL_PATH, generate_hiring_funnel),
    "funnel",
    "Required columns: " + ", ".join(FUNNEL_REQUIRED),
)

emp_src, emp_is_sample = pick_source(
    "Employees",
    sample_or_generate(EMPLOYEES_PATH, generate_employees),
    "emp",
    "Required columns: " + ", ".join(EMP_REQUIRED),
)


# ---------------------------------------------------------
# TABS
# ---------------------------------------------------------

(
    tab_base, tab_match, tab_pipe, tab_funnel, tab_attr, tab_fair, tab_about
) = st.tabs(
    [
        "Candidate base",
        "Find candidates",
        "Recruitment",
        "Hiring analytics",
        "Attrition insights",
        "Fairness audit",
        "About",
    ]
)


# ---------------------------------------------------------
# RECRUITMENT ANALYTICS
# ---------------------------------------------------------

# ---------------------------------------------------------
# CANDIDATE BASE
# ---------------------------------------------------------

with tab_base:

    st.subheader("Candidate base")

    st.caption(
        "Every candidate HR adds is saved here and used on the other tabs."
    )

    show_flash("base")

    upload_round = st.session_state.get("upload_round", 0)

    def next_upload_round():
        """Empty the upload boxes after their files were added."""
        st.session_state.upload_round = upload_round + 1

    st.markdown("**Add candidates from CV files**")

    cv_files = st.file_uploader(
        "Upload CVs (PDF, DOCX or TXT): one or many at once",
        type=SUPPORTED_TYPES,
        accept_multiple_files=True,
        key=f"cv_files_{upload_round}",
    )

    if cv_files:

        cv_table, cv_problems = cached_parse_cvs(
            tuple((f.name, f.getvalue()) for f in cv_files)
        )

        for problem in cv_problems:
            st.error(f"Could not read {problem}")

        if not cv_table.empty:

            st.caption(
                "Check what was read before adding. Extraction is "
                "rule-based and can make mistakes: edit any cell, or "
                "select a row and press Delete to leave it out. The Notes "
                "column says what to check."
            )

            cv_table = cv_table.drop(columns="ID")

            cv_edited = st.data_editor(
                cv_table,
                key=table_key("cv_editor", cv_table),
                hide_index=True,
                num_rows="dynamic",
                width="stretch",
                disabled=["File", "Notes"],
                column_config=CANDIDATE_COLUMNS,
            )

            if st.button(
                f"Add {len(cv_edited)} candidate(s) to the base",
                type="primary",
                disabled=cv_edited.empty,
            ):
                flash(added_message(*base.add(cv_edited)))
                next_upload_round()
                st.rerun()

    with st.expander("Other ways to add candidates"):

        csv_file = st.file_uploader(
            "Import a table of candidates (CSV)",
            type="csv",
            key=f"cand_csv_{upload_round}",
            help="Required columns: " + ", ".join(REQUIRED_COLUMNS),
        )

        if csv_file is not None and st.button("Import this table"):

            csv_df, csv_warn, csv_err = safe_load(load_candidates, csv_file)

            if csv_err:
                st.error(f"Could not read the table: {csv_err}")

            else:
                for warning in csv_warn:
                    flash(warning)
                flash(added_message(*base.add(csv_df)))
                next_upload_round()
                st.rerun()

        st.caption("To try the platform without real CVs:")

        if st.button("Add 10 example candidates (fictional people)"):
            sample_df, _ = load_candidates(sample_candidates_source())
            flash(added_message(*base.add(sample_df)))
            st.rerun()

    cand_df = base.load()
    cand_warn = []

    st.divider()

    st.markdown(f"**Saved candidates: {len(cand_df)}**")

    if cand_df.empty:

        st.info(
            "The base is empty. Upload CVs above, or add the example "
            "candidates to try the platform."
        )

    else:

        st.caption(
            "Edit any cell, change a status, or select rows and press "
            "Delete. Changes are kept only after you press Save changes."
        )

        base_edited = st.data_editor(
            cand_df,
            key=table_key("base_editor", cand_df),
            hide_index=True,
            num_rows="dynamic",
            width="stretch",
            disabled=["ID", "File", "Notes", "Added"],
            column_config={
                **CANDIDATE_COLUMNS,
                "Status": st.column_config.SelectboxColumn(
                    options=STATUS_ORDER,
                ),
            },
        )

        if st.button("Save changes", type="primary"):
            r = base.apply_edits(cand_df, base_edited)
            flash(
                f"Saved: {r['changed']} changed, {r['deleted']} deleted, "
                f"{r['added']} added."
            )
            st.rerun()

    with st.expander("Backup and restore"):

        st.caption(
            "Download a backup now and then. On free hosting such as "
            "Streamlit Community Cloud, files saved by the app can be "
            "wiped when the app restarts; a backup brings everything back."
        )

        if not cand_df.empty:
            st.download_button(
                "Download a backup (CSV)",
                cand_df.to_csv(index=False).encode("utf-8"),
                f"candidate_base_{date.today():%Y-%m-%d}.csv",
                "text/csv",
            )

        backup = st.file_uploader(
            "Restore from a backup file (CSV)",
            type="csv",
            key=f"backup_{upload_round}",
        )

        if backup is not None and st.button(
            "Replace the whole base with this backup"
        ):
            try:
                restored = base.replace_all(read_backup(backup))
            except Exception as error:
                st.error(f"Could not read the backup: {error}")
            else:
                flash(f"Restored {restored} candidate(s) from the backup.")
                next_upload_round()
                st.rerun()

        if not cand_df.empty:

            sure = st.checkbox("I want to delete every candidate")

            if st.button("Delete all candidates", disabled=not sure):
                base.clear()
                flash("All candidates were deleted.")
                st.rerun()


# ---------------------------------------------------------
# RECRUITMENT ANALYTICS
# ---------------------------------------------------------

filtered = pd.DataFrame()

with tab_pipe:

    st.subheader("Recruitment overview")
    st.caption("Monitor candidate distribution and recruitment activity.")

    if cand_df.empty:

        st.info(
            "The candidate base is empty. Add candidates on the "
            "Candidate base tab."
        )

    else:

        with st.expander("Filter recruitment data", expanded=True):

            col1, col2, col3 = st.columns(3)

            statuses_all = [
                s for s in STATUS_ORDER
                if s in set(cand_df["Status"])
            ] + sorted(
                set(cand_df["Status"]) - set(STATUS_ORDER)
            )

            statuses = col1.multiselect(
                "Candidate status",
                statuses_all,
                default=statuses_all,
            )

            sources_all = sorted(cand_df["Source"].unique())

            sources = col2.multiselect(
                "Recruitment source",
                sources_all,
                default=sources_all,
            )

            top = int(max(10, cand_df["Experience"].max()))

            lo, hi = col3.slider(
                "Experience (years)",
                0,
                top,
                (0, top),
            )

            search = st.text_input(
                "Search by candidate name or skills"
            )

        filtered = cand_df[
            cand_df["Status"].isin(statuses)
            & cand_df["Source"].isin(sources)
            & cand_df["Experience"].between(lo, hi)
        ].copy()

        if search:
            filtered = filtered[
                filtered["Name"].str.contains(
                    search, case=False, na=False
                )
                | filtered["Skills"].str.contains(
                    search, case=False, na=False
                )
            ]

        st.divider()

        k1, k2, k3, k4 = st.columns(4)

        k1.metric("Total candidates", len(filtered))

        k2.metric(
            "In interview",
            int((filtered["Status"] == "Interview").sum()),
        )

        k3.metric(
            "Offers made",
            int((filtered["Status"] == "Offer").sum()),
        )

        k4.metric(
            "Successfully hired",
            int((filtered["Status"] == "Hired").sum()),
        )

        st.divider()

        if filtered.empty:
            st.info("No candidates match the selected filters.")

        else:

            left, right = st.columns(2)

            with left:
                st.markdown("**Candidate distribution by stage**")

                counts = filtered["Status"].value_counts()

                order = [
                    s for s in STATUS_ORDER
                    if s in counts.index
                ] + [
                    s for s in counts.index
                    if s not in STATUS_ORDER
                ]

                st.bar_chart(
                    counts.reindex(order).rename(
                        index=numbered(order)
                    )
                )

            with right:
                st.markdown("**Recruitment sources**")

                st.bar_chart(
                    filtered["Source"].value_counts()
                )

            st.markdown("**Candidate database**")

            st.dataframe(
                filtered,
                hide_index=True,
                width="stretch",
            )

            st.download_button(
                "Download recruitment data",
                filtered.to_csv(index=False).encode("utf-8"),
                "recruitment_data.csv",
                "text/csv",
            )


# ---------------------------------------------------------
# FIND CANDIDATES (MATCHING)
# ---------------------------------------------------------

JOB_FIELDS = {
    "job_title": "",
    "must_skills": [],
    "nice_skills": [],
    "job_languages": [],
    "min_exp": 0.0,
}

for field, empty in JOB_FIELDS.items():
    st.session_state.setdefault(field, empty)


def extract_requirements():
    """Button callback: fill the requirement fields from a job description."""
    file = st.session_state.get("jd_file")
    text = st.session_state.get("jd_text", "")

    try:
        if file is not None:
            job = parse_job_file(file.name, file.getvalue())
        elif text.strip():
            job = parse_job(text)
        else:
            st.session_state.job_notes = [
                "Paste a job description or upload a file first."
            ]
            return
    except ValueError as error:
        st.session_state.job_notes = [f"Could not read {file.name}: {error}"]
        return

    st.session_state.job_title = job["title"] or st.session_state.job_title
    st.session_state.must_skills = job["must_skills"]
    st.session_state.nice_skills = job["nice_skills"]
    st.session_state.job_languages = job["languages"]
    st.session_state.min_exp = float(job["min_experience"])
    st.session_state.job_notes = (
        ["Requirements filled in. Check them below and adjust if needed."]
        + [note[0].upper() + note[1:] + "." for note in job["notes"]]
    )


def clear_requirements():
    for field, empty in JOB_FIELDS.items():
        st.session_state[field] = empty
    st.session_state.job_notes = []


with tab_match:

    st.subheader("Find candidates for a job")

    st.caption(
        "Describe the job and the platform ranks every candidate in the "
        "base. The score is rule-based and every point is shown, so you "
        "can see why someone ranks high or low."
    )

    show_flash("match")

    if cand_df.empty:

        st.info(
            "The candidate base is empty. Add candidates on the "
            "Candidate base tab first."
        )

    else:

        st.markdown("**1. Job requirements**")

        nothing_set = not (
            st.session_state.must_skills
            or st.session_state.nice_skills
            or st.session_state.job_languages
            or st.session_state.min_exp
        )

        with st.expander(
            "Fill in automatically from a job description",
            expanded=nothing_set,
        ):
            st.text_area(
                "Paste the job description",
                key="jd_text",
                height=180,
                placeholder=(
                    "Data Analyst\n"
                    "Requirements: 2+ years of experience, SQL, Python, "
                    "English B2\n"
                    "Nice to have: Power BI"
                ),
            )

            st.file_uploader(
                "...or upload it as a file (PDF, DOCX or TXT)",
                type=SUPPORTED_TYPES,
                key="jd_file",
                help="If both are given, the file is used.",
            )

            st.button(
                "Extract requirements",
                type="primary",
                on_click=extract_requirements,
            )

        for note in st.session_state.get("job_notes", []):
            st.caption("• " + note)

        base_skills = {
            canonical_skill(s)
            for value in cand_df["Skills"]
            for s in split_items(value)
        }
        base_langs = {
            canonical_language(s)
            for value in cand_df["Languages"]
            for s in split_items(value)
        }

        skill_options = sorted(
            set(SKILL_NAMES) | base_skills
            | set(st.session_state.must_skills)
            | set(st.session_state.nice_skills),
            key=str.lower,
        )
        language_options = sorted(
            set(LANGUAGE_NAMES) | base_langs
            | set(st.session_state.job_languages),
            key=str.lower,
        )

        st.text_input("Position title", key="job_title")

        col1, col2 = st.columns(2)

        col1.multiselect(
            "Must-have skills",
            skill_options,
            key="must_skills",
            accept_new_options=True,
            help="Type to search, or type a new skill and press Enter.",
        )

        col2.multiselect(
            "Nice-to-have skills",
            skill_options,
            key="nice_skills",
            accept_new_options=True,
            help="They add a few points but are not required.",
        )

        col3, col4 = st.columns(2)

        col3.multiselect(
            "Required languages",
            language_options,
            key="job_languages",
            accept_new_options=True,
        )

        col4.number_input(
            "Minimum experience (years)",
            min_value=0.0,
            max_value=40.0,
            step=0.5,
            format="%.1f",
            key="min_exp",
        )

        st.button("Clear requirements", on_click=clear_requirements)

        st.markdown("**2. Shortlist settings**")

        s1, s2, s3 = st.columns(3)

        excluded = s1.multiselect(
            "Leave out candidates with status",
            STATUS_ORDER + sorted(set(cand_df["Status"]) - set(STATUS_ORDER)),
            key="match_excluded",
            help="For example Hired or Rejected.",
        )

        min_score = s2.slider(
            "Minimum match score (%)",
            0, 100, 50, step=5,
            key="min_score",
        )

        top_n = s3.number_input(
            "Show at most",
            min_value=1, max_value=1000, value=20,
            key="top_n",
        )

        only_must = st.checkbox(
            "Only candidates who have every must-have skill",
            key="only_must",
        )

        st.markdown("**3. Shortlist**")

        must = st.session_state.must_skills
        nice = st.session_state.nice_skills
        langs = st.session_state.job_languages
        min_exp = st.session_state.min_exp
        job_title = st.session_state.job_title

        pool = cand_df[~cand_df["Status"].isin(excluded)]

        if not (must or nice or langs or min_exp):

            st.info(
                "Add at least one requirement above (a skill, a language "
                "or minimum experience) to rank the candidates."
            )

        elif pool.empty:

            st.info("Every candidate has a status you left out.")

        else:

            ranked = cached_rank(
                pool, list(must), list(langs), float(min_exp),
                job_title, list(nice),
            )

            shown = ranked[ranked["Match score (%)"] >= min_score]
            below = len(ranked) - len(shown)

            if only_must:
                shown = shown[shown["Has all must-have skills"]]

            no_must = len(ranked) - below - len(shown)
            shown = shown.head(int(top_n)).reset_index(drop=True)

            summary = (
                f"{len(shown)} of {len(pool)} candidates shown. "
                f"{below} below the minimum score"
            )
            if only_must:
                summary += f", {no_must} missing a must-have skill"
            st.caption(summary + ".")

            if shown.empty:

                st.info(
                    "Nobody meets these settings. Lower the minimum "
                    "score or relax the requirements."
                )

            else:

                picked = st.data_editor(
                    shown.assign(Select=False)[
                        ["Select"] + list(shown.columns)
                    ],
                    key=table_key("shortlist", shown),
                    hide_index=True,
                    width="stretch",
                    disabled=list(shown.columns),
                    column_config={
                        "Select": st.column_config.CheckboxColumn(
                            help="Tick candidates to move them to the "
                            "next stage",
                        ),
                        "Match score (%)": st.column_config.ProgressColumn(
                            min_value=0, max_value=100, format="%.0f",
                        ),
                    },
                )

                selected = picked.loc[picked["Select"], "ID"].tolist()

                a1, a2 = st.columns([1, 1])

                new_status = a1.selectbox(
                    "Move selected candidates to",
                    STATUS_ORDER,
                    index=STATUS_ORDER.index("Screening"),
                )

                a2.write("")
                a2.write("")

                if a2.button(
                    f"Update {len(selected)} selected candidate(s)",
                    disabled=not selected,
                ):
                    base.set_status(selected, new_status)
                    flash(
                        f"Moved {len(selected)} candidate(s) to "
                        f"{new_status}.",
                        "match",
                    )
                    st.rerun()

                st.download_button(
                    "Download the shortlist (CSV)",
                    shown.to_csv(index=False).encode("utf-8"),
                    "shortlist.csv",
                    "text/csv",
                )

            with st.expander("How the score works"):
                st.markdown(
                    "- Must-have skills: up to **60** points, shared "
                    "equally between the skills.\n"
                    "- Nice-to-have skills: up to **10** points.\n"
                    "- Languages: up to **20** points.\n"
                    "- Minimum experience met: **10** points.\n\n"
                    "Only the parts you fill in count. Their points are "
                    "scaled so the total is always out of 100: if no "
                    "language is required, nobody gets language points "
                    "for free. Names are normalised, so 'MS Excel' in a "
                    "CV counts as 'Excel'. The weights are a design "
                    "choice, not learned from data."
                )


# ---------------------------------------------------------
# HIRING ANALYTICS
# ---------------------------------------------------------

with tab_funnel:

    st.subheader("Hiring funnel analytics")

    st.caption(
        "Explore recruitment conversion, stage progression "
        "and time-to-hire."
    )

    fdf, fwarn, ferr = safe_load(
        load_funnel,
        funnel_src,
    )

    if ferr:
        st.error(f"Could not read funnel file: {ferr}")

    elif fdf is None:
        st.info("Upload a hiring funnel CSV or select the example dataset.")

    elif fdf.empty:
        st.warning("The hiring funnel dataset is empty.")

    else:

        if funnel_is_sample:
            st.caption(
                "Illustrative hiring funnel dataset. "
                "The built-in figures are synthetic."
            )

        for warning in fwarn:
            st.warning(warning)

        sc = stage_counts(fdf)

        k1, k2, k3, k4 = st.columns(4)

        k1.metric(
            "Applicants",
            int(sc.loc[0, "Reached"]),
        )

        k2.metric(
            "Hired",
            int(sc.loc[len(sc) - 1, "Reached"]),
        )

        k3.metric(
            "Overall conversion",
            f"{sc.loc[len(sc) - 1, 'Share of all applicants (%)']}%",
        )

        tth = time_to_hire(fdf)

        k4.metric(
            "Median time-to-hire",
            f"{tth.median():.0f} days" if len(tth) else "n/a",
        )

        st.divider()

        left, right = st.columns(2)

        with left:
            st.markdown("**Candidates reaching each stage**")

            chart = sc.set_index("Stage")["Reached"].rename(
                index=numbered(STAGE_NAMES)
            )

            st.bar_chart(chart)

        with right:
            st.markdown("**Stage conversion overview**")

            st.dataframe(
                sc,
                hide_index=True,
                width="stretch",
            )

        st.markdown("**Time between recruitment stages**")

        st.dataframe(
            stage_durations(fdf),
            hide_index=True,
            width="stretch",
        )

        st.markdown("**Performance by recruitment source**")

        bs = by_source(fdf)

        st.dataframe(
            bs,
            hide_index=True,
            width="stretch",
        )

        st.bar_chart(
            bs.set_index("Source")["Hire rate (%)"]
        )

        st.caption(
            "Small groups produce less reliable conversion rates. "
            "Differences should be investigated, not treated as proof."
        )


# ---------------------------------------------------------
# ATTRITION ANALYTICS
# ---------------------------------------------------------

emp_df, emp_warn, emp_err = safe_load(
    load_employees,
    emp_src,
)

result = None

if emp_df is not None and not emp_err:

    try:
        result = cached_train(emp_df)

    except Exception as error:
        emp_err = str(error)


with tab_attr:

    st.subheader("Workforce attrition analytics")

    st.caption(
        "Explore employee attrition patterns using a logistic regression model."
    )

    if emp_err:
        st.error(f"Could not process employee data: {emp_err}")

    elif emp_df is None:
        st.info("Upload employee data or select the built-in example dataset.")

    else:

        if emp_is_sample:
            st.caption(
                "Illustrative synthetic employee data. "
                "Model performance on this dataset is not evidence of real-world predictive accuracy."
            )

        for warning in emp_warn:
            st.warning(warning)

        metrics = result["metrics"]

        k1, k2, k3, k4 = st.columns(4)

        k1.metric("Employees", len(emp_df))

        k2.metric(
            "Attrition rate",
            f"{result['attrition_rate'] * 100:.1f}%",
        )

        k3.metric(
            "Training / test",
            f"{result['n_train']} / {result['n_test']}",
        )

        k4.metric(
            "ROC AUC",
            metrics["ROC AUC (test)"],
        )

        st.divider()

        st.markdown("**Model evaluation**")

        st.dataframe(
            pd.DataFrame({
                "Metric": list(metrics),
                "Value": list(metrics.values()),
            }),
            hide_index=True,
            width="stretch",
        )

        if metrics["Accuracy"] < metrics[
            "Baseline accuracy (always 'stays')"
        ]:

            st.info(
                "Accuracy is lower than the baseline of always predicting "
                "'stays'. Because attrition is a minority class, precision, "
                "recall and ROC AUC should also be considered."
            )

        cm = result["confusion"]

        st.markdown("**Confusion matrix**")

        st.dataframe(
            pd.DataFrame(
                {
                    "Predicted stays": [
                        cm["TN"],
                        cm["FN"],
                    ],
                    "Predicted leaves": [
                        cm["FP"],
                        cm["TP"],
                    ],
                },
                index=[
                    "Actually stayed",
                    "Actually left",
                ],
            ),
            width="stretch",
        )

        st.markdown("**Model feature coefficients**")

        importance = result["importance"]

        st.bar_chart(
            importance.set_index("Feature")["Coefficient"]
        )

        st.dataframe(
            importance,
            hide_index=True,
            width="stretch",
        )

        st.caption(
            "Coefficients indicate associations in this dataset, "
            "not causal relationships."
        )

        st.caption(
            "Gender and Age are excluded from model features "
            "and are considered separately in the fairness audit."
        )


# ---------------------------------------------------------
# FAIRNESS AUDIT
# ---------------------------------------------------------

with tab_fair:

    st.subheader("Fairness and bias assessment")

    st.caption(
        "Compare model flag rates and error patterns across demographic groups."
    )

    if result is None or emp_df is None:

        st.info(
            "Load employee data to perform the fairness audit."
        )

    else:

        test = emp_df.loc[result["test_index"]]

        options = [
            column
            for column in AUDIT_COLUMNS
            if column in test.columns
        ]

        if not options:

            st.info(
                "Add Gender and/or Age columns to the employee dataset."
            )

        else:

            attr = st.selectbox(
                "Group comparison",
                options,
            )

            groups = (
                age_groups(test["Age"])
                if attr == "Age"
                else test[attr].astype(str)
            )

            report = group_report(
                result["y_test"],
                result["y_pred"],
                groups.to_numpy(),
            )

            st.markdown("**Group-level model performance**")

            st.dataframe(
                report,
                hide_index=True,
                width="stretch",
            )

            ratio = flag_rate_ratio(report)

            if ratio is None:

                st.info(
                    "Not enough sufficiently large groups to calculate the ratio."
                )

            else:

                st.metric(
                    "Flag-rate ratio",
                    ratio,
                )

                if ratio < 0.8:

                    st.warning(
                        "The ratio is below 0.8. Investigate differences "
                        "between groups before considering any application."
                    )

                else:

                    st.info(
                        "The ratio is 0.8 or higher. This single measure "
                        "does not establish that the model is fair."
                    )

            if report["Small group"].any():

                st.caption(
                    "Small groups contain fewer than 20 observations "
                    "and are excluded from the ratio."
                )

            st.caption(
                "The four-fifths threshold is a screening heuristic, "
                "not proof of fairness. Equal flag rates can still hide "
                "unequal error rates."
            )


# ---------------------------------------------------------
# ABOUT THE PROJECT
# ---------------------------------------------------------

with tab_about:

    st.subheader("About TalentLens AI")

    st.markdown("""
    TalentLens AI is an independent portfolio project exploring
    the application of analytics and machine learning to
    recruitment and workforce management.

    ### Core capabilities

    - **Candidate base:** upload PDF, DOCX and TXT resumes; name,
      experience, skills and languages are extracted for review and
      saved. Backup and restore as CSV.
    - **Find candidates:** paste or upload a job description, get the
      requirements extracted, and a ranked shortlist with every point
      explained.
    - **Recruitment analytics:** candidate pipeline monitoring,
      filtering and source distribution.
    - **Hiring analytics:** recruitment funnel conversion,
      stage progression and time-to-hire.
    - **Attrition analytics:** logistic regression and model evaluation.
    - **Fairness audit:** group-level comparisons of model outcomes.

    ### Technology stack

    Python · Streamlit · Pandas · Scikit-learn

    ### Methodology and limitations

    Built-in datasets are synthetic examples created for demonstration.
    Their results should not be interpreted as findings about real
    employees, candidates or organisations.

    The matching engine uses predefined rules rather than a trained
    machine learning model. The attrition model demonstrates a
    predictive workflow but is not validated for operational use.

    Removing sensitive attributes from model features does not
    guarantee fairness. Proxy variables and unequal error rates
    may still affect model outcomes.

    TalentLens AI is an educational and portfolio project.
    It is not intended to make or automate employment decisions.
    """)

    st.divider()

    st.caption(
        "TalentLens AI · People Analytics · Recruitment Intelligence"
    )
