#!/usr/bin/env bash
# 在服务器上执行（由 GitHub Actions 通过 ssh 管道传入）：
# 解包发布包 -> 保留服务器 .env -> 原子切换目录 -> docker compose 重建 -> 健康检查，失败回滚。
set -Eeuo pipefail

if [[ $# != 2 ]]; then
    echo "usage: $0 <release.tar.gz> <revision-sha>" >&2
    exit 64
fi

archive=$1
revision=$2
[[ $revision =~ ^[0-9a-f]{40}$ ]] || { echo "invalid revision: $revision" >&2; exit 64; }
[[ -f $archive && ! -L $archive ]] || { echo "archive not found: $archive" >&2; exit 66; }

root=/opt/agent-security
app=$root/app
prev=$root/app.prev
mkdir -p "$root"

new=$(mktemp -d "$root/release.XXXXXX")
tar -xzf "$archive" -C "$new"
test -s "$new/frontend/dist/index.html"
test -f "$new/docker-compose.yml"
test -f "$new/.dockerignore"

# 服务器侧 .env 跨版本保留；首次部署没有则使用默认（mock）配置
if [[ -f $app/.env ]]; then
    cp -p "$app/.env" "$new/.env"
fi
if [[ ! -f $new/.env && -f $new/backend/.env.example ]]; then
    cp -p "$new/backend/.env.example" "$new/.env"
fi

# 原子切换：目录名保持 app，compose 项目名固定为 agent-security，SQLite 命名卷复用
if [[ -d $app ]]; then
    rm -rf "$prev"
    mv "$app" "$prev"
fi
mv "$new" "$app"

activated=true
finish() {
    local status=$?
    trap - EXIT
    rm -f "$archive"
    if [[ $status != 0 && $activated == true ]]; then
        echo "部署失败，回滚到上一版本。" >&2
        cd "$root"
        rm -rf "$app"
        if [[ -d $prev ]]; then
            mv "$prev" "$app"
            ( cd "$app" && docker compose up -d --build --remove-orphans ) || true
        fi
    fi
    exit "$status"
}
trap finish EXIT

cd "$app"
docker compose up -d --build --remove-orphans

ok=false
for _ in $(seq 1 30); do
    if curl -fsS --max-time 3 http://127.0.0.1:8090/api/health >/dev/null 2>&1; then
        ok=true
        break
    fi
    sleep 2
done

if [[ $ok != true ]]; then
    echo "健康检查失败（http://127.0.0.1:8090/api/health），最近日志：" >&2
    docker compose logs --tail=80 api >&2 || true
    exit 1
fi

printf '%s\n' "$revision" > "$root/.revision"
activated=false
echo "智能体安全平台已部署：$revision -> http://<server>:8090/"
