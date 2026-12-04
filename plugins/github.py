"""GitHub: neue Sterne auf deinen Repos, laufende und fehlgeschlagene Actions-Builds.
Nutzt die GitHub-CLI (gh) – wenn du dort angemeldet bist, läuft es ohne weitere Eingaben."""
from __future__ import annotations

import calendar
import json
import os
import shutil
import time

from core.activity import BACKGROUND, NORMAL, URGENT
from core.plugin import Plugin, run_hidden
from ui.fx import CYAN, GREEN, RED, YELLOW


def gh_exe() -> str | None:
    exe = shutil.which("gh")
    if exe:
        return exe
    for p in (r"C:\Program Files\GitHub CLI\gh.exe", os.path.expandvars(r"%LOCALAPPDATA%\Programs\GitHub CLI\gh.exe")):
        if os.path.exists(p):
            return p
    return None


class GitHubPlugin(Plugin):
    name = "github"
    title = "GitHub"
    description = "Neue Sterne und Actions-Builds deiner Repos"

    @classmethod
    def detect(cls) -> str:
        exe = gh_exe()
        if not exe:
            return "✗ GitHub-CLI (gh) nicht installiert"
        try:
            out = run_hidden([exe, "api", "user", "--jq", ".login"], timeout=10).strip()
        except Exception:
            out = ""
        return f"✓ angemeldet als {out}" if out else "✗ in gh nicht angemeldet (gh auth login)"

    def start(self) -> None:
        self.exe = gh_exe()
        self.stars: dict[str, int] | None = None
        self.runs: dict[str, dict] = {}      # Repo -> letzter gesehener Lauf
        if self.exe:
            self.every(90, self.poll, first_delay=5)

    def api(self, path: str):
        out = run_hidden([self.exe, "api", path], timeout=20)
        return json.loads(out) if out.strip() else None

    def poll(self) -> None:
        repos = self.api("user/repos?per_page=50&sort=pushed&affiliation=owner") or []
        stars = {r["full_name"]: int(r.get("stargazers_count", 0)) for r in repos}
        if self.stars is not None:
            for name, n in stars.items():
                gained = n - self.stars.get(name, n)
                if gained > 0:
                    short = name.split("/", 1)[-1]
                    self.push(f"star-{short}", alert=True, title=f"Neuer Stern für {short}!",
                              subtitle=f"jetzt {n} Stern{'e' if n != 1 else ''}", label="GITHUB // STERN",
                              compact_title=f"★ {short}", compact=f"+{gained}", icon="star", color=YELLOW,
                              priority=NORMAL, ttl=60)
        self.stars = stars
        cutoff = time.time() - 2 * 86400
        for r in repos:
            pushed = r.get("pushed_at") or ""
            try:
                ts = calendar.timegm(time.strptime(pushed, "%Y-%m-%dT%H:%M:%SZ"))
            except ValueError:
                continue
            if ts >= cutoff:
                self.check_runs(r["full_name"])

    def check_runs(self, repo: str) -> None:
        data = self.api(f"repos/{repo}/actions/runs?per_page=1") or {}
        runs = data.get("workflow_runs") or []
        short = repo.split("/", 1)[-1]
        key = f"run-{short}"
        if not runs:
            return
        run = runs[0]
        prev = self.runs.get(repo)
        self.runs[repo] = {"id": run["id"], "status": run["status"]}
        wf = run.get("name") or "Build"
        if run["status"] in ("queued", "in_progress", "waiting", "pending"):
            self.push(key, title=f"{wf} läuft", subtitle=f"{short} · {run.get('head_branch', '')}",
                      label="GITHUB // ACTIONS", compact_title=f"{short} · Build", compact="…", icon="git",
                      color=CYAN, priority=BACKGROUND, busy=True)
            return
        fresh = prev is None or prev["id"] != run["id"] or prev["status"] != "completed"
        if prev is None or not fresh:
            if prev is None:
                self.clear(key)
            return
        if run.get("conclusion") == "failure":
            self.push(key, alert=True, title=f"{wf} fehlgeschlagen", subtitle=f"{short} · klicken zum Öffnen",
                      label="GITHUB // ACTIONS", compact_title=f"{short} · Build kaputt", compact="✕", icon="git",
                      color=RED, priority=URGENT, ttl=1800)
            self.urls = getattr(self, "urls", {})
            self.urls[key] = run.get("html_url", "")
        elif run.get("conclusion") == "success":
            self.push(key, title=f"{wf} erfolgreich", subtitle=short, label="GITHUB // ACTIONS",
                      compact_title=f"{short} · Build ok", compact="✓", icon="check", color=GREEN,
                      priority=BACKGROUND, ttl=20)
        else:
            self.clear(key)

    def on_click(self, act_id: str) -> None:
        url = getattr(self, "urls", {}).get(act_id.split(":", 1)[1])
        if url:
            import webbrowser
            webbrowser.open(url)
