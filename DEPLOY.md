# CubeBraid 文档管理后台部署指南

## 1. 安装前
Ubuntu，Python 3.11+（含 venv）、Git。使用专用非 root 服务用户，备份原仓库、网站和 systemd 配置。Ubuntu 本地不需要新增或调整 Nginx；本项目的 Gunicorn 同时提供正式文档和管理后台。原 Sphinx 文件与 GitHub Actions 保留。此 ZIP 不包含 .git：请将新增 admin/、deploy/、DEPLOY.md、tests/ 及 .gitignore 修改合并到原 Git clone，审核后提交推送；不要重新初始化远程历史。服务器需要访问 GitHub 和 Python 包源。

## 2. GitHub
以服务用户生成专用 SSH key：`ssh-keygen -t ed25519 -f ~/.ssh/cubebraid_docs`，将公钥添加到文档仓库 Settings / Deploy keys，允许写入。配置 ~/.ssh/config 指定 IdentityFile、IdentitiesOnly yes，核验 GitHub SSH 主机指纹后测试 git fetch origin。确保 origin 指向实际文档仓库而非 SDK 仓库。后台默认 main，必须允许服务身份正常推送；保护分支需要另行实现 PR 审批流程，本版本不绕过保护。

## 3. 安装
在原仓库根目录执行：

```bash
bash deploy/install.sh
sudoedit /etc/cubebraiddoc-admin.env
```
设置 DOCS_BRANCH 为实际分支；DOCS_HTTPS=1 用于 HTTPS。正式公网访问必须保持 1；VPS 负责 HTTPS 终止并通过 FRP 转发到 Ubuntu 本机 Gunicorn。

创建用户（以下通过 sudo 读取 root-only 环境，再切换回服务用户）：

```bash
sudo bash -c 'set -a; source /etc/cubebraiddoc-admin.env; set +a; exec sudo --preserve-env=DOCS_SECRET,DOCS_BRANCH,DOCS_HTTPS -u "$SUDO_USER" "$PWD/.docs-venv/bin/python" "$PWD/admin/manage.py" user admin admin'
sudo systemctl start cubebraiddoc-sync.service
sudo systemctl enable --now cubebraiddoc-admin.service cubebraiddoc-sync.timer
```
命令须在仓库根目录运行。用户角色 admin/editor/viewer，密码交互输入。仅允许可信任的内部维护人员编辑：Sphinx 扩展和 RST 并非针对不可信输入设计，本版本仅有基础指令过滤，尚无完整沙箱。建议专用低权限账号、隔离主机、限制网络和访问范围。

服务端口与现有 FRP 保持一致：Gunicorn 监听 Ubuntu 本机 `127.0.0.1:1726`，FRPC 保持 `local_ip=127.0.0.1`、`local_port=1726`、`remote_port=2726`，无需新增 FRP 映射。该 Gunicorn 应用同时处理正式文档 `/` 和管理后台 `/admin/`，以及 `/admin/vendor/`、`/api/`、`/preview/`、`/versions/`。VPS 的 `docs.xyzrpy.com` Nginx 继续将请求转发至 `127.0.0.1:2726`；将 `deploy/vps-docs-nginx-location.conf.example` 中的专用路径规则合并到 VPS 对应 HTTPS server 块，原有 `location /` 保持不变。VPS 执行 `sudo nginx -t && sudo systemctl reload nginx`。Ubuntu 本地无需 Nginx 配置。访问 `https://docs.xyzrpy.com/admin/`，正式文档访问 `/`。切换时先用 `sudo ss -lntp | grep ':1726'` 确认当前占用进程；若旧文档服务已占用 1726，先按其原有 systemd 服务名停止旧服务，再启动 `cubebraiddoc-admin.service`，避免端口冲突。FRPC 配置不变，短暂切换期间网站可能不可访问，待新服务监听 1726 后立即验收。日志：`journalctl -u cubebraiddoc-admin -u cubebraiddoc-sync`。

## 4. 使用
选择 RST 路径编辑或输入新路径，保存草稿；图片/PDF/代码通过上传。目录顺序直接编辑对应 RST 的 toctree。移动/重命名通过新建与删除组合，并手动更新引用。预览会执行完整 Sphinx 构建。管理员点击正式发布，后台 fetch、检查草稿基线、构建、commit、push、切换发布目录。远程每 60 秒检查，构建成功才切换。GitHub 不可达时保留草稿或待发布提交。Git 历史可查看，恢复历史内容目前通过 Git 外部操作后自动拉取。冲突时不覆盖远程：备份草稿文本、撤销冲突草稿、重新读取已同步版本并合并；待推送提交冲突需服务管理员手工协调，不能强推。后台暂不支持 PR、可视化冲突合并、SDK 多版本独立站点、富文本编辑、自动目录重构或在线用户管理。

## 5. 运维
持久数据 /var/lib/cubebraiddoc（SQLite、草稿、预览、发布目录、锁），定期停服务后备份该目录、仓库 Git 元数据和环境配置；私钥单独加密备份。发布目录按 commit SHA 保存，需人工定期清理非 current 的旧目录及预览。远程仓库是正式文档权威来源。后台程序升级需更新原 clone 并重启服务，远程自动同步只更新文档站点，不自动执行后台代码升级。不要将状态目录或私钥提交 Git。

## 6. 验收
先使用测试仓库验证：登录、草稿不推送、预览、发布后 GitHub commit 和本地 SHA 一致、远程修改自动构建、网络断开重试、冲突不覆盖、错误 RST 不替换正式站点。当前交付环境未安装 Flask/Sphinx，未连接真实 GitHub/Ubuntu，实际部署前必须执行上述验收。

## V2 增量功能

先备份仓库及 `/var/lib/cubebraiddoc`，将升级代码合并到现有 Git 仓库。重新运行安装脚本并重启后台服务。可选安装 Monaco：安装 npm 后执行 `bash deploy/install-editor.sh`；未安装时使用原生编辑器。双栏预览会先保存草稿并执行 Sphinx 构建，不是逐键实时渲染。格式工具生成 RST 片段，不是完整富文本编辑器。

移动支持文件拖到另一文件所在目录，或输入完整目标路径；自动修复常见 toctree、doc、图片引用，复杂引用须人工检查。历史恢复先生成草稿，再走正常发布。冲突页可选择本地、远程或手工编辑合并；已产生待推送提交的冲突仍需管理员处理。

SDK 版本从已发布历史提交构建独立静态站点 `/versions/<name>/index.html`，版本目录需备份；当前不自动同步版本清单到 GitHub。

PR 功能需安装 GitHub CLI (`gh`)，以服务用户配置独立认证及仓库访问权限。后台创建审核分支和 PR，审核及合并在 GitHub 完成；合并后定时同步正式站点，草稿需人工核对后清理。当前未强制所有发布走 PR，受保护分支应在 GitHub 配置规则。禁止向不可信人员开放后台；构建隔离仍需完善。


## 管理后台 UI 专业化界面升级

本项目管理后台采用独立前端页面 `admin/index.html`。界面升级包的覆盖、备份、重启、验收和回滚步骤见 `UPDATE_UI_GUIDE.md`。该 UI 升级不改变后端 API、数据库、Gunicorn 监听端口、FRP 映射或 VPS Nginx 配置。


## 品牌界面更新

管理后台 CubeBraid 品牌标识与登录页产品介绍的更新步骤见 [`UPDATE_BRAND_GUIDE.md`](UPDATE_BRAND_GUIDE.md)。本次仅需替换 `admin/index.html`，无需变更 FRP 或 VPS Nginx。
