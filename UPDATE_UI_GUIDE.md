# CubeBraid 管理后台 UI 升级说明

## 本次升级内容

本次仅针对管理后台前端界面进行专业化重构，保留现有 Flask API、登录认证、CSRF、草稿、文件上传、Monaco Editor、预览、发布、Git 同步、历史、版本、用户管理等业务逻辑。

### 登录界面
- 改为品牌分栏式登录页，增加 CubeBraid 品牌识别、产品说明和安全提示。
- 统一输入框、按钮、间距、字体和焦点状态。
- 支持在密码框按 Enter 登录。
- 小屏幕自动切换为单列布局。

### 管理工作台
- 深蓝品牌顶栏与文档入口。
- 左侧文档资源导航，支持原有搜索、文件选择及拖放操作。
- 主工作区分离状态信息、文件操作、编辑工具、编辑器、上传和发布操作。
- 统一按钮层级、危险操作样式、卡片、边框和留白。
- 保留原有 textarea / Monaco 双编辑器切换。
- 编辑器和预览在窄屏下自动纵向排列。

## 更新方式（推荐：原仓库内覆盖单个前端文件）

本次不需要修改 FRP、Ubuntu 1726 端口、VPS 2726 端口或 Nginx 配置，也不需要重新安装 Python 依赖。

1. 下载并解压 `cubebraid_documentation-ui-refresh.zip`。
2. 进入解压目录 `cubebraid_documentation-main/`。
3. 将其中 `admin/index.html` 复制覆盖 Ubuntu 原项目中的 `admin/index.html`。
4. 不要覆盖服务器的 `.git/`、`.docs-venv/`、`/etc/cubebraiddoc-admin.env` 或 `/var/lib/cubebraiddoc/`。
5. 检查文件权限与语法，然后重启服务。
6. 浏览器强制刷新页面。

假设 Ubuntu 原项目路径为 `/home/ubuntu/cubebraid_documentation`，上传 ZIP 至 `/tmp` 后执行：

```bash
cd /tmp
unzip cubebraid_documentation-ui-refresh.zip

cd /home/ubuntu/cubebraid_documentation

# 备份旧页面
cp admin/index.html admin/index.html.bak.$(date +%Y%m%d_%H%M%S)

# 只替换前端页面
cp /tmp/cubebraid_documentation-main/admin/index.html admin/index.html

# 确认新页面文件可读
chmod 644 admin/index.html

# 重启后台服务（建议执行，确保进程状态一致）
sudo systemctl restart cubebraiddoc-admin.service

# 检查服务与端口
sudo systemctl --no-pager --full status cubebraiddoc-admin.service
sudo ss -lntp | grep ':1726'
```

如果项目路径或服务用户不同，请替换示例中的路径；不要直接复制示例路径。

## 浏览器验收

访问 `https://docs.xyzrpy.com/admin/`，按 `Ctrl + F5` 强制刷新（或使用无痕窗口），依次检查：

- 登录页品牌区、用户名/密码输入框、登录按钮正常显示。
- 正确账号可以登录，错误账号仍由后端拒绝。
- 左侧文件列表、搜索、文件选择正常。
- 打开 RST 文件后编辑、保存草稿正常。
- Monaco 编辑器正常加载；若本机未安装 Monaco 资源，应使用原生文本编辑器。
- 文件上传、双栏预览、构建预览正常。
- 发布、同步、Git 历史、版本管理、用户管理等原有按钮仍可用。
- 手机或窄窗口下布局没有横向溢出。

VPS Nginx 和 FRP 仍沿用当前配置。由于页面通过 Flask 静态文件路由提供，通常只替换 `admin/index.html` 即可；重启服务是推荐的稳妥操作，不涉及端口变更。

## 回滚

```bash
cd /home/ubuntu/cubebraid_documentation
cp admin/index.html.bak.YYYYMMDD_HHMMSS admin/index.html
sudo systemctl restart cubebraiddoc-admin.service
```

将备份文件名替换为实际生成的文件名。

## 文件变更范围

- 修改：`admin/index.html`
- 修改：`tests/test_admin.py`（增加管理后台 UI 页面回归检查）
- 新增：`UPDATE_UI_GUIDE.md`
- 业务后端、数据库结构、服务端口、FRP、VPS Nginx 均不修改。
