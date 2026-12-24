#!/usr/bin/env python3
"""Shared-plan helper for several AI agents on one repo. Needs only git and Python.

  relay.py init --skill-dir DIR      add the shared files to this repo
  relay.py new ID "Title" --agent A  create a task branch and brief
  relay.py status                    show every task from its branch
  relay.py reassign ID AGENT --reason "..."   hand a task to another agent
  relay.py skills --from DIR [NAME ...]       copy skills into this repo, or
                                              refresh the ones copied before

Nothing here pushes. Commit messages and briefs are plain text, so an agent
that can't run this can make the same edits by hand.
"""
import argparse, datetime, hashlib, json, os, re, shutil, subprocess, sys, time

TASKS = ".agents/tasks"
STALL_HOURS = 3
SKILLS = ".agents/skills"
SKILLS_LOCK = f"{SKILLS}/.relay.json"  # what each copy looked like when it was made
SKIP = {"__pycache__", "evals", ".git", ".DS_Store"}
KEY_FILE = re.compile(r"(\.(jks|keystore|p12|pfx|pem|key)|(^|/)\.env[^/]*)$", re.I)
KEY_TEXT = re.compile(rb"-----BEGIN [A-Z ]*PRIVATE KEY-----")


def git(*args, check=True):
    r = subprocess.run(["git", *args], capture_output=True, text=True)
    if check and r.returncode:
        sys.exit(f"git {' '.join(args)} failed:\n{r.stderr.strip()}")
    return r.stdout.strip() if r.returncode == 0 else ""


def has_remote():
    return "origin" in git("remote").split()


def fetch():
    if has_remote() and subprocess.run(
            ["git", "fetch", "-q", "--prune", "origin", "+refs/heads/*:refs/remotes/origin/*"],
            capture_output=True).returncode:
        print("warning: could not reach the remote; showing what is known locally\n")


def base_ref():
    head = git("symbolic-ref", "-q", "refs/remotes/origin/HEAD", check=False)
    for ref in ([head] if head else []) + ["origin/main", "origin/master", "main", "master"]:
        if git("rev-parse", "-q", "--verify", ref, check=False):
            return ref
    sys.exit("Can't find the default branch; pass --base.")


def need_clean():
    if git("status", "--porcelain", "--untracked-files=no"):
        sys.exit("There are uncommitted changes. Commit them first.")


def fields(text):
    m = re.match(r"---\n(.*?)\n---", text, re.S)
    return dict(re.findall(r"^(\w+):[ \t]*(.*)$", m.group(1), re.M)) if m else {}


def is_ancestor(a, b):
    return subprocess.run(["git", "merge-base", "--is-ancestor", a, b]).returncode == 0


def task_branches():
    """name -> newest ref (local or origin) for each task/* branch."""
    found = {}
    for line in git("for-each-ref", "--format=%(refname) %(committerdate:unix)",
                    "refs/heads/task/", "refs/remotes/origin/task/").splitlines():
        ref, when = line.rsplit(" ", 1)
        name = ref.split("/task/", 1)[1]
        old = found.get(name)
        # History beats dates, because agents' clocks differ.
        if not old or is_ancestor(old[0], ref) or (
                not is_ancestor(ref, old[0]) and int(when) > old[1]):
            found[name] = (ref, int(when))
    return found


def find_task(tid):
    hits = [n for n in task_branches() if n.split("-")[0].lower() == tid.lower()]
    if len(hits) != 1:
        sys.exit(f"Expected one branch for {tid}, found {len(hits)}: {', '.join(hits) or 'none'}")
    return hits[0]


def one_line(value, what):
    value = " ".join(value.split())
    if not value:
        sys.exit(f"{what} can't be empty.")
    return value


def skill_files(folder):
    """relative path -> bytes for the files of a skill worth sharing."""
    out = {}
    for here, dirs, names in os.walk(folder):
        dirs[:] = sorted(d for d in dirs if d not in SKIP)
        for n in sorted(names):
            full = os.path.join(here, n)
            if n in SKIP or os.path.islink(full):
                continue
            with open(full, "rb") as f:
                out[os.path.relpath(full, folder).replace(os.sep, "/")] = f.read()
    return out


