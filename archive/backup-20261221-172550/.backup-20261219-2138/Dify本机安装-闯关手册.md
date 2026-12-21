# Dify 装到自己电脑上 · 分步安装指南（不用 VPN 版）

> 为什么装本机：Dify 网页版在国外，没 VPN 打不开。装到你自己电脑后，浏览器打开 `http://localhost` 就能用，数据也全在自己电脑里。
> 你的机器：Windows 10（19045），64 位，够用。

## 动手前先说清楚

- 这条路过 **4 关**，全过了才能看到 Dify 的界面。
- 最容易卡的是第 3、4 关（没 VPN 下载镜像）。我给了国内加速的办法。
- 要是哪一关实在过不去，别硬扛：把屏幕上的报错发我，或者跟我说"换扣子"——我 5 分钟给你换一份国内 10 分钟就能开用的教程。
- **安全提醒**：只从我这里给的地址下载，别去百度搜"docker 破解版/绿色版"。

---

## 先花 2 分钟：查 3 件事

| 查什么 | 怎么看 | 要什么结果 |
|---|---|---|
| 内存 | Ctrl+Shift+Esc → 性能 → 内存 | ≥ 8 GB（4GB 会卡死） |
| 硬盘 | 此电脑 → C 盘/D 盘 | 至少空 30 GB |
| CPU 虚拟化 | 任务管理器 → 性能 → CPU → 右下角"虚拟化" | 显示"已启用" |

**如果"虚拟化：已禁用"**：重启电脑，开机时连按 F2 / Del / F10 进 BIOS → 找 Advanced 或 CPU Configuration → 把 Intel Virtualization Technology（或 AMD SVM）改成 Enabled → 保存重启。

---

## 第 1 关：装 WSL2（约 10 分钟 + 重启）

1. 按 Win 键，输入 `PowerShell`，在"Windows PowerShell"上**右键 → 以管理员身份运行**
2. 粘贴这一行，回车：

```powershell
wsl --install
```

3. 等它自己下载（几分钟）。完事会提示重启 → **重启电脑**
4. 重启后，再开一个 PowerShell（普通权限就行），验证：

```powershell
wsl --status
```

✅ 成功：里面能看到「默认版本：2」
❌ 卡住了：
- 提示"请启用虚拟机平台"或"WSL 未启用" → 管理员 PowerShell 跑这行，然后重启：
  ```powershell
  dism /online /enable-feature /featurename:VirtualMachinePlatform /all /norestart
  ```
- 下载卡住不动 → 管理员 PowerShell 跑：`wsl --update --web-download`
- 提示"虚拟化未开启" → 回上面"查 3 件事"第三条

---

## 第 2 关：装 Docker Desktop（约 15 分钟 + 重启）

1. 打开浏览器，地址栏直接粘这个官方下载地址回车（不用进官网找）：

```
https://desktop.docker.com/win/main/amd64/Docker%20Desktop%20Installer.exe
```

下载约 500MB，慢就挂着等，别中断。

2. 双击下载好的安装包 → 勾选 **「Use WSL 2 instead of Hyper-V」**（默认已勾）→ 点 OK → 等装完 → 按提示**重启电脑**

3. 重启后从开始菜单打开 **Docker Desktop**
   - 弹出服务协议 → 点 **Accept**
   - 让你登录 → 点 **Continue without signing in**（跳过）
   - 等左下角小鲸鱼图标不转了、变绿

4. 验证：开 PowerShell，逐行跑：

```powershell
docker --version
docker compose version
```

✅ 成功：两行都有版本号，且 Compose 版本 ≥ 2.35

❌ 卡住了：
- 报 WSL2 相关 → 回第 1 关
- 鲸鱼图标一直红/一直转 → 设置（齿轮）→ General → 勾 "Use the WSL2 based engine" → Apply & restart

---

## 第 3 关：给 Docker 配国内加速（没 VPN 必做，约 10 分钟）

不配这一步，下一步拉镜像会一直超时失败。

### 方案 A（推荐，稳定）：阿里云免费专属加速地址

