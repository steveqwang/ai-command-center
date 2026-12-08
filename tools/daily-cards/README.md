# daily-cards

把一份**结构化 JSON**(板块 / 条目 / 人物动态)渲染成**一组竖版 PNG**,适合手机上一口气读完的「日报图片版」。

零第三方依赖:只要 **Python 3.8+ 标准库** + 本机 **Chrome / Chromium / Edge**(headless 截图)。

## 解决什么问题

| 痛点 | 做法 |
|---|---|
| 日报邮件/网页在手机上读着累、没有节奏 | 3 张左右的竖图,浅底、一板块一个色标,2~3 屏一张 |
| 图片点不了链接,印 URL 又占版面 | 图里只放**条目编号**(`A1`、`P2`…)+ 来源名,链接留在网页版同编号锚点 |
| 单张超长图会被聊天工具/相册压缩 | **自动分页**:按实测高度装箱,每张宽 860px、高度不固定 |
| 人物动态被信息流淹没 | 人物条目同一人只显示一次名字,支持英文原话 + 中文译文 |

## 快速开始

```bash
python3 -I tools/daily-cards/daily_cards.py tools/daily-cards/examples/issue.json -o out/
# 输出 out/cards-1.png, cards-2.png, cards-3.png (860px 宽,@2x)
```

| 参数 | 说明 |
|---|---|
| `-o DIR` | 输出目录,默认当前目录 |
| `--theme FILE` | 主题 JSON,覆盖配色/字体/文案 |
| `--prefix NAME` | 输出文件名前缀,默认 `cards` |
| `--chrome PATH` | 指定浏览器;也可设环境变量 `CHROME`。默认自动探测 macOS / Linux 常见路径 |
| `--page-height N` | 自动分页时每张内容高度预算(CSS px),默认 1100 |
| `--keep-html` | 同时保留中间 HTML(调试用) |

## 输入格式

```json
{
  "banner": "示例数据 · 虚构内容",
  "date": "01-15", "weekday": "周四", "slot": "早间 07:30", "issue": "0115-1",
  "highlights": [
    {"sec": "AI", "ref": "A1", "title": "标题", "line": "一句话,**40%** 这样标出高亮数字"}
  ],
  "sections": [
    {"id": "A", "name": "AI", "color": "#2557D6", "sub": "4 条",
     "items": [
       {"id": "A1", "title": "标题", "line": "一句话", "src": "来源名", "time": "01-15 08:00", "chk": "双源"}
     ]},
    {"id": "P", "name": "人物动态", "sub": "名单 6 人,今日 4 人有动态", "empty": "今日无动态:某某",
     "items": [
       {"id": "P1", "who": "人物甲", "role": "身份", "title": "标题",
        "line": "英文原话", "cn": "中文意译", "src": "X", "time": "…", "chk": "原帖"}
     ]}
  ],
  "footer": "来源覆盖:… | 本期缺源:无"
}
```

**字段说明**

| 字段 | 必填 | 说明 |
|---|---|---|
| `sections[].name` / `items[]` | 是 | 板块名与条目列表 |
| `items[].title` | 是 | 标题 |
| `items[].id` | 否 | 编号,显示在左侧,建议「板块字母 + 序号」 |
| `items[].line` | 否 | 一句话;`**x**` 渲染为色标高亮 |
| `items[].chk` | 否 | 核查标记;命中 `labels.ok_marks`(默认「双源」「原帖」)显示绿色 ●,否则橙色 ○ |
| `items[].who` / `role` / `cn` | 否 | 人物条目:人名、身份、译文;同一人连续条目名字只显示一次 |
| `sections[].color` | 否 | 色标;缺省按主题 `palette` 轮换 |
| `sections[].card` | 否 | 手动指定落在第几张;**所有板块都写了才生效**,否则自动分页 |
| `sections[].empty` | 否 | 板块末尾的灰色说明,如「今日无动态:…」 |
| `highlights` | 否 | 精选,固定在第 1 张顶部;`sec` 用来匹配板块色标 |
| `banner` | 否 | 每张顶部横条(如「示例数据」),正式版不写即可 |
| `labels` | 否 | 文案覆盖(见下),可在数据或主题里写,数据优先 |

**自动分页**:`highlights` 永远在第 1 张;其余板块按顺序装,超出 `--page-height` 就换张。

## 主题与多语言

主题是一个 JSON,只写要改的键。键:`bg` `ink` `text` `muted` `line` `line_strong` `ok` `warn` `banner_bg` `banner_fg` `font` `palette`,以及 `labels`。

```json
{ "bg": "#0F1419", "ink": "#E6E8EB", "palette": ["#6FA0FF", "#3FC4BC"] }
```

| `labels` 键 | 默认 | 用途 |
|---|---|---|
| `highlights` / `highlights_sub` | 精选 / 今天最值得看的 {n} 条 | 精选板块标题与副标题 |
| `see` | 详见 {ref} | 精选条目的指向 |
| `translation` | 译: | 译文前缀 |
| `issue` | 期号 | 页头 |
| `legend` | ● 双源/原帖 ○ 单源 … | 页脚图例 |
| `ok_marks` | ["双源","原帖"] | 视为「已核实」的 `chk` 值 |

## 示例

`examples/` 里全部是**虚构数据**(人物用「甲乙丙丁」,公司、数字均不真实):

| 文件 | 内容 |
|---|---|
| `issue.json` | 中文完整样本:精选 + 人物 + 5 个板块,自动分页成 3 张 |
| `issue-en.json` | 英文最小样本:演示 `labels` 与 `card` 手动分组 |
| `theme-dark.json` | 深色主题 |
| `rendered/` | 实测渲染产物(上述命令的输出) |

## 与指挥部 / 日报的关系

本工具独立于指挥部的派单/守望脚本,**只吃 JSON、只吐 PNG**,不读写台账。典型用法是把它挂在日报流水线末端:

```text
采集+核查(Agent) -> issue.json -> daily_cards.py -> PNG -> 邮件/聊天/网页
```

指挥部负责「谁在什么时候生成 JSON、验收标准是什么」(见根 README 的派单约定);daily-cards 只负责把 JSON 变成图。图是**阅读视图**,事实来源仍是邮件/网页存档。

## 已知限制

- 需要本机有 Chrome 系浏览器;无浏览器的服务器需先安装 Chromium。
- 字体用系统字体栈(`-apple-system, PingFang SC, Noto Sans CJK SC …`),Linux 上请安装 CJK 字体。
- 样式使用 `color-mix()`,需要 Chrome 111+。
- 内容不做内容审核/事实核查,`chk` 只是展示你给的标记。
