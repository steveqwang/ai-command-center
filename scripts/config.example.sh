# 复制为 scripts/config.local.sh 后修改。config.local.sh 已被 .gitignore,不要提交。

# 执行模式:local(本机)或 ssh(远端)
EXECUTOR_MODE="local"

# ssh 模式才需要。用 ~/.ssh/config 里的别名,不要在这里写 IP/密码。
EXECUTOR_SSH_HOST="<your-ssh-alias>"

# 执行者命令。{PROMPT_FILE} 会被替换为派单文件路径。
EXECUTOR_CMD='claude -p "$(cat {PROMPT_FILE})"'

# 目录(相对仓库根)
TASKS_DIR="tasks"
REPORTS_DIR="reports"

# 守望参数
WATCH_INTERVAL=30          # 秒
WATCH_STALL_LIMIT=1800     # 无变化多久算停滞(秒)
WATCH_TIMEOUT=14400        # 总超时(秒)

# 通知命令(可选)。收到一个参数:消息文本。例:'osascript -e ...' 或 webhook 脚本
NOTIFY_CMD=""

# usage 守卫(可选)。返回非 0 表示额度紧张,dispatch 会警告并要求 FORCE=1。
USAGE_GUARD_CMD=""
