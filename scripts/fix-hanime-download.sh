#!/bin/sh
# hanime-server 下载修复一键脚本（宿主机执行）
#
# 作用：把 patch_container.py 拷进容器，修补 video_service.py 后重启容器。
# 适用：直接运行官方镜像、未重建镜像的场景；docker / podman 均可。
# 说明：容器重建或镜像升级后需要重新执行一次；脚本幂等，可重复运行。
#
# 用法:
#   sh fix-hanime-download.sh [容器名] [端口]
#   CONTAINER_RUNTIME=docker sh fix-hanime-download.sh
#
# 默认：容器名 hanime-server，端口 7788

set -eu

CONTAINER="${1:-hanime-server}"
PORT="${2:-7788}"
SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
PATCHER="$SCRIPT_DIR/patch_container.py"

if [ -n "${CONTAINER_RUNTIME:-}" ]; then
  RT="$CONTAINER_RUNTIME"
elif command -v podman >/dev/null 2>&1; then
  RT="podman"
elif command -v docker >/dev/null 2>&1; then
  RT="docker"
else
  echo "[!] 未找到 podman 或 docker。可用 CONTAINER_RUNTIME=... 指定。"
  exit 1
fi

if [ ! -f "$PATCHER" ]; then
  echo "[!] 缺少 patch_container.py（应与本脚本在同一目录）: $PATCHER"
  exit 1
fi

if ! "$RT" container inspect "$CONTAINER" >/dev/null 2>&1; then
  echo "[!] 找不到容器: $CONTAINER"
  echo "    用法: sh $0 [容器名] [端口]"
  exit 1
fi

STATE=$("$RT" inspect -f '{{.State.Running}}' "$CONTAINER" 2>/dev/null || echo "")
if [ "$STATE" != "true" ]; then
  echo "[*] 容器未运行，先启动: $CONTAINER"
  "$RT" start "$CONTAINER" >/dev/null
fi

echo "[*] 复制补丁脚本到容器 ..."
"$RT" cp "$PATCHER" "$CONTAINER:/tmp/hanime_download_patch.py"

set +e
OUT=$("$RT" exec "$CONTAINER" python /tmp/hanime_download_patch.py 2>&1)
RC=$?
set -e
echo "$OUT"
if [ "$RC" -ne 0 ]; then
  echo "[!] 补丁执行失败（exit=$RC）"
  exit "$RC"
fi

case "$OUT" in
  ALREADY_PATCHED)
    echo "[=] 补丁已存在，跳过重启。"
    exit 0
    ;;
  PATCHED)
    ;;
  *)
    echo "[!] 补丁输出异常，未识别结果。"
    exit 1
    ;;
esac

echo "[*] 重启容器 ..."
"$RT" restart "$CONTAINER" >/dev/null 2>&1 || {
  echo "[!] 容器重启失败，请检查: $RT logs --tail 50 $CONTAINER"
  exit 1
}

URL="http://127.0.0.1:${PORT}/api/settings/version"
echo "[*] 等待服务就绪 $URL ..."
i=0
while [ "$i" -lt 45 ]; do
  if command -v curl >/dev/null 2>&1; then
    if curl -sf -m 3 "$URL" >/dev/null 2>&1; then
      echo "[OK] 服务已就绪: $URL"
      exit 0
    fi
  elif command -v wget >/dev/null 2>&1; then
    if wget -q -T 3 -O /dev/null "$URL" >/dev/null 2>&1; then
      echo "[OK] 服务已就绪: $URL"
      exit 0
    fi
  else
    sleep 8
    echo "[OK] 补丁已应用并重启（系统缺少 curl/wget，跳过了端口探测）"
    exit 0
  fi
  i=$((i + 1))
  sleep 2
done

echo "[!] 90 秒内端口探测超时（可能未映射到本机 ${PORT}）；补丁已应用并重启。"
echo "    请检查日志: $RT logs --tail 50 $CONTAINER"
exit 0
