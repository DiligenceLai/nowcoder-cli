# nowcoder-cli

一个在终端里浏览牛客网内容的命令行工具。纯 Python、无需浏览器/桥接，直接通过非官方 REST API 读取公开与登录态内容。

> ⚠️ 本项目使用牛客网**非官方接口**，仅供个人低频率只读使用。请遵守牛客网服务条款；使用非官方接口可能导致账号风控或限制，风险自负。

## 特性

- 纯原生 CLI：Typer + Rich + Questionary
- 认证安全：仅存储最小化的 `t` Cookie 到系统钥匙串（keyring），不落盘明文
- 覆盖范围：帖子、评论、推荐流、热搜、话题、创作者、未读、用户资料
- 顺手引用：列表结果带 ID 列，`post view 3` / `post comments 3` 可直接引用上次结果的第 3 条
- 搜索精度：`--tag 面经|内推|薪资` 过滤 + 关键词连写，显著提升相关性
- 分页支持：`list`/`search` 通过 `--page` 翻页，JSON 中带 `total`/`total_pages`
- 评论只读：`post comments` 支持分页与 hot/latest 排序，兼容两种实体类型
- 双实体兼容：自动适配数字 ID 讨论帖（`/discuss/<id>`）与 32 位 UUID 动态（`/feed/main/detail/<uuid>`）
- 脚本友好：所有命令支持 `--json`，输出稳定版本化 schema
- 终端友好：Rich 表格 + Markdown 正文渲染，HTML 清洗与终端转义防御
- 本地 TTL 缓存：降低请求频率，减少触发风控的概率

## 安装

```bash
# 开发
uv venv && uv pip install -e '.[dev]'

# 用户（全局）
pipx install .
```

## 快速开始

```bash
# 免登录：热搜 / 热门
nowcoder post hot --limit 10
nowcoder post trending --limit 10 --json

# 登录：从浏览器 Cookie 导入
#   Chrome DevTools → Application → Cookies → nowcoder.com
#   复制 t 的值（建议连同 uid 一起，整行形如：t=xxx; uid=123456）
nowcoder auth login --with-cookie
nowcoder auth status

# 浏览 / 搜索 / 查看（list/search 的结果可直接拿 id 去 view）
nowcoder post list --tag 面经 --limit 15 --page 1
nowcoder post search "字节跳动AI面经" --tag 面经   # 连写关键词 + 分类过滤，相关性最佳
nowcoder post search "华为面经" --limit 10 --page 1
nowcoder post view 123456789012345678          # 数字 ID（讨论帖）
nowcoder post view 0123456789abcdef0123456789abcdef  # UUID（动态）
nowcoder post view https://www.nowcoder.com/discuss/123456789012345678
nowcoder post view 1                            # 直接看上次结果的第 1 条
nowcoder post view                              # 交互选择

# 热搜 / 热门（免登录）
nowcoder post hot --limit 10                    # 热搜是关键词
nowcoder post hot --search                      # 交互选一个热搜词直接搜索
nowcoder post trending --limit 10               # 热门帖，id 可直接 view
nowcoder post comments <id> --limit 20        # 只读评论（支持 --page/--order）
nowcoder post recommend --limit 15            # 推荐流
nowcoder post topics --limit 10               # 热议话题
nowcoder post creators --limit 10             # 创作者榜
nowcoder auth unread                          # 未读消息
nowcoder auth profile                         # 我的资料（或 auth profile <uid>）
nowcoder post view $(nowcoder post trending --limit 1 --json | jq -r '.items[0].id')

# 退出（清除凭证与缓存）
nowcoder auth logout
```

> 说明：`list` / `search` / `trending` 返回的 `id` 就是详情 id，可直接传给 `post view`；
> `hot` 返回的是**搜索关键词**而不是帖子，请用 `post hot --search` 或把它传给 `post search`。

所有命令追加 `--json` 即可获得纯净 JSON 输出（stdout 仅 JSON，日志/错误走 stderr）：

```json
{ "schema_version": 1, "count": 3, "items": [ ... ] }
```

## 命令一览

| 命令 | 说明 | 需要登录 |
|---|---|---|
| `nowcoder auth login --with-cookie` | 导入 `t` Cookie | — |
| `nowcoder auth status` | 检查登录态与当前用户 | 是 |
| `nowcoder auth logout` | 清除凭证与缓存 | — |
| `nowcoder post hot [--search]` | 热搜关键词（`--search` 交互搜索热搜词） | 否 |
| `nowcoder post trending` | 热门帖（`id` 可直接 `view`） | 否 |
| `nowcoder post list --tag 面经\|内推\|薪资` | 分类列表（`--page` 翻页） | 是 |
| `nowcoder post search <关键词>` | 搜索（`--tag` 分类过滤 / `--page` 翻页 / `--order`） | 是 |
| `nowcoder post view <id\|url>` | 帖子详情 + 正文 | 是 |
| `nowcoder post comments <id\|url>` | 帖子评论（只读，支持分页/排序） | 是 |
| `nowcoder post recommend` | 推荐流（`--page` 翻页） | 否 |
| `nowcoder post topics` | 热议话题 | 是 |
| `nowcoder post creators` | 创作者榜 | 是 |
| `nowcoder auth unread` | 未读消息汇总 | 是 |
| `nowcoder auth profile [uid]` | 用户公开资料 | 是 |

## 配置（环境变量）

| 变量 | 默认值 | 说明 |
|---|---|---|
| `NOWCODER_CLI_CACHE_TTL` | `300` | API 缓存 TTL（秒） |
| `NOWCODER_CLI_TIMEOUT` | `30` | 请求超时（秒） |
| `NOWCODER_CLI_IMPERSONATE` | `chrome124` | curl_cffi 指纹 profile |
| `NOWCODER_CLI_CONFIG_DIR` | `~/.config/nowcoder-cli` | 配置目录 |
| `NOWCODER_CLI_CACHE_DIR` | `~/.cache/nowcoder-cli` | 缓存目录 |

## 安全设计

- 只存必需的 `t` Cookie；`uid` 是公开元数据，用于 `auth status`
- Cookie 隐藏输入，永不打印；日志与 JSON 输出均不含凭证
- 系统钥匙串不可用时直接失败，不提供明文降级
- 缓存仅存只读响应，退出登录时自动清理

## 开发

```bash
python -m pytest     # 测试
python -m ruff check src tests
```
