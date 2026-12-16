# EnviroLab Manager

EnviroLab Manager hjælper laboratoriekoordinatoren med at planlægge prøver og fordele analyseopgaver. En prøve kan kræve flere analyser med hver sin varighed og laborant. En fælles deadline fortæller derfor ikke i sig selv, hvilken opgave der haster mest. Applikationen viser både tiden frem til fristen og den forventede arbejdstid.

## Funktioner

Log ind med e-mail og adgangskode som aktiv administrator. Brugerfladen viser tider i dansk tid (`Europe/Copenhagen`) og har fire faner.

| Fane | Hvad kan koordinatoren gøre? |
| --- | --- |
| Dashboard | Se antal aktive prøver, afventende analyser, aktive prøver over deadline og afsluttede analyser. Se overskredne prøver i en tabel og arbejdsbelastning pr. aktiv laborant i et søjlediagram. |
| Prøveoversigt | Filtrér på prøvetype, status og analysemetode. Ret prøvens status eller deadline. |
| Opret prøve | Vælg prøvetype, en eller flere forskellige analysemetoder, forventet tid i hele minutter pr. metode og en fælles deadline. Prøven og opgaverne gemmes samlet. |
| Analyseopgaver | Se opgaver i prioriteret rækkefølge, skjul afsluttede opgaver, tildel en aktiv laborant og ret status eller tidsestimat. |

En aktiv prøve har status `RECEIVED` eller `IN_PROGRESS`. Fristen er overskredet, når den ligger før det aktuelle tidspunkt. Kun analyser med status `PENDING` tæller som afventende. Arbejdsbelastningen summerer de estimerede minutter for tildelte analyser med status `PENDING` eller `IN_PROGRESS`. Både prøver og analyser kan afsluttes med status `COMPLETED`.

**Tidsbufferen** er antallet af minutter til prøvens deadline minus analysens estimerede varighed. Med 45 minutter til deadline og en analysetid på 60 minutter er bufferen −15 minutter. Opgaver med mindst buffer vises først. Afsluttede opgaver står sidst.

## Teknologier og arkitektur

Projektet bruger Python 3.12. uv opretter det virtuelle miljø og installerer versionerne fra `uv.lock`. Docker Compose kan starte begge tjenester med samme Python-miljø.

Koden ligger i `src/envirolab_manager/`. Et kald fra brugerfladen følger disse lag.

1. **Brugerflade** – `streamlit_app.py` bruger Streamlit til formularer, tabeller og diagrammer. HTTPX sender login til Firebase Authentication og API-kald til Flask.
2. **API** – `app.py` forbinder lagene og kontrollerer adgang. Flask-ruterne i `routes/` håndterer HTTP-kald og svar. Pydantic i `schemas/` validerer blandt andet status, tidsestimater og deadlines med tidszone.
3. **Forretningslogik** – `services/` håndterer blandt andet oprettelse af analyseopgaver, prioritering og kontrol af laboranter. Streamlit bruger dashboardservicen direkte til at beregne nøgletal fra API-svarene.
4. **Datalag** – `repositories/` samler læsning og skrivning i Firestore. Dataklasser og statusværdier i `models/` beskriver brugere, prøver og analyser.

Firebase Authentication håndterer login, så applikationen ikke skal gemme adgangskoder. Flask bruger Firebase Admin SDK til at kontrollere ID-tokenet og læse brugerens aktuelle rettigheder i Firestore. Firestore gemmer dokumenter i `users`, `samples` og `sampleAnalyses`.

OpenAPI 3.0.3 beskriver API'ets input og svar. Swagger UI gør det muligt at afprøve kald i browseren. Pytest kontrollerer funktionaliteten, mens Ruff kontrollerer kode og formatering.

## Firebase og lokal konfiguration

Begge opstartsmetoder kræver adgang til Firebase-projektet `envirolab-manager`. Koden afviser andre projekt-id'er. Kør alle kommandoer fra projektets rod.

