# Internet Archive 公版影视（FongMi TV 适配）

文件：
- `spider.py`：Python 爬虫，只调用 Internet Archive 官方公开 API
  （advancedsearch.php 搜索、metadata 详情、download 播放、services/img 海报）。
- `config.json`：FongMi TV 配置，`sites[0].api` 指向同目录的 `./spider.py`。

## 部署与导入
1. 把 `spider.py` 和 `config.json` 放在同一目录，托管到可直链访问的位置
   （如 GitHub 仓库 raw 地址、自己的服务器、或电视本地存储）。
   两者相对位置不能变，`./spider.py` 是相对 config.json 解析的。
2. 在 FongMi TV（影视仓同类客户端）设置里填入 config.json 的地址，保存后刷新。
3. 首页会出现「Internet Archive 公版影视」站点，分类包括公版电影、黑色电影、
   默片、经典动画、科幻恐怖、喜剧；支持按片名/创作者搜索。

## 可调参数（config.json 的 ext）
- `page_size`：每页数量，默认 24。
- `strict_license`：设为 1 时只保留 licenseurl 明确为公版/CC 的条目，
  数量会明显减少；默认 0，只查公版合集并在详情页展示授权字段。

## 本地测试（电脑上）
```bash
python3 - <<'PY'
from spider import Spider
s = Spider(); s.init("{}")
print(s.searchContent("Chaplin", False, "1")["list"][:2])
PY
```
已实测：搜索 Chaplin 返回 162 条，详情可拿到 mp4 直链，
playerContent 返回 parse=0 的 archive.org 下载地址。

## 授权说明
内容来自 Internet Archive 公版合集；详情页会展示 licenseurl/rights。
个别条目权利状态以 archive.org 页面为准，商用前请逐件确认。
