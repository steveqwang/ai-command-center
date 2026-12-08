# usage-board · Claude 用量看板

零依赖(Python 3 标准库)小工具:读取 Claude Code 派单日志(`stream-json`)里**最新的** `rate_limit_event`,告诉你 5 小时 / 7 天窗口用了多少、何时重置、能不能继续派单。

## 解决什么问题

- **派单前不知道额度**:派了一批重活,才发现窗口快满了
- **跑一半触顶**:长任务中途被限流,产出半截、还得返工

派单前跑一次,一眼看清再决定派什么。

## 用法

```bash
# 默认读 ~/claude-tasks,终端彩色条形图
python3 tools/usage-board/usage_board.py

# 指定日志目录(或单个日志文件)
python3 tools/usage-board/usage_board.py /path/to/logs

# JSON 输出,便于接脚本
python3 tools/usage-board/usage_board.py /path/to/logs --json

# 关闭彩色 / 强制彩色(管道里)
python3 tools/usage-board/usage_board.py --no-color
python3 tools/usage-board/usage_board.py --color | less -R
```

示例输出(来自 `examples/near`,数据虚构):

```text
5 小时  ███████████████████████████░░░  91.0%  接近上限
      重置 01-15 19:00  剩余 3小时0分  (读数时间 01-14 18:40)
7 天   ██████████░░░░░░░░░░░░░░░░░░░░  35.0%  正常
      重置 01-21 10:53  剩余 5天18小时53分  (读数时间 01-14 18:40)
```

## 状态判断

| 状态 | 条件 |
|---|---|
| 正常 | 用量 ≤ 85% |
| 接近上限 | 用量 > 85% |
| 已触顶 | 用量 ≥ 100%,或接口状态为 `rejected` |
| 数据已过期 | 记录的重置时间已过,旧读数不代表当前窗口 |

## 不编造

- 路径不存在 → 退出码 `2`
- 目录里没有任何 `rate_limit_event` → 退出码 `3`,明确报错,**不做估算**
- 某窗口无记录 → 显示"无数据"
- 读数来自日志,是"最后一次观测",不是实时值;输出里带读数时间

## 与指挥部排队规则的关系

对应根 README「核心规矩 · 7. usage 感知」。可直接接入 `USAGE_GUARD_CMD` 钩子:派单前先跑本工具,按状态决定排队:

| 状态 | 建议的排队动作 |
|---|---|
| 正常 | 照常派单 |
| 接近上限 | 只派高价值任务,低优先级顺延;长任务先拆小 |
| 已触顶 | 暂停派单,等到重置时间(倒计时已给出) |

## 自测

```bash
tools/usage-board/selftest.sh
```

使用 `examples/` 下的虚构样本(正常 / 接近上限 / 已触顶 / 无数据),固定时间基准,校验百分比、状态、倒计时和错误退出码。