1. Brug en godkendt servicekontonøgle til projektet med adgang til Firestore og Firebase Authentication. Gem JSON-filen lokalt som `credentials/serviceAccountKey.json`.
2. Kopiér `.env.example` til `.env`, hvis du ikke allerede har filen. Udfyld `FIREBASE_API_KEY` med projektets web-API-nøgle. Behold den angivne sti, hvis filen ligger som beskrevet.

```dotenv
GOOGLE_APPLICATION_CREDENTIALS=credentials/serviceAccountKey.json
FIREBASE_API_KEY=
```

Hold `.env` og servicekontonøglen uden for Git og afleveringsarkivet. Indtast kun brugerens adgangskode i loginformularen.

Login kræver, at e-mail og adgangskode er aktiveret i Firebase Authentication. Præcis ét dokument i `users` skal have et `uid`-felt, der matcher kontoens Firebase UID. Dokumentets eget ID bruges separat. Administratoren skal have `active` sat til `true`, `role` sat til `ADMIN` og et udfyldt `name`. Brugerlisten læser også `email` og `createdAt` (tidsstempel). Kun aktive brugere med rollen `LAB_TECHNICIAN` kan få tildelt analyser.

## Installation og opstart uden Docker

Installér uv, og kør følgende fra projektets rod. uv læser Python-versionen fra `.python-version` og opretter `.venv` med projektets afhængigheder og udviklingsværktøjer.

```sh
uv sync --locked
```

Start Flask i den første terminal.

```sh
uv run flask --app envirolab_manager.app run --port 5000
```

Når [sundhedstjekket](http://127.0.0.1:5000/health) svarer, startes Streamlit i en anden terminal.

```sh
uv run streamlit run src/envirolab_manager/streamlit_app.py --server.port 8501
```

## Opstart med Docker Compose

Start Docker med Compose installeret. Sørg for, at port 5000 og 8501 er ledige. Docker bygger selv Python-miljøet, så lokal installation af uv er valgfri.

```sh
docker compose up --build
```

Compose læser `.env` og monterer servicekontonøglen skrivebeskyttet i Flask-containeren. Streamlit får web-API-nøglen og bruger `http://flask:5000/api` på det interne netværk. Compose venter på et vellykket svar fra `/health`, før Streamlit starter.

## Lokale adresser

| Tjeneste | Adresse |
| --- | --- |
| Streamlit | http://127.0.0.1:8501 |
| Swagger UI | http://127.0.0.1:5000/docs |
| OpenAPI i JSON-format | http://127.0.0.1:5000/openapi.json |
| Flask-sundhedstjek | http://127.0.0.1:5000/health |

Dokumentationen og sundhedstjekket er offentligt tilgængelige på den lokale server. Alle ruter under `/api/` kræver et gyldigt Firebase ID-token og en aktiv administrator. I Swagger UI kan du vælge **Authorize** og indsætte ID-tokenet uden ordet `Bearer`. POST og PATCH kan ændre data i det tilsluttede projekt.

## Test og kodekontrol

Kør kommandoerne efter installation med uv. Testene bruger simulerede database- og login-kald og kræver hverken en privat servicekontonøgle eller kørende servere.

```sh
uv run pytest
uv run ruff check .
uv run ruff format --check .
```

## Kendte begrænsninger

- Der følger ingen lokal demodatabase eller testkonto med. Login og dataadgang kræver netværk. Swagger UI henter sine filer fra et CDN.
- Kun aktive administratorer har adgang til brugerfladen. Brugerkonti og roller administreres uden for applikationen.
- Koordinatoren opdaterer prøve- og analysestatus hver for sig. Den sidste afsluttede analyse lukker ikke automatisk prøven.
- Arbejdsbelastningen bruger hele tidsestimatet, også for igangværende opgaver. Den tager ikke højde for allerede brugt tid eller arbejdstider.
- Sundhedstjekket viser, om Flask svarer. Det kontrollerer ikke login eller adgang til Firestore.