def digest(files):
    h = hashlib.sha256()
    for name, data in sorted(files.items()):
        # Git may change line endings; that is not an edit.
        h.update(name.encode() + b"\0" + hashlib.sha256(data.replace(b"\r\n", b"\n")).digest())
    return h.hexdigest()


def skills(a):
    source = os.path.abspath(a.source)
    os.chdir(git("rev-parse", "--show-toplevel"))
    lock = {}
    if os.path.exists(SKILLS_LOCK):
        with open(SKILLS_LOCK, encoding="utf-8") as f:
            lock = json.load(f)
    names = a.names or sorted(lock)
    if not names:
        print("No skills have been copied into this repo yet. Name the ones to add.")
        return
    problems, changed = 0, []
    for name in names:
        src, dst = os.path.join(source, name), f"{SKILLS}/{name}"
        if not re.fullmatch(r"[A-Za-z0-9_-]+", name) or not os.path.isfile(os.path.join(src, "SKILL.md")):
            print(f"{name}: not found in {source}")
            problems += 1
            continue
        want = skill_files(src)
        secret = [f for f, data in want.items() if KEY_FILE.search(f) or KEY_TEXT.search(data)]
        if secret:
            print(f"{name}: NOT copied, it holds what looks like a key: {', '.join(secret)}")
            problems += 1
            continue
        have = digest(skill_files(dst)) if os.path.isdir(dst) else None
        if have == digest(want):
            print(f"{name}: up to date")
            if lock.get(name) != have:
                lock[name] = have
                changed.append(name)
            continue
        if have and have != lock.get(name) and not a.force:
            why = "was edited in this repo" if name in lock else "was not added by this tool"
            print(f"{name}: left alone, the repo copy {why}. Compare them, then use --force to replace it.")
            problems += 1
            continue
        verb = "out of date" if have else "missing"
        if a.check:
            print(f"{name}: {verb}")
            problems += 1
            continue
        shutil.rmtree(dst, ignore_errors=True)
        for rel in want:
            os.makedirs(os.path.dirname(f"{dst}/{rel}"), exist_ok=True)
            shutil.copy(os.path.join(src, rel), f"{dst}/{rel}")
        lock[name] = digest(want)
        changed.append(name)
        print(f"{name}: {'refreshed' if have else 'added'}")
    if changed and not a.check:
        with open(SKILLS_LOCK, "w", encoding="utf-8") as f:
            f.write(json.dumps(lock, indent=2, sort_keys=True) + "\n")
        git("add", "-A", "-f", SKILLS_LOCK, *[f"{SKILLS}/{n}" for n in changed])
        print("Staged. Commit and open a PR.")
    sys.exit(1 if problems else 0)


