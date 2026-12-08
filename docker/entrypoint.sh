#!/bin/sh
# ============================================================
# gitscout 容器启动脚本
# - 校验关键环境变量（不使用 eval，安全）
# - 初始化数据目录
# - 启动主程序
# ============================================================
set -e

echo "============================================================"
echo " gitscout · 飞书 GitHub 雷达 Agent"
echo " 启动时间: $(date '+%Y-%m-%d %H:%M:%S %Z')"
echo "============================================================"

# 关键变量校验 —— 逐个检查，不使用 eval（防止命令注入）
missing=""
[ -z "$FEISHU_APP_ID" ] && missing="$missing FEISHU_APP_ID"
[ -z "$FEISHU_APP_SECRET" ] && missing="$missing FEISHU_APP_SECRET"
[ -z "$FEISHU_TARGET_CHAT_ID" ] && missing="$missing FEISHU_TARGET_CHAT_ID"

if [ -n "$missing" ]; then
    echo "ERROR: 缺少必填环境变量:$missing"
    echo "请在 .env 中填写后重启容器。"
    exit 1
fi

# 至少要有一个 provider 的 API Key
provider="${DEFAULT_PROVIDER:-deepseek}"
case "$provider" in
    deepseek)
        if [ -z "$DEEPSEEK_API_KEY" ]; then
            echo "ERROR: DEFAULT_PROVIDER=deepseek 但 DEEPSEEK_API_KEY 未设置"
            exit 1
        fi
        ;;
    volcengine)
        if [ -z "$VOLCENGINE_API_KEY" ]; then
            echo "ERROR: DEFAULT_PROVIDER=volcengine 但 VOLCENGINE_API_KEY 未设置"
            exit 1
        fi
        ;;
    *)
        echo "ERROR: 未知 DEFAULT_PROVIDER=$provider (可选: deepseek/volcengine)"
        exit 1
        ;;
esac

# 数据目录
mkdir -p /app/data

# 卷权限自检
if [ ! -w /app/data ]; then
    echo "ERROR: /app/data 不可写。请确保宿主机 data/ 目录属主为 UID 1000:"
    echo "  mkdir -p data && chown 1000:1000 data"
    exit 1
fi

echo "OK: 配置校验通过, provider=$provider"
echo "  仪表板: http://localhost:${DASHBOARD_PORT:-8765}"
echo "------------------------------------------------------------"

# 执行 CMD
exec "$@"
