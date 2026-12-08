# ai-command-center

> An open template for running AI coding agents like a small team: one **dispatcher** assigns numbered tasks with acceptance criteria, one **executor** (e.g. Claude Code) does the work, and a watcher keeps everything moving.

## 这是什么

一套把「调度者 + 执行者」分工固化下来的**工作流模板**:

- **调度者**(人,或一个对话式 AI 助手):拆任务、写派单、验收、排优先级
- **执行者**(Claude Code 等编码 Agent):按派单干活,把产出写到约定位置
- **指挥部**(本仓库的约定 + 脚本):编号、台账、看板、守望,让两者不用互相盯着

它不是一个框架或服务,只是一组**文本约定 + 几个 shell 脚本**,复制进你的项目就能用。

## 解决什么痛点

| 痛点 | 表现 | 指挥部的做法 |
|---|---|---|
| 验收难、推进断 | Agent 说"做完了",没人核对;做完一件就停了等人 | 派单必须带**验收标准**;台账记录状态;完成后按规则自动推进下一件 |
| 多任务上下文切换 | 同时开 5 件事,回头忘了谁在干嘛 | **编号派单** + `PROJECTS.md` 台账 + 看板,一眼看全局 |
| 无人值守时悄悄卡住 | 任务挂了/等输入,几小时没人发现 | **30 秒守望**脚本探测产出与存活 |
| 额度烧得没数 | 重活轻活都用最强模型 | **模型分档** + **usage 感知** |

## 架构(文字版)

```
        ┌──────────────────────┐
        │  调度者 Dispatcher    │  拆任务 / 写派单 / 验收 / 排序
        └───────┬──────▲───────┘
         派单文件│      │报告文件
     (tasks/NN-*.md)   (reports/NN-*.md)
        ┌───────▼──────┴───────┐
        │  执行者 Executor      │  Claude Code(headless 或交互)
        └───────┬──────────────┘
                │ 写产出 / 改状态
        ┌───────▼──────────────┐
        │  台账 PROJECTS.md     │◄──── 看板(只读渲染台账)
        └───────▲──────────────┘
                │ 每 30s 探测
        ┌───────┴──────────────┐
        │  守望 watch-dispatch  │  产出出现 → 通知;长时间无变化 → 告警
        └──────────────────────┘
```

**关键点**:调度者与执行者只通过**文件**通信(派单、报告、台账),所以两端可以是不同机器、不同会话,甚至中途换人。

## 快速开始

```bash
git clone https://github.com/<you>/ai-command-center.git
cd ai-command-center

# 1. 配置(复制示例配置,按需修改;config.local.sh 已被 .gitignore)
cp scripts/config.example.sh scripts/config.local.sh

# 2. 建台账
cp templates/PROJECTS.md ./PROJECTS.md

# 3. 写第一张派单
cp templates/dispatch-task.md tasks/01-hello.md   # 先 mkdir -p tasks

# 4. 派单给执行者(默认本机;也可配置为 SSH 远端)
scripts/dispatch.sh tasks/01-hello.md

# 5. 另开终端守望
scripts/watch-dispatch.sh 01
```

## 核心规矩

### 1. 编号派单
每个任务有唯一编号(`01`、`02`…)。文件名、报告名、台账行、提交信息都带编号。口头说"那个任务"是禁止的。

### 2. 目标 + 验收标准
派单只写**要什么结果**和**怎么判定做完**,不写实现步骤。没有验收标准的派单视为无效,执行者应退回。见 `templates/dispatch-task.md`。

### 3. 30 秒守望
派出后由 `watch-dispatch.sh` 每 30 秒检查一次:报告文件是否出现、执行进程是否还活着、产出目录是否有变化。出现 → 通知;停滞超时 → 告警。

### 4. 看板同步
状态唯一来源是台账 `PROJECTS.md`。执行者每次状态变化(开工/阻塞/完成)都要更新对应行,看板只读渲染它。设计见 `docs/dashboard-design.md`。

### 5. 自动推进规则
- 验收**全部通过** → 台账标"完成",自动取同领域下一个最高优先级待办
- 验收**部分未过** → 标"返工",原编号追加修订,不新开编号
- **阻塞**(需要人的权限/决策/付款)→ 标"待人",停下并明确写出需要什么,不要空转
- 涉及**不可逆/对外**动作(发布、删除、付费)→ 一律先停下等确认

### 6. 模型分档
| 档位 | 适用 | 例 |
|---|---|---|
| 高 | 架构设计、疑难 bug、关键评审 | 最强模型 |
| 中 | 常规功能开发、重构 | 主力模型 |
| 低 | 格式化、搜索归纳、模板填充 | 轻量模型 |

派单里写明档位;默认中档,升档需要理由。

### 7. usage 感知
派单前看一眼剩余额度:额度紧张时只派高价值任务、低优先级顺延;长任务拆小,避免半途耗尽。脚本里提供 `USAGE_GUARD_CMD` 钩子,接入你自己的额度查询命令即可。

## 适用与不适用

**适用**
- 个人/小团队,同时推进 3~20 个并行的小到中型任务
- 任务可以用文字定义验收标准(代码、文档、数据整理、调研)
- 希望 Agent 无人值守地跑一段时间

**不适用**
- 验收标准无法落成文字的强主观任务(纯审美判断)
- 需要实时强交互的单线程深度协作(直接对话更合适)
- 高合规场景下的自动变更生产系统(本模板不提供审批与审计能力)

## 目录结构

```
templates/   派单、台账、验收清单模板
scripts/     watch-dispatch.sh、dispatch.sh、config.example.sh
docs/        dashboard-design.md、security.md
tools/       小工具(零依赖,各带 README)
```

### 工具列表

| 工具 | 作用 |
|---|---|
| [`tools/usage-board`](tools/usage-board/README.md) | 读取派单日志里最新的 `rate_limit_event`,输出 5 小时/7 天用量、重置倒计时与状态(支持 `--json`),派单前看额度 |
| [`tools/daily-cards`](tools/daily-cards/README.md) | 把结构化 JSON(板块/条目/人物动态)渲染成竖版 PNG 日报图,自动分页、主题色可配;仅需 Python 标准库 + headless Chrome |


## 路线图

- [ ] v1(当前):文本约定 + shell 脚本
- [ ] 看板静态页生成器(台账 → HTML)
- [ ] 多执行者负载分配
- [x] usage 看板(Claude,`tools/usage-board`)
- [ ] usage 查询适配器(其他工具)
- [ ] 验收自动化(清单项绑定可执行检查)

## 安全

请先读 `docs/security.md`。**不要**把令牌、IP、账号写进派单或台账。

## License

MIT