def init(a):
    assets = os.path.join(os.path.abspath(a.skill_dir), "assets")
    os.chdir(git("rev-parse", "--show-toplevel"))
    os.makedirs(TASKS, exist_ok=True)
    # Shared instructions are refreshed on re-run; the project's own plan is not.
    shutil.copy(os.path.join(assets, "MANAGER.md"), ".agents/MANAGER.md")
    shutil.copy(os.path.abspath(__file__), ".agents/relay.py")
    if not os.path.exists(".agents/PLAN.md"):
        shutil.copy(os.path.join(assets, "PLAN.md"), ".agents/PLAN.md")
    section = open(os.path.join(assets, "AGENTS-section.md"), encoding="utf-8").read().strip()
    linked = os.path.islink("CLAUDE.md") or os.path.islink("AGENTS.md")
    if not os.path.exists("AGENTS.md") and os.path.exists("CLAUDE.md"):
        print("note: CLAUDE.md has rules the other agents won't see; move shared ones to AGENTS.md")
    text = open("AGENTS.md", encoding="utf-8").read() if os.path.exists("AGENTS.md") else ""
    if not re.search(r"^## Owner's rules", text, re.M):
        text = (text.rstrip() + "\n\n" if text.strip() else "") + OWNER_RULES
    pattern = r"<!-- relay:start -->.*?<!-- relay:end -->"
    if re.search(pattern, text, re.S):
        text = re.sub(pattern, lambda _: section, text, flags=re.S)
    else:
        text = (text.rstrip() + "\n\n" if text.strip() else "") + section + "\n"
    open("AGENTS.md", "w", encoding="utf-8").write(text)
    claude = open("CLAUDE.md", encoding="utf-8").read() if os.path.exists("CLAUDE.md") else ""
    if not linked and "@AGENTS.md" not in claude:
        open("CLAUDE.md", "w", encoding="utf-8").write("@AGENTS.md\n" + ("\n" + claude if claude else ""))
    extra = []
    if a.antigravity:
        os.makedirs(".github/workflows", exist_ok=True)
        extra = [".github/workflows/antigravity.yml"]
        shutil.copy(os.path.join(assets, "antigravity.yml"), extra[0])
    # -f because some repos ignore *.md
    git("add", "-f", *extra, ".agents/MANAGER.md", ".agents/PLAN.md", ".agents/relay.py", "AGENTS.md", "CLAUDE.md")
    print("Added and staged. Fill in .agents/PLAN.md, commit, and open a PR.")


def new(a):
    if not re.fullmatch(r"[A-Za-z0-9]+", a.id):
        sys.exit("Use letters and digits for the ID, such as T03.")
    title, agent = one_line(a.title, "Title"), one_line(a.agent, "Agent").lower()
    os.chdir(git("rev-parse", "--show-toplevel"))
    need_clean()
    fetch()
    if any(n.split("-")[0].lower() == a.id.lower() for n in task_branches()):
        sys.exit(f"{a.id} already exists.")
    base = a.base or base_ref()
    if any(f.lower().startswith(f"{TASKS}/{a.id}-".lower())
           for f in git("ls-tree", "-r", "--name-only", base, TASKS + "/").splitlines()):
        sys.exit(f"{a.id} was already used by a finished task.")
    plan = git("show", f"{base}:.agents/PLAN.md", check=False)
    if not plan:
        sys.exit(f"{base} has no .agents/PLAN.md. Merge the setup PR first.")
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:40].strip("-") or "task"
    name = f"{a.id}-{slug}"
    git("checkout", "-q", "--no-track", "-b", f"task/{name}", base)
    os.makedirs(TASKS, exist_ok=True)
    path = f"{TASKS}/{name}.md"
    text = TASK
    for key, value in {"id": a.id, "agent": agent, "date": str(datetime.date.today()), "title": title}.items():
        text = text.replace("{" + key + "}", value)
    open(path, "w", encoding="utf-8").write(text)
    git("add", "-f", path)
    git("commit", "-q", "-m", f"chore(relay): start {a.id} for {agent}")
    print(f"On task/{name}. Fill in {path}, set status: ready, commit, push, and open a draft PR.")


