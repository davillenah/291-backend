"""Runtime configuration. One mutable `settings` object read at call time (tests replace its fields).

Environment: EPC_ROLE (user|admin), EPC_ENV (dev|production), EPC_PROJECTS, EPC_DEV_KNOWLEDGE,
EPC_DATA, EPC_USER, EPC_ORG, EPC_REPO (repository root when the package is not run from a checkout),
EPC_COORDINATOR (folder of 291-coordinator: projects are created and calculated by the discipline harnesses; empty = off), EPC_HARNESS_PYTHON (the Python they run with),
EPC_FOLDER_BROWSER (on|off: choosing the folder of a project among those of this computer; off in production unless said),
EPC_DATABASE_URL, EPC_AUTH (simulated|required; production defaults to required), EPC_SIGNUP (closed|open),
EPC_SESSION_HOURS, EPC_COOKIE_SECURE (1 behind HTTPS), EPC_PUBLIC_URL (customer app address, for invitation links and provider redirects),
EPC_SECRET_KEY (signs the sign-in-with-provider cookies), EPC_OAUTH_<GOOGLE|GITHUB|FACEBOOK|LINKEDIN>_CLIENT_ID / _CLIENT_SECRET.
"""
import os
import secrets
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional


def _find_repo() -> Path:
    env = os.environ.get("EPC_REPO")
    if env:
        return Path(env)
    for p in Path(__file__).resolve().parents:
        if (p / "engine").is_dir() and (p / "claude").is_dir():
            return p
    raise RuntimeError("EPC-291 repository root not found; set EPC_REPO")


def _first(*paths: Path) -> Path:
    for p in paths:
        if p.exists():
            return p
    return paths[0]


PROVIDERS = ("google", "github", "facebook", "linkedin")


def _of_this_computer(name: str, env: str) -> bool:
    """What only makes sense when the platform runs on the computer of the person: on, unless it is production or the variable says otherwise."""
    return (os.environ.get(name) or ("off" if env == "production" else "on")).lower() == "on"


def _coordinator() -> Optional[Path]:
    return Path(os.environ["EPC_COORDINATOR"]) if os.environ.get("EPC_COORDINATOR") else None


def _oauth() -> dict:
    """The sign-in providers that have both of their values."""
    found = {p: {k: os.environ.get(f"EPC_OAUTH_{p.upper()}_{k.upper()}", "") for k in ("client_id", "client_secret")} for p in PROVIDERS}
    return {p: v for p, v in found.items() if all(v.values())}


@dataclass
class Settings:
    repo: Path
    engine: Path
    plugins_dir: Path
    skills_dir: Path
    schemas_dir: Path
    template_dir: Path
    methodologies_dir: Path
    build_tool: Path
    skill_check_tool: Path
    projects_dir: Path
    dev_knowledge: Path
    data_dir: Path              # master data: company profile, clients, people, logos (EPC_DATA)
    coordinator_dir: Optional[Path] = None      # the coordinator of the discipline harnesses (EPC_COORDINATOR); None = the platform works alone
    harness_python: str = "python"
    folder_browser: bool = True
    assistant: bool = True      # the chat of a project, with Claude Code of this computer (EPC_ASSISTANT); off in production
    database_url: str = ""      # identity and platform state (EPC_DATABASE_URL); empty = SQLite file in local/
    env: str = "dev"
    role: str = "user"          # "admin" unlocks the technical console; end users never see internals
    user: str = ""
    org: str = ""
    auth: str = "simulated"     # "simulated": role comes from EPC_ROLE (no login); "required": real accounts and sessions
    signup: str = "closed"      # "open": anyone may create an individual or company account; "closed": accounts by staff or invitation
    session_hours: int = 12
    cookie_secure: bool = False
    public_url: str = "http://localhost:5202"      # address of the customer app, used in invitation links (EPC_PUBLIC_URL)
    dev_master_user: str = "master"        # the development-only MASTER account (EPC_DEV_MASTER_USER / EPC_DEV_MASTER_PASSWORD); inert in production
    dev_master_password: str = ""
    console_url: str = "http://localhost:5203"     # address of the technical console, offered to the engineering team as a link (EPC_CONSOLE_URL)
    secret_key: str = ""        # signs the short-lived cookies of the sign-in with providers (EPC_SECRET_KEY); random per process when not set
    oauth: dict = field(default_factory=dict)      # provider -> {client_id, client_secret}, only the configured ones (EPC_OAUTH_<PROVIDER>_CLIENT_ID / _CLIENT_SECRET)

    @property
    def screens(self) -> list:
        """The addresses the screens of `291-frontend` are served from (a browser may call the API from them)."""
        own = [self.public_url, self.console_url]
        return own + [x.replace("//localhost", "//127.0.0.1") for x in own if "//localhost" in x]

    @property
    def layers_file(self) -> Path:
        """The catalog of DXF layers the MASTER edits (global; a project's own file will win over it later)."""
        return self.data_dir / "global" / "drawing-layers.json"

    @property
    def solutions_file(self) -> Path:
        """The document of standard solutions the MASTER edits (global; the company's and the project's own will win over it later)."""
        return self.data_dir / "global" / "standard-solutions.json"

    @classmethod
    def from_env(cls, repo: Optional[Path] = None) -> "Settings":
        repo = repo or _find_repo()
        local = repo / "local"
        env = os.environ.get("EPC_ENV", "dev")
        return cls(
            repo=repo,
            engine=repo / "engine",
            plugins_dir=repo / "claude" / "plugins",
            skills_dir=repo / "claude" / "skills",
            schemas_dir=repo / "shared" / "schemas",
            template_dir=repo / "management" / "templates" / "project-skeleton",
            methodologies_dir=repo / "management" / "methodologies",
            build_tool=repo / "tools" / "build" / "epc_build.py",
            skill_check_tool=repo / "tools" / "ci" / "check_skill_conflicts.py",
            projects_dir=Path(os.environ.get("EPC_PROJECTS", local / "projects")),
            dev_knowledge=Path(os.environ.get("EPC_DEV_KNOWLEDGE", local / "dev-knowledge")),
            data_dir=Path(os.environ.get("EPC_DATA", local / "data")),
            coordinator_dir=_coordinator(),
            harness_python=os.environ.get("EPC_HARNESS_PYTHON", "python"),
            assistant=_of_this_computer("EPC_ASSISTANT", env),
            folder_browser=_of_this_computer("EPC_FOLDER_BROWSER", env),
            database_url=os.environ.get("EPC_DATABASE_URL", ""),
            env=env,
            role=os.environ.get("EPC_ROLE", "user"),
            user=os.environ.get("EPC_USER", ""),
            org=os.environ.get("EPC_ORG", ""),
            auth=os.environ.get("EPC_AUTH") or ("required" if env == "production" else "simulated"),
            signup=os.environ.get("EPC_SIGNUP", "closed"),
            session_hours=int(os.environ.get("EPC_SESSION_HOURS", "12")),
            cookie_secure=os.environ.get("EPC_COOKIE_SECURE", "") == "1",
            public_url=os.environ.get("EPC_PUBLIC_URL", "http://localhost:5202").rstrip("/"),
            console_url=os.environ.get("EPC_CONSOLE_URL", "http://localhost:5203").rstrip("/"),
            dev_master_user=os.environ.get("EPC_DEV_MASTER_USER", "master").strip().lower() or "master",
            dev_master_password=os.environ.get("EPC_DEV_MASTER_PASSWORD", ""),
            secret_key=os.environ.get("EPC_SECRET_KEY") or secrets.token_urlsafe(32),
            oauth=_oauth(),
        )


settings = Settings.from_env()
