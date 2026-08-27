# TvJapan APTV EPG

为 TvJapan 原始订阅生成自动更新、频道 ID 兼容的 XMLTV 节目表。

## APTV 配置

- 直播源：`https://raw.githubusercontent.com/TvJapan/iptv-jp/refs/heads/main/jp_relay.m3u`
- EPG（推荐）：`https://cyrus7283.github.io/tvjapan-aptv-epg/epg.xml.gz`
- EPG（未压缩）：`https://cyrus7283.github.io/tvjapan-aptv-epg/epg.xml`

GitHub Actions 每天两次获取以下上游数据：

- TvJapan 原始 M3U（保留其 `tvg-id`）
- karenda-jp 当前日本 EPG（主要节目数据来源）
- japanterebi-xmltv（NHK BS4K 补充来源）

生成结果只包含高置信度匹配频道，并将 XMLTV 的 `channel id` 与 `programme channel` 改写为 TvJapan 原始 `tvg-id`。无法可靠匹配的频道不会硬猜；每次发布前还会检查节目时间是否覆盖当前时段，避免再次发布过期节目表。