def status(a):
    fetch()
    base = base_ref()
    rows, now = [], time.time()
    for name, (ref, when) in sorted(task_branches().items()):
        path = f"{TASKS}/{name}.md"
        text = git("show", f"{ref}:{path}", check=False)
        info = fields(text)
        # Finished tasks reach the default branch with their brief (squash merges too).
        if text and git("show", f"{base}:{path}", check=False):
            continue
        hours = (now - when) / 3600
        state = info.get("status", "no brief")
        if state in ("ready", "working") and hours > STALL_HOURS:
            state += " STALLED?"
        log = re.findall(r"^- (.*)$", text.split("## Log")[-1], re.M)
        if state == "stopped" and log:
            state += f" ({log[-1]})"
        step = re.search(r"\*\*Next step:\*\*[ \t]*(.*)", text)
        lesson = re.search(r"\*\*Lesson for others:\*\*[ \t]*(.*)", text)
        rows.append((name, info.get("agent", "?"), state,
                     f"{hours:.0f}h ago" if hours >= 1 else f"{hours * 60:.0f}m ago",
                     step.group(1) if step else "",
                     lesson.group(1).strip() if lesson else ""))
    done = [f for f in git("ls-tree", "-r", "--name-only", base, TASKS + "/", check=False).splitlines()
            if f.endswith(".md")]
    if not rows:
        print("No open tasks.")
    for name, agent, state, age, step, lesson in rows:
        print(f"{name}\n  {agent} | {state} | last commit {age}\n  next: {step}")
        if lesson.rstrip(".").lower() not in ("", "none"):
            print(f"  suggested lesson: {lesson}")
    print(f"\n{len(rows)} open, {len(done)} merged")


def reassign(a):
    agent, reason = one_line(a.agent, "Agent").lower(), one_line(a.reason, "Reason")
    os.chdir(git("rev-parse", "--show-toplevel"))
    need_clean()
    fetch()
    name = find_task(a.id)
    branch, remote = f"task/{name}", f"refs/remotes/origin/task/{name}"
    if git("rev-parse", "-q", "--verify", f"refs/heads/{branch}", check=False):
        git("checkout", "-q", branch)
        if git("rev-parse", "-q", "--verify", remote, check=False):
            git("merge", "-q", "--ff-only", remote)
    else:
        git("checkout", "-q", "-b", branch, "--track", f"origin/{branch}")
    path = f"{TASKS}/{name}.md"
    text = open(path, encoding="utf-8").read()
    old = fields(text).get("agent", "?")
    if old == agent:
        sys.exit(f"{a.id} is already with {agent}.")
    text = re.sub(r"^agent:.*$", lambda _: f"agent: {agent}", text, count=1, flags=re.M)
    if fields(text).get("status") != "draft":  # an unwritten brief isn't ready for anyone
        text = re.sub(r"^status:.*$", "status: ready", text, count=1, flags=re.M)
    text = text.rstrip() + f"\n- {datetime.date.today()} {old} -> {agent}: {reason}\n"
    open(path, "w", encoding="utf-8").write(text)
    git("add", "-f", path)
    git("commit", "-q", "-m", f"chore(relay): hand {a.id} from {old} to {agent}")
    print(f"{a.id}: {old} -> {agent}. Now push {branch} and dispatch.")


OWNER_RULES = """## Owner's rules

How the owner wants work done here. The manager adds to this when the owner says so.

"""

TASK = """---
id: {id}
title: {title}
agent: {agent}
status: draft
---

# {id}: {title}

## What and why


## Files likely involved


## Done when

- [ ]

## Handoff

**Done:** nothing yet
**Next step:** start from the top
**Tried and failed:** nothing
**Lesson for others:** none

## Log

- {date} created for {agent}
"""

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(required=True)
    c = s.add_parser("init"); c.add_argument("--skill-dir", required=True)
    c.add_argument("--antigravity", action="store_true", help="also add the GitHub job that runs Antigravity")
    c.set_defaults(f=init)
    c = s.add_parser("new"); c.add_argument("id"); c.add_argument("title")
    c.add_argument("--agent", required=True); c.add_argument("--base"); c.set_defaults(f=new)
    c = s.add_parser("status"); c.set_defaults(f=status)
    c = s.add_parser("reassign"); c.add_argument("id"); c.add_argument("agent")
    c.add_argument("--reason", required=True); c.set_defaults(f=reassign)
    c = s.add_parser("skills"); c.add_argument("names", nargs="*")
    c.add_argument("--from", dest="source", required=True, help="folder that holds the skill folders")
    c.add_argument("--check", action="store_true", help="only report, change nothing")
    c.add_argument("--force", action="store_true", help="replace a copy that was edited here")
    c.set_defaults(f=skills)
    a = p.parse_args(); a.f(a)
