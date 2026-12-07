"""MKC-57 (feature 79, rulings D-57-2 and D-57-3): the broader corpus in the sources file.

The new sources are EEG paragraphs from gesetze-im-internet.de, one entry per paragraph page
as `enwg-14a`. BDEW guides and edi@energy documents are left out: no licence grant (the
lane file's "Source findings (MKC-57, test agent)").

Pinned here (the test agent's interfaces, open to the coordinator):
- `mkc.rag.sources.ALLOWED_HOSTS`: the hosts the corpus may be fetched from (a collection
  of host names). Every URL of the committed file is on it; the left-out BDEW hosts are not.
- An entry may state `layout: law | sections`; every entry of the committed file states it.
  `CorpusSource.layout` carries it; an entry without it takes the layout of its type (a law
  `law`, anything else `sections`), so older files still load; another value is refused.
- `mkc.rag.loader.layout_for(source)` returns the source's own layout.

New names are imported inside the tests, so a missing one fails only its own tests.
"""

from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import pytest
import yaml

SOURCES = Path(__file__).resolve().parents[2] / "data" / "corpus_sources.yaml"
EEG_BASE = "https://www.gesetze-im-internet.de/eeg_2014/"

# The chosen EEG paragraphs: id -> (paragraph as cited, page). `eeg-3` is left out
# (ruling D-57-12): see `test_eeg_3_is_left_out_because_its_terms_are_quoted`.
EEG = {
    "eeg-9": ("§ 9", "__9.html"),
    "eeg-10a": ("§ 10a", "__10a.html"),
    "eeg-21": ("§ 21", "__21.html"),
    "eeg-21b": ("§ 21b", "__21b.html"),
    "eeg-24": ("§ 24", "__24.html"),
    "eeg-48": ("§ 48", "__48.html"),
}

# The sources on `main` before MKC-57, field by field: they stay as they are.
EXISTING: dict[str, dict[str, str]] = {
    "enwg-14a": {
        "title": "Energiewirtschaftsgesetz (EnWG), § 14a Netzorientierte Steuerung von "
        "steuerbaren Verbrauchseinrichtungen und steuerbaren Netzanschlüssen; "
        "Festlegungskompetenzen",
        "source_type": "law",
        "url": "https://www.gesetze-im-internet.de/enwg_2005/__14a.html",
        "version": "EnWG zuletzt geändert durch Art. 3 G v. 20.11.2026 I Nr. 355 "
        "(gelesen 27.11.2026)",
        "licence": "official",
    },
    "msbg": {
        "title": "Gesetz über den Messstellenbetrieb und die Datenkommunikation in "
        "intelligenten Energienetzen (Messstellenbetriebsgesetz, MsbG)",
        "source_type": "law",
        "url": "https://www.gesetze-im-internet.de/messbg/BJNR203410016.html",
        "version": "zuletzt geändert durch Art. 17 G v. 18.12.2025 I Nr. 347 (gelesen 27.11.2026)",
        "licence": "official",
    },
    "bk6-22-300": {
        "title": "BNetzA BK6-22-300: Festlegung zur Integration von steuerbaren "
        "Verbrauchseinrichtungen und steuerbaren Netzanschlüssen nach § 14a EnWG",
        "source_type": "bnetza_decision",
        "url": "https://www.bundesnetzagentur.de/DE/Beschlusskammern/1_GZ/BK6-GZ/2022/"
        "BK6-22-300/Beschluss/BK6-22-300_Beschluss_20231127.pdf?__blob=publicationFile&v=1",
        "version": "Beschluss vom 27.11.2023",
        "licence": "official",
    },
    "bk6-22-300-anlage-1": {
        "title": "BNetzA BK6-22-300, Anlage 1 zum Beschluss",
        "source_type": "bnetza_decision",
        "url": "https://www.bundesnetzagentur.de/DE/Beschlusskammern/1_GZ/BK6-GZ/2022/"
        "BK6-22-300/Beschluss/BK6-22-300_Beschluss_Anlage1.pdf?__blob=publicationFile&v=1",
        "version": "Anlage 1 zum Beschluss vom 27.11.2023",
        "licence": "official",
    },
    "bk8-22-010-a": {
        "title": "BNetzA BK8-22/010-A: Festlegung von Netzentgelten für steuerbare Anschlüsse "
        "und Verbrauchseinrichtungen (NSAVER) nach § 14a EnWG",
        "source_type": "bnetza_decision",
        "url": "https://www.bundesnetzagentur.de/DE/Beschlusskammern/1_GZ/BK8-GZ/2022/"
        "2022_4-Steller/BK8-22-0010/BK8-22-0010-A_Festlegung_DL_BF.html",
        "version": "Festlegung vom 23.11.2023",
        "licence": "official",
    },
    "stromnetz-berlin-messkonzepte": {
        "title": "Stromnetz Berlin: Messkonzepte",
        "source_type": "operator_text",
        "url": "https://www.stromnetz.berlin/files/globalassets/dokumente/anschluss/"
        "messkonzepte_09-2026.pdf",
        "version": "Ausgabe September 2026",
        "licence": "restricted",
    },
}
EXPECTED_LAYOUT = {"law": "law", "bnetza_decision": "sections", "operator_text": "sections"}
LEFT_OUT_HOSTS = {"bdew.de", "www.bdew.de", "bdew-mako.de", "www.bdew-mako.de"}

GOOD = """\
sources:
  - id: musterg
    title: Mustergesetz
    source_type: law
    url: https://example.org/musterg
    version: "2026"
    licence: official
"""


def _entries() -> dict[str, dict[str, Any]]:
    data = yaml.safe_load(SOURCES.read_text(encoding="utf-8"))
    return {str(e["id"]): e for e in data["sources"]}


