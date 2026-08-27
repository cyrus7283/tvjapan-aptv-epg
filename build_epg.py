#!/usr/bin/env python3
"""Build a current TvJapan-compatible XMLTV file for APTV."""

from __future__ import annotations

import argparse
import copy
import re
import tempfile
import urllib.request
import xml.etree.ElementTree as ET
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path


TVJAPAN_M3U = "https://raw.githubusercontent.com/TvJapan/iptv-jp/refs/heads/main/jp_relay.m3u"
KARENDA_EPG = "https://raw.githubusercontent.com/karenda-jp/etc/refs/heads/main/guides.xml"
ANIMENOSEKAI_EPG = "https://animenosekai.github.io/japanterebi-xmltv/guide.xml"

# TvJapan tvg-id -> (current EPG source, source channel id).
# KNTV is deliberately omitted because neither current source has a reliable match.
CHANNEL_MAP = {
    "joakdtv.jp": ("karenda", "NHK東京・総合_jp"),
    "joabdtv.jp": ("karenda", "NHK東京・教育_jp"),
    "joaxdtv.jp": ("karenda", "日本テレビ_jp"),
    "joexdtv.jp": ("karenda", "テレビ朝日_jp"),
    "jorxdtv.jp": ("karenda", "TBS_jp"),
    "jotxdtv.jp": ("karenda", "テレ東_jp"),
    "jocxdtv.jp": ("karenda", "フジテレビ_jp"),
    "tokyomx1.jp": ("karenda", "TOKYO・MX_jp"),
    "tokyomx2.jp": ("karenda", "TOKYO・MX2_jp"),
    "nhkbs.jp": ("karenda", "NHK・BS_jp"),
    "bsnippontv.jp": ("karenda", "BS日テレ_jp"),
    "bsasahi.jp": ("karenda", "BS朝日_jp"),
    "bstbs.jp": ("karenda", "BS-TBS_jp"),
    "bstvtokyo.jp": ("karenda", "BSテレ東_jp"),
    "bsfuji.jp": ("karenda", "BSフジ_jp"),
    "bs10_jp": ("karenda", "BS10_jp"),
    "bs11.jp": ("karenda", "BS11-イレブン_jp"),
    "bs12トゥエルビ_jp": ("karenda", "BS12トゥエルビ_jp"),
    "nhkbsp4k.jp": ("anime", "NHKBSP4K.jp"),
    "wowowprime.jp": ("karenda", "WOWOWプライム_jp"),
    "wowowcinema.jp": ("karenda", "WOWOWシネマ_jp"),
    "wowowlive.jp": ("karenda", "WOWOWライブ_jp"),
    "bs10プレミアム_jp": ("karenda", "BS10プレミアム_jp"),
    "jsports1.jp": ("karenda", "J-SPORTS-1_jp"),
    "jsports2.jp": ("karenda", "J-SPORTS-2_jp"),
    "jsports3.jp": ("karenda", "J-SPORTS-3_jp"),
    "jsports4.jp": ("karenda", "J-SPORTS-4_jp"),
    "greenchannel.jp": ("karenda", "グリーンチャンネル_jp"),
    "animax.in": ("karenda", "アニマックス_jp"),
    "nihoneigasenmonchannel.jp": ("karenda", "日本映画専門チャンネル_jp"),
    "fishingvision.jp": ("karenda", "rch_46"),
    "wowowplus.jp": ("karenda", "WOWOWプラス_jp"),
    "disneychannel.jp": ("karenda", "ディズニー・チャンネル_jp"),
    "j-com-bs_jp": ("karenda", "J-COM-BS_jp"),
    "bsよしもと_jp": ("karenda", "BSよしもと_jp"),
    "skya.jp": ("karenda", "rch_49"),
    "gaorasports.jp": ("karenda", "rch_51"),
    "atx.jp": ("karenda", "アニメシアター(AT-X)_jp"),
    "spaceshowertv.jp": ("karenda", "スペースシャワーTV_jp"),
    "mtv.jp": ("karenda", "MTV_jp"),
    "mnet.jp": ("karenda", "Mnet_jp"),
    "vparadise.jp": ("karenda", "V-パラダイス_jp"),
    "thecinema.jp": ("karenda", "ザ・シネマ_jp"),
    "kayopops.jp": ("karenda", "rch_85"),
    "kidsstation.jp": ("karenda", "キッズステーション_jp"),
    "cartoonnetwork.jp": ("karenda", "カートゥーン-ネットワーク_jp"),
    "nittelegplus.jp": ("karenda", "日テレジータス_jp"),
    "nitteleplus.jp": ("karenda", "日テレプラス_jp"),
    "familygekijyo.jp": ("karenda", "ファミリー劇場_jp"),
    "mondotv.jp": ("karenda", "MONDOTV_jp"),
    "tbschannel1.jp": ("karenda", "TBSチャンネル1_jp"),
    "tbschannel2.jp": ("karenda", "TBSチャンネル2_jp"),
    "tvasahichannel1.jp": ("karenda", "テレ朝チャンネル1_jp"),
    "tvasahichannel2.jp": ("karenda", "テレ朝チャンネル2_jp"),
    "fujitvone.jp": ("karenda", "フジテレビONE_jp"),
    "fujitvtwo.jp": ("karenda", "フジテレビTWO_jp"),
    "fujitvnext.jp": ("karenda", "フジテレビNEXT_jp"),
    "channelneco.jp": ("karenda", "rch_59"),
    "dlife.jp": ("karenda", "Dlife(ディーライフ)_jp"),
    "toeichannel.jp": ("karenda", "東映チャンネル_jp"),
    "fightingtvsamurai.jp": ("karenda", "FIGHTING-TV-サムライ_jp"),
    "entermeitele.jp": ("karenda", "メ～テレNEXT_jp"),
    "sportsliveplus.jp": ("karenda", "スポーツライブ+_jp"),
    "igoshogichannel.jp": ("karenda", "rch_36"),
    "homedramachannel.jp": ("karenda", "ホームドラマチャンネル_jp"),
    "channelginga.jp": ("karenda", "チャンネル銀河_jp"),
    "tabichannel.jp": ("karenda", "旅チャンネル_jp"),
    "tetsudochannel.jp": ("karenda", "rch_30"),
    "musicontv.jp": ("karenda", "MUSIC-ON!-TV(エムオン!)_jp"),
    "musicair.jp": ("karenda", "ミュージック・エア_jp"),
    "axn.jp": ("karenda", "アクションチャンネル_jp"),
    "mysterychannel.jp": ("karenda", "ミステリーチャンネル_jp"),
    "shopchannel.jp": ("karenda", "ショップチャンネル_jp"),
    "qvc.jp": ("karenda", "rch_102"),
    "gstv.jp": ("karenda", "rch_112"),
    "jidaigekisenmonchannel.jp": ("karenda", "時代劇専門チャンネル_jp"),
    "eiseigekijo.jp": ("karenda", "衛星劇場_jp"),
    "movieplus.jp": ("karenda", "ムービープラス_jp"),
    "golfnetwork.jp": ("karenda", "rch_75"),
    "musicjapantv.jp": ("karenda", "ミュージック・ジャパンTV_jp"),
    "lalatv.jp": ("karenda", "LaLa-TV_jp"),
    "takarazukaskystage.jp": ("karenda", "タカラヅカ・スカイ・ステージ_jp"),
    "nationalgeographic.jp": ("karenda", "ナショナル-ジオグラフィック_jp"),
    "disneyjunior.jp": ("karenda", "ディズニージュニア_jp"),
    "discoverychannelsoutheastasia.sg@japan": ("karenda", "ディスカバリーチャンネル_jp"),
    "animalplanet.jp": ("karenda", "アニマルプラネット_jp"),
    "history.jp": ("karenda", "rch_43"),
    "ntvnews24.jp": ("karenda", "日テレNEWS24_jp"),
    "cnnj.jp": ("karenda", "CNNj_jp"),
    "bbcnews.uk@asiapacific": ("karenda", "BBCニュース_jp"),
    "tbsnewscs.jp": ("karenda", "TBS-NEWS_jp"),
}


