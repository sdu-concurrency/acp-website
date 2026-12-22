#!/usr/bin/env python3

"""Generates data/dist/publications.json using yq and qlever.dev"""

from datetime import datetime
from json import load, dumps
from pathlib import Path
from subprocess import run
from typing import Any
from urllib.parse import urlencode
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent.parent
PEOPLE = ROOT / "data/people.yaml"
OUT = ROOT / "data/dist/publications.json"
ENDPOINT = "https://qlever.dev/api/dblp"
SEP = " | "
SPARQL_QUERY = """PREFIX dblp: <https://dblp.org/rdf/schema#>
PREFIX xsd:  <http://www.w3.org/2001/XMLSchema#>
SELECT ?title (GROUP_CONCAT(DISTINCT ?authorName; separator="%s") AS ?authors)
     ?venue ?year ?link
WHERE {
  VALUES ?selected { %s }
  ?pub dblp:authoredBy ?selected ;
     dblp:title ?title ;
     dblp:yearOfPublication ?year ;
     dblp:authoredBy ?author .
  ?author dblp:primaryCreatorName ?authorName .
  OPTIONAL { ?pub dblp:publishedIn ?venue . }
  OPTIONAL { ?pub dblp:primaryDocumentPage ?link . }
}
GROUP BY ?pub ?title ?venue ?year ?link
ORDER BY DESC(STR(?year)) ?title
"""
HEADERS = {
    "Accept": "application/sparql-results+json",
    "User-Agent": "acp-website publications"
}
TIMEOUT = 60
YQ_QUERY = "del(.discharged) | .[][].dblp | select(. != null)"
YQ_CMD = "yq", "-r", YQ_QUERY, PEOPLE


def read_pids() -> list[str]:
  return run(YQ_CMD, check=True, capture_output=True, text=True).stdout.split()


def pid_to_url(pid: str) -> str:
  return f"<https://dblp.org/pid/{pid}>"


def build_query(pids: list[str]) -> bytes:
  urls = map(pid_to_url, pids)
  authors = " ".join(urls)
  sql = SPARQL_QUERY % (SEP, authors)
  return urlencode({"query": sql}).encode()


def run_query(query: bytes) -> list[dict[str, Any]]:
  req = Request(ENDPOINT, query, HEADERS)
  with urlopen(req, timeout = TIMEOUT) as r:
    return load(r)["results"]["bindings"]


def to_pub(row: dict[str, Any]) -> dict[str, Any]:
  def get(k: str) -> str:
    return row.get(k, {}).get("value")
  return {
  "title": get("title"),
  "authors": get("authors").split(SEP),
  "venue": get("venue"),
  "year": int(get("year")),
  "link": get("link"),
  }


def process(response: list[dict[str, Any]]) -> dict[str, str | list[dict[str, Any]]]:
  return {
    "date": str(datetime.now()),
    "items": list(map(to_pub, response))
  }


def write(output: str) -> None:
  OUT.parent.mkdir(exist_ok=True)
  _ = OUT.write_text(output, encoding="utf-8")


def serialize(pubs: dict[str, Any]) -> str:
  return dumps(pubs, ensure_ascii=False)


if __name__ == "__main__":
  pids = read_pids()
  query = build_query(pids)
  response = run_query(query)
  pubs = process(response)
  output = serialize(pubs)
  write(output)