def _write(tmp_path: Path, body: str) -> Path:
    path = tmp_path / "sources.yaml"
    path.write_text(body, encoding="utf-8")
    return path


# --- the committed sources file ------------------------------------------------------------


@pytest.mark.parametrize("source_id", sorted(EEG))
def test_each_eeg_paragraph_is_an_official_law_source(source_id: str) -> None:
    entries = _entries()
    assert source_id in entries, f"{source_id} missing from {SOURCES.name}"
    entry = entries[source_id]
    paragraph, page = EEG[source_id]
    assert entry["url"] == EEG_BASE + page
    assert entry["source_type"] == "law"
    assert entry["licence"] == "official"
    assert entry["layout"] == "law"
    assert "EEG" in entry["title"] and paragraph in entry["title"], entry["title"]
    assert str(entry["version"]).strip(), source_id
    assert not {"text", "content", "body"} & set(entry), f"{source_id} carries text"


def test_load_sources_reads_the_eeg_sources_with_their_layout() -> None:
    from mkc.rag.sources import DEFAULT_SOURCES_PATH, LicenceClass, SourceType, load_sources

    by_id = {s.id: s for s in load_sources(DEFAULT_SOURCES_PATH)}
    for source_id, (_, page) in EEG.items():
        source = by_id[source_id]
        assert source.url == EEG_BASE + page
        assert source.source_type is SourceType.LAW
        assert source.licence is LicenceClass.OFFICIAL
        assert source.layout == "law"


def test_every_entry_of_the_file_states_its_layout() -> None:
    for source_id, entry in _entries().items():
        assert entry.get("layout") == EXPECTED_LAYOUT[entry["source_type"]], source_id


def test_every_url_of_the_file_is_on_the_allow_list() -> None:
    from mkc.rag.sources import ALLOWED_HOSTS

    hosts = {str(h).lower() for h in ALLOWED_HOSTS}
    assert "www.gesetze-im-internet.de" in hosts
    for source_id, entry in _entries().items():
        host = urlsplit(str(entry["url"])).hostname
        assert host is not None and host.lower() in hosts, (source_id, host)


def test_the_left_out_hosts_are_not_on_the_allow_list() -> None:
    from mkc.rag.sources import ALLOWED_HOSTS

    hosts = {str(h).lower() for h in ALLOWED_HOSTS}
    assert not hosts & LEFT_OUT_HOSTS, sorted(hosts & LEFT_OUT_HOSTS)


def test_no_source_of_a_left_out_kind_is_in_the_file() -> None:
    for source_id, entry in _entries().items():
        host = (urlsplit(str(entry["url"])).hostname or "").lower()
        assert "bdew" not in host, (source_id, host)
        assert "edi" not in source_id and "bdew" not in source_id, source_id


@pytest.mark.parametrize("source_id", sorted(EXISTING))
def test_the_sources_before_mkc_57_are_unchanged(source_id: str) -> None:
    entry = _entries()[source_id]
    assert {k: entry[k] for k in EXISTING[source_id]} == EXISTING[source_id]


def test_the_existing_sources_keep_their_chunking_layout() -> None:
    from mkc.rag.loader import layout_for
    from mkc.rag.sources import DEFAULT_SOURCES_PATH, load_sources

    by_id = {s.id: s for s in load_sources(DEFAULT_SOURCES_PATH)}
    for source_id, fields in EXISTING.items():
        assert layout_for(by_id[source_id]) == EXPECTED_LAYOUT[fields["source_type"]]


# --- the `layout` field ----------------------------------------------------------------


def test_an_entry_without_a_layout_takes_its_types_layout(tmp_path: Path) -> None:
    from mkc.rag.sources import load_sources

    (law,) = load_sources(_write(tmp_path, GOOD))
    assert law.layout == "law"
    body = GOOD.replace("source_type: law", "source_type: bnetza_decision")
    (decision,) = load_sources(_write(tmp_path, body))
    assert decision.layout == "sections"


def test_a_stated_layout_is_kept_and_used_for_chunking(tmp_path: Path) -> None:
    from mkc.rag.loader import layout_for
    from mkc.rag.sources import load_sources

    body = GOOD.replace("licence: official", "licence: official\n    layout: sections")
    (source,) = load_sources(_write(tmp_path, body))
    assert source.layout == "sections"
    assert layout_for(source) == "sections"


@pytest.mark.parametrize("value", ["pdf", "Law", "", "html"])
def test_an_unknown_layout_is_refused(tmp_path: Path, value: str) -> None:
    from mkc.rag.sources import CorpusSourceError, load_sources

    body = GOOD.replace("licence: official", f'licence: official\n    layout: "{value}"')
    with pytest.raises(CorpusSourceError):
        load_sources(_write(tmp_path, body))


# --- `eeg-3` left out (ruling D-57-12, development agent) --------------------------------


def test_eeg_3_is_left_out_because_its_terms_are_quoted() -> None:
    """EEG § 3 puts each defined term in quotation marks ("1. „Anlage“ jede Einrichtung …",
    read on the page on 07.12.2026), so decision 193's `defined_terms` finds none and the
    list would not rank behind a specific passage as MsbG § 2 does. No new rule: left out."""
    from mkc.rag.answer import defined_terms

    assert "eeg-3" not in _entries()
    quoted = (
        "§ 3 Begriffsbestimmungen\nIm Sinn dieses Gesetzes ist oder sind 1. „Anlage“ jede "
        "Einrichtung zur Erzeugung von Strom, 2. „Anlagenbetreiber“, wer die Anlage nutzt."
    )
    assert defined_terms(quoted) == []
