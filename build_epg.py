#!/usr/bin/env python3
"""Build a TvJapan-compatible XMLTV file from the skinred78 EPG."""

from __future__ import annotations

import argparse
import re
import tempfile
import unicodedata
import urllib.request
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path


TVJAPAN_M3U = "https://raw.githubusercontent.com/TvJapan/iptv-jp/refs/heads/main/jp_relay.m3u"
REFERENCE_M3U = "https://skinred78.github.io/jp-iptv-epg/jp-playlist.m3u"
REFERENCE_EPG = "https://skinred78.github.io/jp-iptv-epg/jp-epg-merged.xml"

# Equivalent channel names used by the two upstream playlists.
ALIASES = {
    "Tokyo MX2": "TOKYO MX2 (HD 720p)",
    "GAORA": "Gaora Sports",
    "Space Shower TV": "Space Shower TV (HD)",
    "Kids Station": "Kids Staton",
    "NTV G+": "Nittele G+",
    "NTV Plus": "Nittele Plus",
    "Family Gekijo": "Family Gekijyo",
    "Music On!": "Music ON TV",
    "Action Channel": "Action Channel (AXN)",
    "Music Japan": "Music Japan TV",
    "Sky Stage": "Takarazuka Sky Stage",
    "National Geographic": "National Geographic Japan",
    "Discovery": "Discovery Channel",
    "History Channel": "History",
}


def download(url: str, destination: Path) -> None:
    request = urllib.request.Request(url, headers={"User-Agent": "tvjapan-aptv-epg/1.0"})
    with urllib.request.urlopen(request, timeout=120) as response:
        destination.write_bytes(response.read())


def normalize_name(value: str) -> str:
    value = unicodedata.normalize("NFKC", value).lower().replace("&", "and")
    return re.sub(r"[^a-z0-9\u3040-\u30ff\u3400-\u9fff]+", "", value)


def parse_attrs(extinf: str) -> dict[str, str]:
    return dict(re.findall(r'([\w-]+)="([^"]*)"', extinf))


def parse_m3u(path: Path) -> list[dict[str, str]]:
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    entries: list[dict[str, str]] = []
    for index, line in enumerate(lines):
        if not line.startswith("#EXTINF:"):
            continue
        attrs = parse_attrs(line)
        name = line.split(",", 1)[1].strip() if "," in line else ""
        url_index = index + 1
        while url_index < len(lines) and (
            not lines[url_index].strip() or lines[url_index].startswith("#")
        ):
            url_index += 1
        url = lines[url_index].strip() if url_index < len(lines) else ""
        entries.append(
            {
                "name": name,
                "id": attrs.get("tvg-id", ""),
                "group": attrs.get("group-title", ""),
                "url": url,
            }
        )
    return entries


def epg_inventory(path: Path) -> tuple[set[str], Counter[str]]:
    channel_ids: set[str] = set()
    programme_counts: Counter[str] = Counter()
    for _, element in ET.iterparse(path, events=("start",)):
        if element.tag == "channel":
            channel_ids.add(element.attrib.get("id", ""))
        elif element.tag == "programme":
            programme_counts[element.attrib.get("channel", "")] += 1
    return channel_ids, programme_counts


def build_mapping(
    original: list[dict[str, str]],
    reference: list[dict[str, str]],
    epg_ids: set[str],
    programme_counts: Counter[str],
) -> tuple[dict[str, str], list[str]]:
    by_name = {normalize_name(entry["name"]): entry for entry in reference}
    by_exact_name = {entry["name"]: entry for entry in reference}
    by_url: dict[str, list[dict[str, str]]] = {}
    for entry in reference:
        by_url.setdefault(entry["url"], []).append(entry)

    mapping: dict[str, str] = {}
    unmatched: list[str] = []
    for entry in original:
        original_id = entry["id"]
        if not original_id:
            continue

        chosen: dict[str, str] | None = None
        url_matches = [
            candidate
            for candidate in by_url.get(entry["url"], [])
            if candidate["id"] in epg_ids and programme_counts[candidate["id"]] > 0
        ]
        if len(url_matches) == 1:
            chosen = url_matches[0]
        else:
            exact = by_name.get(normalize_name(entry["name"]))
            if exact and exact["id"] in epg_ids and programme_counts[exact["id"]] > 0:
                chosen = exact
            elif entry["name"] in ALIASES:
                alias = by_exact_name.get(ALIASES[entry["name"]])
                if alias and alias["id"] in epg_ids and programme_counts[alias["id"]] > 0:
                    chosen = alias

        if chosen is None:
            unmatched.append(entry["name"])
            continue

        reference_id = chosen["id"]
        previous = mapping.get(reference_id)
        if previous and previous != original_id:
            raise RuntimeError(
                f"Multiple TvJapan IDs map to {reference_id}: {previous}, {original_id}"
            )
        mapping[reference_id] = original_id

    return mapping, unmatched


def filter_epg(source: Path, destination: Path, mapping: dict[str, str]) -> tuple[int, int]:
    source_root = ET.parse(source).getroot()
    output_root = ET.Element(source_root.tag, source_root.attrib)
    channel_count = 0
    programme_count = 0

    for element in source_root:
        if element.tag == "channel":
            source_id = element.attrib.get("id", "")
            if source_id not in mapping:
                continue
            element.set("id", mapping[source_id])
            output_root.append(element)
            channel_count += 1
        elif element.tag == "programme":
            source_id = element.attrib.get("channel", "")
            if source_id not in mapping:
                continue
            element.set("channel", mapping[source_id])
            output_root.append(element)
            programme_count += 1

    destination.parent.mkdir(parents=True, exist_ok=True)
    ET.ElementTree(output_root).write(
        destination, encoding="utf-8", xml_declaration=True, short_empty_elements=True
    )
    return channel_count, programme_count


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=Path("public/epg.xml"))
    parser.add_argument("--tvjapan", type=Path)
    parser.add_argument("--reference-m3u", type=Path)
    parser.add_argument("--reference-epg", type=Path)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    with tempfile.TemporaryDirectory() as temp_dir:
        temp = Path(temp_dir)
        original_path = args.tvjapan or temp / "jp_relay.m3u"
        reference_m3u_path = args.reference_m3u or temp / "jp-playlist.m3u"
        reference_epg_path = args.reference_epg or temp / "jp-epg-merged.xml"

        if args.tvjapan is None:
            download(TVJAPAN_M3U, original_path)
        if args.reference_m3u is None:
            download(REFERENCE_M3U, reference_m3u_path)
        if args.reference_epg is None:
            download(REFERENCE_EPG, reference_epg_path)

        original = parse_m3u(original_path)
        reference = parse_m3u(reference_m3u_path)
        epg_ids, programme_counts = epg_inventory(reference_epg_path)
        mapping, unmatched = build_mapping(original, reference, epg_ids, programme_counts)
        channels, programmes = filter_epg(reference_epg_path, args.output, mapping)

    if channels != len(mapping):
        raise RuntimeError(f"Expected {len(mapping)} channels, wrote {channels}")
    if programmes <= 0:
        raise RuntimeError("No programme data was written")
    print(
        f"Generated {args.output}: {channels} channels, {programmes} programmes; "
        f"unmatched: {', '.join(unmatched) if unmatched else 'none'}"
    )


if __name__ == "__main__":
    main()
