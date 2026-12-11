# 上传到 GitHub 指南（含「超过 100 个文件上传不上去」的解法）

## 先搞清楚限制是什么

GitHub 网页端 **Add file → Upload files** 有两个硬限制：

1. **单次最多 100 个文件**（拖进去第 101 个就会失败）
2. **单个文件最大 100 MB**（仓库建议总量 < 1 GB）

原部署包一共 **13987 个文件**，其中 `node_modules` 11702 个、`venv` 1995 个、`.next` 124 个 —— 就算分 140 批拖也拖不完，而且这些依赖本就不该进仓库（GitHub 明确建议忽略，用包管理器重装）。

所以有两条路：**把文件数压到 100 以内**，或者**换一个不受 100 限制的上传通道**。下面按推荐度排序。

---

## ✅ 方案 A（最省事）：直接拖 `ClubMind-Web` 文件夹

这个文件夹已经把依赖、缓存、密钥、运行时产物全部剔除，只剩 **54 个源码与文档文件（共约 620 KB）**，远低于 100 的上限，而且总体积很小。

1. GitHub 新建仓库（**不要**勾选 Add a README / .gitignore，保持空仓库）
2. 进入仓库 → `Add file` → `Upload files`
3. 把 `ClubMind-Web` **里面的内容**全选拖进上传区（不要拖外层文件夹，否则会多一层目录）
4. 填 commit message → `Commit changes`

一次成功，无需任何工具。注意：网页拖拽**不理会 .gitignore**，所以能传进去的就是干净源码，这正是我们要的。文件夹里还有个隐藏的 `.git` 目录（为方案 B 准备的本地提交记录），网页拖拽时不用管它，也别把它拖进去。

---

## ⭐ 方案 B（正规做法，推荐长期用）：git 命令行 push

**git push 完全没有 100 个文件的限制**，几万个文件也能一次推上去，还能保留提交历史、以后增量更新。

本文件夹已经做过 `git init` 和首次提交，所以从**第 4 步**开始就行：

```bash
cd "D:/社团管理智能体/管理类-这团我熟——基于多智能体协作与时序记忆的多端协同高校社团智能管理平台-肖婕 数智学院/这团我熟 部署包/clubmind/ClubMind-Web"

git branch -M main
git remote add origin https://github.com/<你的用户名>/<仓库名>.git
git push -u origin main
```

如果换到别的电脑 / 想重来，完整流程：

```bash
git init
git add .                      # .gitignore 会自动排除 node_modules/venv/.env
git -c user.name="你的名字" -c user.email="你的邮箱" commit -m "init: ClubMind 网页端前后端"
git branch -M main
git remote add origin https://github.com/<你的用户名>/<仓库名>.git
git push -u origin main
```

**认证**：GitHub 早已不支持账号密码推送。第一次 push 会弹登录窗口，选浏览器授权即可；若用命令行，去 `Settings → Developer settings → Personal access tokens (classic)` 生成一个勾了 `repo` 权限的 token，**用 token 代替密码**。也可装 GitHub CLI 后先跑 `gh auth login`。

以后改了代码只需：

```bash
git add . && git commit -m "说明改了什么" && git push
```

常见报错：
- `failed to connect / timeout`：网络问题，配好代理或改天再推；`git config --global http.proxy http://127.0.0.1:7890`（按自己代理端口）。
- `remote origin already exists`：`git remote set-url origin <新地址>`。
- `rejected / non-fast-forward`：先 `git pull --rebase origin main` 再推。

---

## 方案 C：GitHub Desktop（不会命令行就用这个）

安装 [GitHub Desktop](https://desktop.github.com/) → 登录 → `File → Add local repository` 选 `ClubMind-Web` 文件夹 → `Publish repository`。图形界面，同样没有 100 文件限制，还能可视化看改动。

## 方案 D：只求「保存」→ 打成一个 zip 上传

同级目录已生成 `ClubMind-Web-源码备份.zip`（单文件，远小于 100 MB）。在网页端当**一个文件**拖进去即可，彻底绕开 100 个文件的限制。

⚠️ 缺点：GitHub 上只能看到一个压缩包，不能在线浏览代码、不能 diff、别人 clone 后还要解压。适合纯备份，不适合当代码仓库。若只是想留底，配合同步到网盘更稳妥。

## 方案 E：分批上传（兜底，不推荐）

按目录拆成每批 ≤ 99 个文件，先建空仓库再一层层传。只在完全不能用 git / 不能压缩时采用，繁琐且容易漏文件。

## 单个文件超过 100 MB 怎么办

本仓库没有这种文件（原包里 `Lagrange.OneBot.exe` 有 82 MB，但属于 QQ 机器人端，未收入）。将来若真有大文件，用 **Git LFS**（`git lfs install` → `git lfs track "*.exe"`）或分成卷，别硬传。

---

## 上传前最后核对清单

- [ ] 没有 `backend/.env`（真实 `LLM_API_KEY`）
- [ ] 没有 `miniprogram/ci/private.*.key`、`qq_bot.env`、`miniapp.env`
- [ ] 没有 `node_modules/`、`venv/`、`.next/`、`__pycache__/`
- [ ] 没有 `*.db`、`data/tts/*.wav`、`*.bak`、`*.log`
- [ ] 有 `.env.example` / `frontend.env.example` 空值模板
- [ ] 仓库设为 Public 前，再想一遍里面有没有不该公开的内容
