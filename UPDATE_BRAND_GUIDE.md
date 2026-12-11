# CubeBraid 品牌标识与产品介绍更新说明

## 本次更新

本次仅更新管理后台的品牌展示与登录页介绍，不修改后台 API、认证逻辑、文档编辑、Git 操作、数据库、Gunicorn 端口或 FRP/Nginx 配置。

### 设计调整

- 使用用户提供的 CubeBraid 绿色机器人标识，替换原先的通用几何图标。
- 品牌图标以 WebP Data URI 内嵌在 `admin/index.html` 中，不依赖额外静态文件路由。
- 顶部品牌区显示 `CubeBraid Documentation` 和“具身智能装卸机器人 · 内容管理中心”。
- 登录页介绍改为 CubeBraid 具身智能装卸机器人，并加入产品能力摘要。
- 保持原有登录表单 ID、按钮回调、编辑器控件、管理操作入口及 JavaScript 业务代码。

### 产品介绍依据

根据《隆深CubeBraid具身智能装卸机器人产品手册》：
- 第 2 页：定位为仓储物流“最后 10 米”全流程自动化解决方案；产品包括拆码垛、理料输送、装卸车模块；展示 40 kg 负载及装卸 40 尺标准柜 120 min 的指标。
- 第 3 页：介绍多种垛型、紧凑码放、高精度视觉定位、多模态抓取和自主路径规划等能力。
- 第 4 页：介绍越障能力、安全感知及人机协作。
- 第 5 页：区分 CubeBraid 与 CubeBraid Ultra 两个产品版本及其装/卸柜效率指标。

本次登录页只选取第 2 页明确展示的产品定位、模块构成和两项指标，不将不同版本的效率数据混为一谈。

## Ubuntu 更新教程

### 1. 上传并解压

将 `cubebraid_documentation-brand-refresh.zip` 上传到 Ubuntu，然后执行：

```bash
cd /tmp
unzip cubebraid_documentation-brand-refresh.zip
```

解压后目录为 `cubebraid_documentation-main/`。

### 2. 备份线上页面

进入当前实际项目目录（以下假设为 `~/cubebraid_documentation`）：

```bash
cd ~/cubebraid_documentation
cp admin/index.html admin/index.html.bak.$(date +%Y%m%d_%H%M%S)
```

### 3. 替换管理页面

```bash
cp /tmp/cubebraid_documentation-main/admin/index.html admin/index.html
chmod 644 admin/index.html
```

如果项目实际目录不同，请替换路径。不要覆盖项目数据库、`.env`、Git 仓库、用户数据或整个 `admin` 目录。

### 4. 检查并重启服务

```bash
sudo systemctl restart cubebraiddoc-admin.service
sudo systemctl status cubebraiddoc-admin.service --no-pager
```

本次没有改变监听端口或 FRP 配置。无需修改 VPS Nginx、FRPC 的 `local_port=1726` / `remote_port=2726`。

### 5. 浏览器验收

访问：

`https://docs.xyzrpy.com/admin/`

使用 `Ctrl + F5` 强制刷新。检查：
- 顶部与登录页显示新的绿色 CubeBraid 标识；
- 登录、退出功能正常；
- 登录后文件树、编辑器、保存草稿、上传、预览、发布、Git 历史、用户管理等原有功能仍可用。

### 6. 回滚

若页面异常，恢复备份：

```bash
cd ~/cubebraid_documentation
cp admin/index.html.bak.YYYYMMDD_HHMMSS admin/index.html
sudo systemctl restart cubebraiddoc-admin.service
```

将文件名替换为实际备份文件名。

## 说明

- 本次交付是管理后台品牌与登录页的前端更新，不代表已在用户服务器完成部署。
- 40 kg 与 120 min 为产品手册第 2 页展示值；实际工况和具体配置可能影响作业表现，页面未将其表述为无条件保证值。
