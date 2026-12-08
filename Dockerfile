# syntax=docker/dockerfile:1.6
# ============================================================
# gitscout · 飞书 GitHub 雷达 Agent
# 多阶段构建：构建依赖层 + 运行时层
# ============================================================
FROM python:3.12-slim AS base

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUTF8=1 \
    PYTHONIOENCODING=utf-8 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    TZ=Asia/Shanghai

# 系统依赖（tzdata 让 APScheduler 时区生效）
RUN apt-get update && apt-get install -y --no-install-recommends \
        tzdata \
        ca-certificates \
        curl \
    && rm -rf /var/lib/apt/lists/* \
    && ln -snf /usr/share/zoneinfo/$TZ /etc/localtime \
    && echo $TZ > /etc/timezone

WORKDIR /app

# ---------- 依赖层（变化少，单独缓存）----------
COPY pyproject.toml ./
COPY src/ ./src/

# 使用清华镜像加速安装（pip install . 非 editable，生产镜像不需要 -e）
RUN pip install --index-url https://pypi.tuna.tsinghua.edu.cn/simple \
        --extra-index-url https://pypi.org/simple \
        .

# ---------- 运行时层 ----------
COPY web/ ./web/
COPY skills/ ./skills/
COPY docker/entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh

# 数据目录（挂载点）
RUN mkdir -p /app/data
VOLUME ["/app/data"]

# 非 root 用户
RUN useradd -u 1000 -m gitscout && chown -R gitscout:gitscout /app
USER gitscout

# 健康检查：仪表板 health 端点
HEALTHCHECK --interval=60s --timeout=10s --start-period=30s --retries=3 \
    CMD curl -f http://localhost:8765/health || exit 1

ENTRYPOINT ["/entrypoint.sh"]
CMD ["python", "-m", "gitscout.main"]
