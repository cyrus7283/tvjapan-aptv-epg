# TvJapan APTV EPG

为 TvJapan 原始订阅生成自动更新、频道 ID 兼容的 XMLTV 节目表。

## APTV 配置

- 直播源：`https://raw.githubusercontent.com/TvJapan/iptv-jp/refs/heads/main/jp_relay.m3u`
- EPG：`https://cyrus7283.github.io/tvjapan-aptv-epg/epg.xml`

GitHub Actions 每天两次获取 TvJapan 原始 M3U、skinred78 参考 M3U 和合并 EPG。生成结果只包含高置信度匹配频道，并把 XMLTV 频道 ID 改写为 TvJapan 原始 `tvg-id`；无法可靠匹配的频道不会硬猜。
