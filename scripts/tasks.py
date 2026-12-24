#!/usr/bin/env python3
"""This project's task list. It lives in Solaris, Tony's own system, and not in this repository or in Notion.

  python3 scripts/tasks.py project                       # what the project is, the decisions made, the milestones
  python3 scripts/tasks.py list [--all] [--milestone "Release 1"]
  python3 scripts/tasks.py show 767
  python3 scripts/tasks.py new "Title" [--detail "..."] [--milestone "Backlog"] [--priority high] [--due 2027-01-31]
  python3 scripts/tasks.py update 767 --status done      # todo, doing, done or dropped
  python3 scripts/tasks.py update 767 --detail-file notes.md --due none

"none" empties a field. --detail-file - reads the text from standard input. --json prints the raw answer.

The access is a key that opens the tasks of this project and nothing else. It is never written in this repository, which
is public. The script reads three values from the environment (SOLARIS_URL, SOLARIS_PUBLISHABLE_KEY and SOLARIS_TOKEN) or
from ~/.config/solaris/tasks.json ({"url": ..., "publishable_key": ..., "token": ...}). In a cloud session the proxy puts
the token in the request, so SOLARIS_TOKEN stays unset there.
"""

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

PROJECT = "Pearls"
CONFIG = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "solaris" / "tasks.json"
STATUS = {"todo": "A fazer", "doing": "Fazendo", "done": "Feito", "dropped": "Descartada"}
PRIORITY = {"high": "Alta", "medium": "Média", "low": "Baixa"}


def config():
    saved = {}
    if CONFIG.exists():
        saved = json.loads(CONFIG.read_text(encoding="utf-8"))
    url = os.environ.get("SOLARIS_URL") or saved.get("url")
    key = os.environ.get("SOLARIS_PUBLISHABLE_KEY") or saved.get("publishable_key")
    if not url or not key:
        sys.exit(
            "No access to the task list here: SOLARIS_URL and SOLARIS_PUBLISHABLE_KEY are not set, and "
            f"{CONFIG} does not have them. Ask Tony to set it up; do not ask for the key in the chat."
        )
    if not re.match(r"https://|http://(localhost|127\.0\.0\.1)[:/]", url):
        sys.exit("SOLARIS_URL must start with https://, because the key goes in the request.")
    return url.rstrip("/"), key, os.environ.get("SOLARIS_TOKEN") or saved.get("token") or "proxy-injected"


def call(action, data):
    url, key, token = config()
    request = urllib.request.Request(
        url + "/rest/v1/rpc/tarefas_por_chave",
        data=json.dumps({"projeto": PROJECT, "acao": action, "dados": data}).encode(),
        headers={"apikey": key, "x-solaris-token": token, "Content-Type": "application/json", "Content-Profile": "app"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return json.load(response)
    except urllib.error.HTTPError as error:
        body = error.read().decode("utf-8", "replace")
        try:
            body = json.loads(body).get("message") or body
        except (ValueError, AttributeError):
            pass
        sys.exit(f"The task list refused ({error.code}): {body[:300]}")
    except urllib.error.URLError as error:
        sys.exit(f"The task list did not answer: {error.reason}")


def fields(args):
    data = {}
    for name, field, names in (
        ("title", "titulo", None),
        ("detail", "detalhe", None),
        ("milestone", "marco", None),
        ("priority", "prioridade", PRIORITY),
        ("due", "prazo", None),
        ("status", "status", STATUS),
    ):
        value = getattr(args, name, None)
        if value is not None:
            data[field] = None if value == "none" else (names or {}).get(value, value)
    if args.detail_file:
        text = sys.stdin.read() if args.detail_file == "-" else Path(args.detail_file).read_text(encoding="utf-8")
        data["detalhe"] = text
    return data


def line(task):
    status = next((en for en, pt in STATUS.items() if pt == task["status"]), task["status"])
    priority = next((en for en, pt in PRIORITY.items() if pt == task.get("prioridade")), "")
    extra = [x for x in (priority, task.get("prazo") and f"due {task['prazo']}", task.get("feita_em") and f"on {task['feita_em']}") if x]
    return f"#{task['id']} {status:<7} {task['titulo']}" + (f"  ({', '.join(extra)})" if extra else "")


def show(args, answer):
    if args.json:
        print(json.dumps(answer, ensure_ascii=False, indent=2))
    elif args.command == "project":
        print(f"{answer['nome']}\n\n{answer.get('instrucoes', '')}\n\nMilestones:")
        for m in answer["marcos"]:
            print(f"- {m['titulo']}: {m['abertas']} open, {m['feitas']} done" + (f". Ready when: {m['pronto_quando']}" if m.get("pronto_quando") else ""))
    elif args.command == "list":
        milestone = object()
        for task in answer:
            if task.get("marco") != milestone:
                milestone = task.get("marco")
                print(f"\n{milestone or 'No milestone'}")
            print("  " + line(task))
        if not answer:
            print("No task.")
    else:
        print(line(answer))
        if answer.get("marco"):
            print(f"Milestone: {answer['marco']}")
        if args.command == "show" and answer.get("detalhe"):
            print("\n" + answer["detalhe"])


def main():
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--json", action="store_true", help="print the raw answer")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("project", parents=[common])
    listing = commands.add_parser("list", parents=[common])
    listing.add_argument("--all", action="store_true", help="the done and the dropped ones too")
    listing.add_argument("--milestone")
    commands.add_parser("show", parents=[common]).add_argument("id", type=int)
    new = commands.add_parser("new", parents=[common])
    new.add_argument("title")
    update = commands.add_parser("update", parents=[common])
    update.add_argument("id", type=int)
    update.add_argument("--title")
    update.add_argument("--status", choices=STATUS)
    for command in (new, update):
        text = command.add_mutually_exclusive_group()
        text.add_argument("--detail")
        text.add_argument("--detail-file")
        command.add_argument("--milestone")
        command.add_argument("--priority", choices=[*PRIORITY, "none"])
        command.add_argument("--due", help="YYYY-MM-DD")
    args = parser.parse_args()

    if args.command == "project":
        answer = call("projeto", {})
    elif args.command == "list":
        answer = call("listar", {"todas": args.all, **({"marco": args.milestone} if args.milestone else {})})
    elif args.command == "show":
        answer = call("ver", {"id": args.id})
    elif args.command == "new":
        answer = call("nova", fields(args))
    else:
        data = fields(args)
        if not data:
            parser.error("say what to change")
        answer = call("mudar", {"id": args.id, **data})
    show(args, answer)


if __name__ == "__main__":
    main()
