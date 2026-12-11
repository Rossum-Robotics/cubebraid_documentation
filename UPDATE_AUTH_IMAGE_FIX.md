# CubeBraid Documentation 前端图片与登录权限修复说明

## 本次修复

1. 将品牌 Logo 和产品主视觉图以内嵌 WebP data URI 方式放入管理页面，避免 `/admin/assets/...` 静态资源路由、Nginx 路径或浏览器缓存导致图片破损。
2. 修复登录页与管理工作台同时显示的问题：统一使用 `hidden` 状态，并增加 `[hidden]{display:none!important}`，确保 CSS 布局规则不会覆盖隐藏状态。
3. 页面加载时先显示登录界面；只有 `/api/status` 验证当前会话有效后才显示工作台。
4. 登录失败时保留登录界面并显示错误；未登录或会话失效时自动回到登录界面。
5. 加强 Flask 全局请求守卫：除登录 API 外，所有 `/api/` 数据接口均需有效会话；所有 POST/PUT/PATCH/DELETE 请求均需登录和 CSRF 校验；编辑权限限制为 admin/editor。
6. 管理页面增加 no-store 响应头，避免浏览器继续使用旧版混合界面缓存。

## 更新前备份

```bash
cd ~/cubebraid_documentation
STAMP=$(date +%Y%m%d_%H%M%S)
cp -a admin/index.html admin/index.html.bak.$STAMP
cp -a admin/manage.py admin/manage.py.bak.$STAMP
```

## 更新文件

将本压缩包解压至 `/tmp` 后执行：

```bash
cd ~/cubebraid_documentation
cp /tmp/cubebraid_documentation-main/admin/index.html admin/index.html
cp /tmp/cubebraid_documentation-main/admin/manage.py admin/manage.py
```

无需替换数据库、用户配置、Git 仓库、FRP 配置或 VPS Nginx。

## 检查与重启

```bash
python3 -m py_compile admin/manage.py
sudo systemctl restart cubebraiddoc-admin.service
sudo systemctl status cubebraiddoc-admin.service --no-pager
curl -I http://127.0.0.1:1726/admin/
```

浏览器访问 `https://docs.xyzrpy.com/admin/`，使用 Ctrl+Shift+R 强制刷新。

## 权限验收

未登录状态下，以下请求应返回 HTTP 401：

```bash
curl -i http://127.0.0.1:1726/api/status
curl -i 'http://127.0.0.1:1726/api/file?path=source/index.rst'
```

未登录状态下，即使直接构造 POST 请求也应返回 HTTP 401：

```bash
curl -i -X POST http://127.0.0.1:1726/api/draft \
  -H 'Content-Type: application/json' \
  -d '{"path":"source/test.rst","text":"unauthorized"}'
```

登录成功后才可进入工作台。登出或会话失效后，页面应自动隐藏工作台并返回登录界面。
