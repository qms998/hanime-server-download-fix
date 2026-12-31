# hanime-server 下载修复镜像
#
# 在仓库根目录执行（注意 context 是项目根目录）：
#   podman build -f docker/Dockerfile -t hanime-server:download-fix .
#   docker build -f docker/Dockerfile -t hanime-server:download-fix .
#
# 运行（与官方镜像一致，示例为 host 网络 + 数据目录 /app/backend/data）：
#   podman run -d --name hanime-server --network host --restart always \
#     -v /mnt/sda1/hanime/data:/app/backend/data \
#     hanime-server:download-fix
FROM ghcr.io/patchourinya/hanime-server:latest

COPY scripts/patch_container.py /tmp/patch_container.py
RUN python /tmp/patch_container.py \
    && rm -f /tmp/patch_container.py /app/backend/app/services/video_service.py.bak
