# CubeBraid 文档管理中心升级说明（最新版产品画册）

## 本次升级内容

本版本以《集装箱画册 最终.pdf》作为最新产品介绍依据，并保留上一版已完成的后台业务功能。

### 品牌与视觉
- 使用用户提供的 CubeBraid 绿色品牌图标：`admin/assets/cubebraid.webp`。
- 视觉体系采用隆深画册的红色企业识别色、深石墨蓝和浅灰工作区。
- 登录页采用品牌介绍 + 产品场景图 + 独立登录面板布局。
- 产品场景图来自最新画册第 3 页的装卸场景视觉，裁切后作为登录页背景。

### 最新产品信息（按最新画册）
- 产品名称：CubeBraid 智能装卸具身机器人系统。
- 产品定位：面向仓储物流“最后 10 米”的智能装卸解决方案。
- 产品形态：标准版（专注装柜）与 Ultra 版（装卸一体）。
- 主要能力：自主装柜、自主卸柜、智能拆码垛、AI 智能排箱、AGV 自动路径规划、3D 视觉定位、自动扫码/称重/可追溯。
- 最大单次抓取负载：40 kg。
- 装卸 40 尺高柜：120 min。
- 系统装货成功率：99.9%。
- 单机可替代 2–3 名工人，装卸效率提升 50% 以上。

注：产品指标均沿用最新画册的表述，未对适用工况或测试条件作额外推断。

## 文件改动范围

1. `admin/index.html`
   - 重构品牌登录区和后台产品概览区。
   - 保留原有登录、文件管理、草稿、上传、预览、发布、Git、用户管理等前端业务调用。
2. `admin/manage.py`
   - 新增只读静态资源路由：`/admin/assets/<path:p>`。
   - 用于读取品牌图标和产品场景图。
3. `admin/assets/cubebraid.webp`
   - 用户提供的 CubeBraid 品牌图标。
4. `admin/assets/product-hero.webp`
   - 从最新产品画册第 3 页场景图裁切生成的登录页背景图。

没有修改 FRP、Nginx、1726/2726 端口、后台数据库结构、用户权限模型和同步服务配置。

## Ubuntu 更新教程

建议先在 Ubuntu 项目目录内备份，再覆盖本版本对应的三个文件/目录。

假设项目目录为 `~/cubebraid_documentation`，将 ZIP 上传到 Ubuntu 后执行：

```bash
cd /tmp
unzip cubebraid_documentation-latest-product-ui.zip

cd ~/cubebraid_documentation

# 备份旧页面与后端入口
STAMP=$(date +%Y%m%d_%H%M%S)
cp -a admin/index.html "admin/index.html.bak.$STAMP"
cp -a admin/manage.py "admin/manage.py.bak.$STAMP"
if [ -d admin/assets ]; then
  cp -a admin/assets "admin/assets.bak.$STAMP"
fi

# 更新前端页面、静态资源路由及品牌资源
cp /tmp/cubebraid_documentation-main/admin/index.html admin/index.html
cp /tmp/cubebraid_documentation-main/admin/manage.py admin/manage.py
mkdir -p admin/assets
cp /tmp/cubebraid_documentation-main/admin/assets/cubebraid.webp admin/assets/
cp /tmp/cubebraid_documentation-main/admin/assets/product-hero.webp admin/assets/

# 权限
chmod 644 admin/index.html admin/manage.py admin/assets/*.webp

# Python 语法检查
python3 -m py_compile admin/manage.py

# 重启后台服务
sudo systemctl restart cubebraiddoc-admin.service
sudo systemctl status cubebraiddoc-admin.service --no-pager
```

如果解压后的目录名不同，请先执行 `ls /tmp` 确认实际目录，再替换上述路径。不要删除原项目目录，也不要覆盖后台数据库或环境变量文件。

## 更新验收

在 Ubuntu 本机检查：

```bash
curl -I http://127.0.0.1:1726/admin/
curl -I http://127.0.0.1:1726/admin/assets/cubebraid.webp
curl -I http://127.0.0.1:1726/admin/assets/product-hero.webp
```

预期均返回 `200 OK`。

浏览器检查：
1. 打开 `https://docs.xyzrpy.com/admin/`。
2. 使用 `Ctrl + F5` 强制刷新。
3. 确认登录页显示 CubeBraid 绿色图标、最新产品介绍和场景图。
4. 登录后确认文档树、编辑器、草稿、预览、发布、Git 同步和用户管理仍可使用。

如静态资源返回 404，检查 `admin/manage.py` 中是否包含 `/admin/assets/<path:p>` 路由，以及 `admin/assets/` 目录是否正确上传。

## 回滚

将备份文件恢复即可：

```bash
cp -a admin/index.html.bak.时间戳 admin/index.html
cp -a admin/manage.py.bak.时间戳 admin/manage.py
sudo systemctl restart cubebraiddoc-admin.service
```

如果需要回滚品牌图片目录，将对应的 `admin/assets.bak.时间戳` 恢复为 `admin/assets`。

## 维护说明

本次只做品牌展示和静态资源路由升级。若未来产品画册更新，只需同步更新登录页中的产品文案、指标和场景图；后台 API 与文档发布流程不应因产品宣传资料变化而改动。