1. 浏览器打开 `https://cr.console.aliyun.com` → 用淘宝/支付宝账号登录 → 开通"容器镜像服务"个人版（**免费**）
2. 左侧菜单找 **「镜像工具」→「镜像加速器」** → 复制那串 `https://xxxx.mirror.aliyuncs.com`
3. 回到 Docker Desktop → 右上角齿轮（Settings）→ 左侧 **Docker Engine**
4. 右边是一段大括号包起来的文字。在它里面加一行 `"registry-mirrors"`，形如：

```json
{
  "registry-mirrors": ["https://你的ID.mirror.aliyuncs.com"]
}
```

（原内容别全删，只在最外层大括号里加这一项，注意前后逗号）

5. 点右下角 **Apply & restart**，等 Docker 重启完
6. 验证：

```powershell
docker info
```

拉到最下面能看到 `Registry Mirrors: https://你的ID.mirror.aliyuncs.com` → 成功

### 方案 B（不想注册阿里云）：用公共源

把上面那段换成：

```json
{
  "registry-mirrors": ["https://docker.m.daocloud.io", "https://hub-mirror.c.163.com"]
}
```

公共源时好时坏，不稳就换方案 A。

---

## 第 4 关：下载 Dify 并启动（20–60 分钟，看网速）

1. 先看有没有 Git（PowerShell 跑 `git --version`）。没有就去 `https://git-scm.com/download/win` 下载，一路"下一步"装完，重开 PowerShell。

2. 下载 Dify 源码（先试官方，不行换国内镜像）：

```powershell
git clone --depth 1 https://github.com/langgenius/dify.git D:\dify
```

官方卡住/连不上，换这一条：

```powershell
git clone --depth 1 https://gitee.com/coollzt/dify.git D:\dify
```

3. 进目录、生成配置文件：

```powershell
cd D:\dify\docker
copy .env.example .env
```

4. **新版 Dify 要一个沙箱令牌**：用记事本打开 `D:\dify\docker\.env`，找到 `DIFY_AGENT_LOCAL_SANDBOX_AUTH_TOKEN=`，等号后面粘上这串（直接抄）：

```
9f2c4b7ad1e84c0fba6d3c9e5a17b2d4f6c8a0e1b3d5f7a9c1e2d4f6a8b0c2d5
```

保存，关掉记事本。（如果 `.env` 里没有这一项，就跳过这步。）

5. 启动（第一次会拉一堆镜像，慢）：

```powershell
docker compose up -d
```

6. **等**（20–60 分钟）。想看到进度就隔一会儿跑：

```powershell
docker compose ps
```

看到 nginx / api / web / worker 这些行都显示 `Up` 或 `healthy`，就对了。

7. 浏览器打开：

```
http://localhost/install
```

设一个邮箱 + 密码 —— 这就是你自己的管理员账号。设完进 Dify。

### 第 4 关卡住了怎么办

| 屏幕上的字样 | 原因 / 做法 |
|---|---|
| `error pulling image` / `timeout` / `i/o timeout` | 加速没生效。回第 3 关，用 `docker info` 再确认一遍 |
| `port 80 is in use` / 端口被占 | 记事本打开 `D:\dify\docker\.env`，把 `EXPOSE_NGINX_PORT=80` 改成 `8080`，保存，再跑 `docker compose up -d`。以后地址变 `http://localhost:8080/install` |
| 某个容器反复 `Restarting` | 截图发我，别自己乱改 |

---

## 装好之后

去 `Dify从0搭Study-手把手教程.md`，从第 1 步开始（已按本机版改好：不用注册云账号，`localhost` 直接建管理员）。

**日常开关**：每次用之前确认 Docker Desktop 开着（任务栏有小鲸鱼）——Dify 会跟着起来；电脑重启后也只要打开 Docker Desktop。想关掉：在 Docker Desktop 里停，或跑 `docker compose stop`。

**想彻底删掉**：Docker Desktop 设置里可以清数据，或把 `D:\dify` 删掉、在 Docker Desktop 里删除相关容器和镜像。

---

## 最后一根保险绳

第 3、4 关全看下载速度，没 VPN 谁都说不准。
- 卡住了 → 把屏幕上的那一行报错发我：`卡在第 X 关，报错是：……`
- 不想折腾了 → 说一声「换扣子」，我马上给一份国内直连、10 分钟能开用的教程（数据也能长期存住）
