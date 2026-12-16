import os
from datetime import datetime, timedelta
from math import floor
from zoneinfo import ZoneInfo

import httpx
import streamlit as st
from dotenv import load_dotenv

from envirolab_manager.services.dashboard_service import calculate_dashboard

load_dotenv()

API = os.getenv("ENVIROLAB_API_URL", "http://127.0.0.1:5000/api")
ZONE = ZoneInfo("Europe/Copenhagen")
SAMPLE_TYPES = ["Drikkevand", "Jord", "Overfladevand"]
METHODS = ["Farve", "GC-MS", "HPLC", "ICP", "Konduktivitet", "Smag/Lugt"]
STATUS = {
    "RECEIVED": "Modtaget",
    "PENDING": "Afventer",
    "IN_PROGRESS": "I gang",
    "COMPLETED": "Afsluttet",
}


def logout(message=None):
    # Fjern også formularværdier fra den forrige brugers session.
    st.session_state.clear()
    if message:
        st.session_state["login_error"] = message
    st.rerun()


def login():
    st.subheader("Log ind")
    if message := st.session_state.pop("login_error", None):
        st.error(message)
    with st.form("login", clear_on_submit=True):
        email = st.text_input("E-mail")
        password = st.text_input("Adgangskode", type="password")
        submitted = st.form_submit_button("Log ind", type="primary")
    if not submitted:
        return
    key = os.getenv("FIREBASE_API_KEY")
    if not key:
        st.error("Login er ikke konfigureret. FIREBASE_API_KEY mangler i .env.")
        return
    if not email.strip() or not password:
        st.warning("Indtast både e-mail og adgangskode.")
        return
    try:
        response = httpx.post(
            "https://identitytoolkit.googleapis.com/v1/accounts:signInWithPassword",
            params={"key": key},
            json={
                "email": email.strip(),
                "password": password,
                "returnSecureToken": True,
            },
            timeout=15,
        )
        if response.status_code == 400:
            st.error("Login mislykkedes. Kontrollér e-mail og adgangskode.")
            return
        response.raise_for_status()
        token = response.json().get("idToken")
        if not token:
            st.error("Login kunne ikke gennemføres.")
            return
    except (httpx.HTTPError, ValueError):
        st.error("Login er midlertidigt utilgængeligt. Prøv igen senere.")
        return
    # Gem kun ID-tokenet. Flask kontrollerer adgangen før visning af fanerne.
    st.session_state["id_token"] = token
    st.rerun()


def api(path, method="GET", data=None):
    try:
        headers = {"Authorization": f"Bearer {st.session_state['id_token']}"}
        response = httpx.request(
            method, API + path, headers=headers, json=data, timeout=15
        )
        response.raise_for_status()
        return response.json() if response.content else None
    except httpx.HTTPStatusError as error:
        if error.response.status_code == 401:
            logout("Dit login er udløbet eller ugyldigt. Log ind igen.")
        if error.response.status_code == 403:
            logout("Adgang kræver en aktiv administrator.")
        messages = {
            400: "Kontrollér de indtastede værdier og eventuelt valg af laborant.",
            404: "Prøven eller opgaven findes ikke længere. Opdatér visningen.",
            409: "Prøven findes allerede. Opdatér visningen.",
        }
        st.error(
            messages.get(
                error.response.status_code,
                "API’et kunne ikke behandle forespørgslen. Prøv igen senere.",
            )
        )
    except httpx.TimeoutException:
        st.error(
            "Svartiden blev overskredet. Kontrollér oversigten, før du prøver igen."
        )
    except httpx.RequestError:
        st.error(
            "Ingen forbindelse til API’et. Kontrollér, at Flask kører på port 5000."
        )
    except ValueError:
        st.error("API’et returnerede et uventet svar.")
    st.stop()


def saved(message):
    st.session_state["message"] = message
    st.rerun()


def local_time(item):
    return datetime.fromisoformat(item["deadline"]).astimezone(ZONE)


def deadline_input(value, key):
    # Streamlit viser lokal tid uden tidszone. API’et kræver tidszone.
    selected = st.datetime_input(
        "Deadline",
        value.replace(tzinfo=None, second=0, microsecond=0),
        format="DD/MM/YYYY",
        step=60,
        key=key,
    )
    return selected.replace(tzinfo=ZONE) if selected else None


def status_input(item, initial, key):
    options = [initial, "IN_PROGRESS", "COMPLETED"]
    return st.selectbox(
        "Status",
        options,
        index=options.index(item["status"]),
        format_func=STATUS.get,
        key=key,
    )


