# hanime-server-download-fix

非官方独立兼容补丁：修复 hanime-server 在源站改用懒加载 `data-src` 后，下载提示「未找到有效的下载链接」的问题。

- 适用版本：v4.0.2（`main` 分支 `c5acfc3`），镜像 `ghcr.io/patchourinya/hanime-server:latest`（image `6503782569b1`）
- 上游项目：<https://github.com/PatchouriNya/hanime-server>
- 本仓库只包含 diff、运维脚本和测试，不包含上游完整代码

## 问题与根因

源站 `hanime1.me` 详情页的 `<source>` 标签改为懒加载 `data-src`：

```html
<source data-src="https://vdownload.hembed.com/1786-sc-720p.mp4?secure=..." size="720" type="video/mp4">
```

后端 `backend/app/services/video_service.py` 的 `_extract_stream_urls()` 只读 `src`：

```python
source_url = source_ele.get('src', '')
```

导致 `stream_urls=[]`，`download_service.start_download()` 拿不到地址，报「未找到有效的下载链接」。
在线播放不受影响，因为 v4.0.2 前端已回退为直连源站 URL，不走后端的 `stream_urls`。

修复为兼容三种写法：`src` / `data-src` / `data-source`。

## 目录结构

```
.
├── README.md
├── LICENSE
├── patches/
│   └── video-service-data-src.patch   # 源码 unified diff
├── scripts/
│   ├── fix-hanime-download.sh         # 宿主机一键修复（docker/podman）
│   └── patch_container.py             # 容器内打补丁（幂等，自动 .bak）
├── docker/
│   └── Dockerfile                     # 基于官方镜像的已修复镜像
└── tests/
    └── test_patch_container.py        # 补丁脚本单元测试
```

## 用法一：一键修复正在运行的容器（推荐）

把 `scripts/` 下的两个文件放在同一目录（或直接用整个仓库），在宿主机执行：

```sh
sh scripts/fix-hanime-download.sh                 # 默认容器名 hanime-server，端口 7788
sh scripts/fix-hanime-download.sh 容器名
sh scripts/fix-hanime-download.sh 容器名 端口
CONTAINER_RUNTIME=docker sh scripts/fix-hanime-download.sh
```

脚本流程：复制 `patch_container.py` 进容器 → 在容器内打补丁 → 重启 → 探测 `http://127.0.0.1:端口/api/settings/version`。

- 首次执行输出 `PATCHED`
- 重复执行输出 `ALREADY_PATCHED`，不重启
- 目标行找不到时退出码非零并打印上下文，不会盲目改写

## 用法二：自建修复镜像（长期方案）

在仓库根目录执行：

```sh
podman build -f docker/Dockerfile -t hanime-server:download-fix .
podman rm -f hanime-server
podman run -d --name hanime-server --network host --restart always \
  -v /mnt/sda1/hanime/data:/app/backend/data \
  hanime-server:download-fix
```

docker 同理，把 `podman` 换成 `docker`。数据目录需挂载到 `/app/backend/data`（v4 的 `DB_PATH` 和 `DOWNLOAD_PATH` 都在它下面）。

## 用法三：源码补丁

```sh
cd hanime-server
git apply ../hanime-server-download-fix/patches/video-service-data-src.patch
# 或
patch -p1 < ../hanime-server-download-fix/patches/video-service-data-src.patch
```

之后正常构建即可。

## 验证

```sh
# 补丁脚本单测
python -m unittest discover -s tests -p "test_*.py" -v
```

服务端验证：

1. `GET /api/videos/detail/1786` 的 `stream_urls` 返回 1080p / 720p / 480p 三条。
2. `POST /api/downloads/start {"video_id":"1786"}` 返回 `{"status":"success"}`。
3. 下载记录 `status=completed`，文件大小与 CDN `content-length` 一致（实测 196,428,519 字节；另一视频 27437 为 176,637,116 字节）。

## 回滚

- 容器内：`video_service.py.bak` 为打补丁前的原始文件，覆盖回去后重启容器。
- 源码：`git apply -R patches/video-service-data-src.patch`。
- 自建镜像：换回 `ghcr.io/patchourinya/hanime-server:latest` 即可。

## 注意

- 容器重建或镜像升级后，需要重新执行一键脚本，或使用自建镜像。
- 上游若已修复同类问题，优先跟随上游版本；本补丁的目标行匹配不到时会安全退出，不会覆盖新代码。
- 本补丁与上游作者无关，属社区兼容修复。脚本以 MIT 许可发布，见 `LICENSE`；上游 hanime-server 为 Apache-2.0。