def download(url: str, destination: Path) -> None:
    request = urllib.request.Request(url, headers={"User-Agent": "tvjapan-aptv-epg/2.0"})
    with urllib.request.urlopen(request, timeout=120) as response:
        destination.write_bytes(response.read())


def parse_m3u_ids(path: Path) -> set[str]:
    ids: set[str] = set()
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        if not line.startswith("#EXTINF:"):
            continue
        match = re.search(r'\btvg-id="([^"]+)"', line)
        if match:
            ids.add(match.group(1))
    return ids


def parse_xmltv_time(value: str) -> datetime:
    for pattern in ("%Y%m%d%H%M%S %z", "%Y%m%d%H%M%S%z", "%Y%m%d%H%M%S"):
        try:
            parsed = datetime.strptime(value, pattern)
            return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
        except ValueError:
            pass
    raise ValueError(f"Unsupported XMLTV time: {value}")


def build_epg(
    tvjapan_path: Path,
    karenda_path: Path,
    anime_path: Path,
    output_path: Path,
) -> tuple[int, int, int, list[str]]:
    playlist_ids = parse_m3u_ids(tvjapan_path)
    active_map = {key: value for key, value in CHANNEL_MAP.items() if key in playlist_ids}
    roots = {
        "karenda": ET.parse(karenda_path).getroot(),
        "anime": ET.parse(anime_path).getroot(),
    }
    source_to_original = {
        (source, source_id): original_id
        for original_id, (source, source_id) in active_map.items()
    }
    root = ET.Element(
        "tv",
        {
            "generator-info-name": "TvJapan APTV current EPG",
            "source-info-name": "karenda-jp + japanterebi-xmltv",
        },
    )

    source_channels: dict[tuple[str, str], ET.Element] = {}
    for source, source_root in roots.items():
        for element in source_root:
            if element.tag == "channel":
                source_channels[(source, element.attrib.get("id", ""))] = element

    missing: list[str] = []
    for original_id, (source, source_id) in active_map.items():
        element = source_channels.get((source, source_id))
        if element is None:
            missing.append(original_id)
            continue
        cloned = copy.deepcopy(element)
        cloned.set("id", original_id)
        root.append(cloned)

    programme_counts: Counter[str] = Counter()
    current_counts: Counter[str] = Counter()
    now = datetime.now(timezone.utc)
    for source, source_root in roots.items():
        for element in source_root:
            if element.tag != "programme":
                continue
            original_id = source_to_original.get((source, element.attrib.get("channel", "")))
            if not original_id or original_id in missing:
                continue
            cloned = copy.deepcopy(element)
            cloned.set("channel", original_id)
            root.append(cloned)
            programme_counts[original_id] += 1
            start = parse_xmltv_time(element.attrib.get("start", ""))
            stop = parse_xmltv_time(element.attrib.get("stop", ""))
            if start <= now < stop:
                current_counts[original_id] += 1

    no_programmes = [channel for channel in active_map if programme_counts[channel] == 0]
    no_current = [channel for channel in active_map if current_counts[channel] == 0]
    if missing or no_programmes:
        raise RuntimeError(
            f"Missing channels: {missing}; channels without programmes: {no_programmes}"
        )
    if len(no_current) > max(5, len(active_map) // 10):
        raise RuntimeError(
            f"EPG freshness check failed: {len(no_current)} channels have no current programme: "
            + ", ".join(no_current)
        )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    ET.ElementTree(root).write(
        output_path, encoding="utf-8", xml_declaration=True, short_empty_elements=True
    )
    return len(active_map), sum(programme_counts.values()), len(active_map) - len(no_current), no_current


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=Path("public/epg.xml"))
    parser.add_argument("--tvjapan", type=Path)
    parser.add_argument("--karenda", type=Path)
    parser.add_argument("--anime", type=Path)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    with tempfile.TemporaryDirectory() as temp_dir:
        temp = Path(temp_dir)
        tvjapan_path = args.tvjapan or temp / "jp_relay.m3u"
        karenda_path = args.karenda or temp / "karenda.xml"
        anime_path = args.anime or temp / "anime.xml"
        if args.tvjapan is None:
            download(TVJAPAN_M3U, tvjapan_path)
        if args.karenda is None:
            download(KARENDA_EPG, karenda_path)
        if args.anime is None:
            download(ANIMENOSEKAI_EPG, anime_path)

        channels, programmes, current, no_current = build_epg(
            tvjapan_path, karenda_path, anime_path, args.output
        )

    print(
        f"Generated {args.output}: {channels} channels, {programmes} programmes, "
        f"{current} channels current now; without current programme: "
        f"{', '.join(no_current) if no_current else 'none'}"
    )


if __name__ == "__main__":
    main()