def dashboard():
    technicians = api("/users/lab-technicians")
    data = calculate_dashboard(
        api("/samples"), api("/analyses"), technicians, datetime.now(ZONE)
    )
    a, b, c, d = st.columns(4)
    a.metric("Aktive prøver", data["active"])
    b.metric("Afventende analyser", data["pending"])
    c.metric("Aktive prøver over deadline", len(data["overdue"]))
    d.metric("Afsluttede analyser", data["completed"])

    st.subheader("Arbejdsbelastning pr. aktiv laborant")
    if technicians:
        st.bar_chart(
            {
                "Laborant": [user["name"] for user in technicians],
                "Estimeret tid (min.)": [
                    data["minutes"][user["id"]] for user in technicians
                ],
            },
            x="Laborant",
            y="Estimeret tid (min.)",
        )
    else:
        st.info("Der er ingen aktive laboranter.")

    st.subheader("Aktive prøver med overskredet deadline")
    if not data["overdue"]:
        st.info("Ingen aktive prøver har overskredet deres deadline.")
        return
    st.dataframe(
        [
            {
                "Prøvenummer": sample["sample_number"],
                "Prøvetype": sample["sample_type"],
                "Deadline": local_time(sample).strftime("%d.%m.%Y %H:%M"),
                "Status": STATUS[sample["status"]],
            }
            for sample in data["overdue"]
        ],
        hide_index=True,
        width="stretch",
    )


def overview():
    samples = api("/samples")
    if not samples:
        st.info("Der er ingen prøver endnu. Brug fanen Opret prøve.")
        return

    a, b, c = st.columns(3)
    kind = a.selectbox(
        "Prøvetype",
        sorted({s["sample_type"] for s in samples}),
        index=None,
        placeholder="Alle prøvetyper",
    )
    status = b.selectbox(
        "Prøvestatus",
        ["RECEIVED", "IN_PROGRESS", "COMPLETED"],
        index=None,
        format_func=STATUS.get,
        placeholder="Alle statusser",
    )
    methods = sorted({m for s in samples for m in s["analysis_methods"]})
    method = c.selectbox(
        "Analysemetode", methods, index=None, placeholder="Alle metoder"
    )
    # Filtrér de allerede hentede prøver uden et ekstra API-kald.
    visible = {
        s["sample_number"]: s
        for s in samples
        if (not kind or s["sample_type"] == kind)
        and (not status or s["status"] == status)
        and (not method or method in s["analysis_methods"])
    }
    if not visible:
        st.info("Ingen prøver matcher filtrene.")
        return
    st.dataframe(
        [
            {
                "Prøvenummer": number,
                "Prøvetype": s["sample_type"],
                "Analysemetoder": ", ".join(s["analysis_methods"]),
                "Deadline": local_time(s).strftime("%d.%m.%Y %H:%M"),
                "Status": STATUS[s["status"]],
            }
            for number, s in visible.items()
        ],
        hide_index=True,
        width="stretch",
    )

    with st.container(border=True):
        st.subheader("Redigér prøve")
        number = st.selectbox("Prøvenummer", list(visible))
        sample = visible[number]
        original = local_time(sample)
        # Nye gemte værdier skal erstatte gamle formularværdier i sessionen.
        revision = f"{number}-{sample['status']}-{sample['deadline']}"
        with st.form("sample-" + revision):
            left, right = st.columns(2)
            with left:
                new_status = status_input(sample, "RECEIVED", "status-" + revision)
            with right:
                deadline = deadline_input(original, "deadline-" + revision)
            if st.form_submit_button("Gem prøve", type="primary"):
                changes = {}
                if new_status != sample["status"]:
                    changes["status"] = new_status
                if not deadline:
                    st.warning("Angiv en deadline.")
                    return
                if deadline != original.replace(second=0, microsecond=0):
                    changes["deadline"] = deadline.isoformat()
                if changes:
                    api("/samples/" + number, "PATCH", changes)
                    saved("Prøven er opdateret.")
                st.info("Ingen ændringer at gemme.")


def create_sample():
    st.subheader("Ny laboratorieprøve")
    version = st.session_state.get("version", 0)
    kind = st.selectbox("Prøvetype", SAMPLE_TYPES, key=f"type-{version}")
    methods = st.multiselect(
        "Analysemetoder",
        METHODS,
        placeholder="Vælg en eller flere metoder",
        key=f"methods-{version}",
    )
    with st.form(f"create-{version}"):
        analyses = []
        for method in methods:
            minutes = st.number_input(
                f"{method} · forventet tid i minutter", min_value=1, value=None, step=1
            )
            analyses.append({"method": method, "estimated_minutes": minutes})
        deadline = deadline_input(
            datetime.now(ZONE) + timedelta(days=1), f"new-{version}"
        )
        if st.form_submit_button("Opret prøve", type="primary"):
            if (
                not analyses
                or not deadline
                or any(a["estimated_minutes"] is None for a in analyses)
            ):
                st.warning(
                    "Vælg mindst én metode, udfyld alle analysetider og angiv en deadline."
                )
                return
            sample = api(
                "/samples",
                "POST",
                {
                    "sample_type": kind,
                    "analyses": analyses,
                    "deadline": deadline.isoformat(),
                },
            )
            st.session_state["version"] = version + 1
            saved(f"Prøve {sample['sample_number']} er oprettet.")


