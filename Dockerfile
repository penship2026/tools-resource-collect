FROM python:3.12-slim

# 时区设为东八区:generate.py 用 datetime.fromtimestamp() 按系统时区格式化发布日期,
# 容器默认 UTC 会导致日期比北京时间早 8 小时(显示成前一天)。
ENV PYTHONUNBUFFERED=1 \
    TZ=Asia/Shanghai

# 只装运行所需的最小系统依赖:
#   tzdata         让 TZ=Asia/Shanghai 生效
#   git / openssh  设置页「Git 数据同步」用(不用该功能也可保留,体积很小)
#   ca-certificates 访问 https 远端与镜像源
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        tzdata git openssh-client ca-certificates \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# 镜像不内置代码:项目目录整份 bind mount 到 /app(见 docker-compose.yml 的 `- .:/app`)。
# 这样代码、数据、sections/topics/site.yml 与 .git 都留在宿主机,容器重建不丢配置,
# 也不会出现「改一次数据就要重建镜像」。
EXPOSE 8765

HEALTHCHECK --interval=60s --timeout=5s --start-period=15s --retries=3 \
    CMD python3 -c "import urllib.request;urllib.request.urlopen('http://127.0.0.1:8765/api/health')" || exit 1

# 采集代码位于 collector/;server.py 会把项目根 /app 作为静态托管根目录。
# 注意:容器内必须监听 0.0.0.0,否则宿主端口映射打不进来,所以默认带 --lan。
# 需要外网口令模式时,用 compose 的 command 覆盖为 --public --token。
CMD ["python3", "collector/server.py", "8765", "--lan"]