def analyses():
    hide = st.checkbox("Skjul afsluttede opgaver", value=True)
    # Bevar API'ets prioritering, også når afsluttede opgaver skjules.
    tasks = {
        t["id"]: t for t in api("/analyses") if not hide or t["status"] != "COMPLETED"
    }
    if not tasks:
        st.info("Ingen analyseopgaver i den valgte visning.")
        return
    names = {u["id"]: u["name"] for u in api("/users/lab-technicians")}
    st.caption(
        "Mindste tidsbuffer først. 🔴 betyder, at den forventede analysetid overstiger tiden til deadline."
    )
    rows = []
    for task in tasks.values():
        buffer = floor(task["buffer_minutes"])
        assigned = task["assigned_to"]
        rows.append(
            {
                "Prøvenummer": task["sample_number"],
                "Metode": task["method"],
                "Deadline": local_time(task).strftime("%d.%m.%Y %H:%M"),
                "Analysetid": f"{task['estimated_minutes']} min.",
                "Tidsbuffer": ("🔴 " if buffer < 0 else "") + f"{buffer} min.",
                "Laborant": names.get(
                    assigned, "Inaktiv" if assigned else "Ikke tildelt"
                ),
                "Status": STATUS[task["status"]],
            }
        )
    st.dataframe(rows, hide_index=True, width="stretch")

    with st.container(border=True):
        st.subheader("Redigér opgave")
        task_id = st.selectbox(
            "Analyseopgave",
            list(tasks),
            key="selected-analysis",
            format_func=lambda i: f"{tasks[i]['method']} · {tasks[i]['sample_number']}",
        )
        task = tasks[task_id]
        assigned = task["assigned_to"]
        options = list(names)
        if assigned not in names:
            options.insert(0, None)
        # Undgå at gensende en gammel tildeling ved redigering af andre felter.
        revision = f"{task_id}-{assigned}-{task['status']}-{task['estimated_minutes']}"
        with st.form("analysis-" + revision):
            a, b, c = st.columns(3)
            technician = a.selectbox(
                "Ansvarlig laborant",
                options,
                index=options.index(assigned) if assigned in names else 0,
                format_func=lambda i: names.get(
                    i, "Behold inaktiv laborant" if assigned else "Ikke tildelt"
                ),
                key="tech-" + revision,
            )
            with b:
                status = status_input(task, "PENDING", "status-" + revision)
            minutes = c.number_input(
                "Forventet tid i minutter",
                min_value=1,
                value=task["estimated_minutes"],
                step=1,
                key="minutes-" + revision,
            )
            if st.form_submit_button("Gem opgave", type="primary"):
                values = {
                    "assigned_to": technician,
                    "status": status,
                    "estimated_minutes": minutes,
                }
                changes = {
                    k: v for k, v in values.items() if v is not None and v != task[k]
                }
                if changes:
                    api("/analyses/" + task_id, "PATCH", changes)
                    saved("Analyseopgaven er opdateret.")
                st.info("Ingen ændringer at gemme.")


st.set_page_config(page_title="EnviroLab Manager", layout="wide")
if "id_token" not in st.session_state:
    st.title("EnviroLab Manager")
    login()
    st.stop()

title, refresh, sign_out = st.columns([5, 1, 1], vertical_alignment="center")
title.title("EnviroLab Manager")
refresh.button("Opdatér", icon=":material/refresh:")
if sign_out.button("Log ud"):
    logout()
admin = api("/users/me")
st.text(f"Logget ind som {admin['name']} · Alle tider vises i dansk tid")
if message := st.session_state.pop("message", None):
    st.success(message)

# Hent kun data til den aktive fane.
dashboard_tab, samples_tab, create_tab, tasks_tab = st.tabs(
    ["Dashboard", "Prøveoversigt", "Opret prøve", "Analyseopgaver"],
    key="tabs",
    on_change="rerun",
)
if dashboard_tab.open:
    with dashboard_tab:
        dashboard()
if samples_tab.open:
    with samples_tab:
        overview()
if create_tab.open:
    with create_tab:
        create_sample()
if tasks_tab.open:
    with tasks_tab:
        analyses()
