# FiServer — 功能需求与架构文档

## 项目概览

**项目名称：** FiServer  
**描述：** 以太坊（ETH）三层金融分析服务器。对外提供两个接口窗口：**FastAPI** RESTful 服务（供系统/应用调用）和 **FastMCP** 工具服务器（供 Cursor / Claude 等 AI 助手调用）。  
**技术栈：** Python 3.11+、FastAPI、FastMCP、LangGraph、LangChain、SQLAlchemy（异步）、Redis、Celery、Pydantic

---

## 整体架构

```
┌───────────────────────────────────────────────────────────┐
│                   第三层 — 对外暴露层                       │
│  ┌──────────────────────┐  ┌───────────────────────────┐  │
│  │  窗口 A：FastAPI      │  │  窗口 B：FastMCP           │  │
│  │  (REST API，供应用)   │  │  (工具服务器，供 AI 助手) │  │
│  └──────────┬───────────┘  └────────────┬──────────────┘  │
└─────────────┼────────────────────────────┼─────────────────┘
              │ 触发完整分析流               │ 直接调用单个工具
┌─────────────▼────────────────────────────▼─────────────────┐
│              第二层 — 大脑编排层（LangGraph）                │
│  ETHAnalysisGraph：LLM ↔ ToolNode（ReAct 循环）            │
│  tools.py：把 core 层函数包装成 LangChain @tool             │
└──────────────────────────┬──────────────────────────────────┘
                           │ 纯函数调用
┌──────────────────────────▼──────────────────────────────────┐
│              第一层 — 底层能力层（纯 Python 工具箱）          │
│  data/              analysis/            storage/           │
│  ├ market.py        ├ wyckoff.py         ├ db.py            │
│  ├ news.py          ├ volume.py          ├ cache.py         │
│  ├ types.py         └ patterns.py        └ models.py        │
│  └ sources/                                                  │
│    ├ base.py（抽象基类）                                     │
│    ├ registry.py（插件注册中心）                             │
│    └ cryptopanic.py（CryptoPanic 适配器）                   │
└─────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────┐
│              后台任务层（Celery + Redis）                    │
│  workers/                                                   │
│  ├ celery_app.py（Celery 应用工厂 + Beat 调度）             │
│  ├ constants.py（Redis Key 常量 + TTL）                     │
│  └ tasks/                                                   │
│    └ news.py（定时抓取 → LLM 总结 → 写 Redis + DB）        │
└─────────────────────────────────────────────────────────────┘
```

---

## 目录结构

```
FiServer/
├── pyproject.toml
├── .env.example
├── .gitignore
├── FEATURES.md
│
├── src/fiserver/
│   ├── config.py                     # pydantic-settings，读取 .env
│   │
│   ├── core/                         # 第一层：纯 Python 工具箱
│   │   ├── data/
│   │   │   ├── types.py              # NewsItem（Pydantic 模型）
│   │   │   ├── market.py             # fetch_price / fetch_volume / fetch_ohlcv
│   │   │   ├── news.py               # fetch_news()，汇聚多数据源
│   │   │   └── sources/              # 新闻源插件体系
│   │   │       ├── base.py           # 抽象基类 NewsSource
│   │   │       ├── registry.py       # @register_source 装饰器 + 注册中心
│   │   │       └── cryptopanic.py    # CryptoPanic 适配器（第一信源）
│   │   ├── analysis/
│   │   │   ├── wyckoff.py            # analyze_wyckoff → WyckoffResult
│   │   │   ├── volume.py             # analyze_volume → VolumeAnalysisResult
│   │   │   └── patterns.py           # detect_chart_patterns → [DetectedPattern]
│   │   └── storage/
│   │       ├── db.py                 # 异步 SQLAlchemy 引擎 + get_db()
│   │       ├── cache.py              # Redis CacheClient + get_cache()
│   │       └── models.py             # ORM 模型：AnalysisRecord / NewsArticle / OHLCVCache
│   │
│   ├── brain/                        # 第二层：LangGraph 编排
│   │   ├── tools.py                  # LangChain @tool 包装器（ALL_TOOLS）
│   │   └── graphs/
│   │       └── eth_analysis.py       # ETHAnalysisGraph（ReAct 循环）
│   │
│   ├── api/                          # 第三层 A：FastAPI
│   │   ├── app.py                    # FastAPI 工厂 + uvicorn 入口
│   │   ├── schemas/
│   │   │   └── analysis.py           # AnalysisRequest / AnalysisResponse
│   │   └── routes/v1/
│   │       └── analysis.py           # POST /api/v1/analysis/
│   │
│   ├── mcp/                          # 第三层 B：FastMCP
│   │   └── server.py                 # MCP 工具：get_latest_news_context 等
│   │
│   └── workers/                      # 后台任务层：Celery
│       ├── celery_app.py             # Celery 应用工厂 + Beat 调度配置
│       ├── constants.py              # Redis Key 常量 + TTL 常量
│       └── tasks/
│           └── news.py               # fetch_and_cache_eth_news 定时任务
│
└── tests/
    ├── test_core/
    └── test_brain/
```

---

## 新闻抓取流转闭环（Feature 2 详细说明）

```
[Celery Beat]
    │  每 5 分钟触发一次
    ▼
[fetch_and_cache_eth_news Task]
    │
    ├─ 1. 调用 fetch_news(currencies=["ETH"])
    │       └─ CryptoPanicSource.fetch()  （含 3 次指数退避重试）
    │
    ├─ 2. 写入数据库（NewsArticle 表，UNIQUE 约束防重复）
    │
    ├─ 3. 调用 LLM（ChatOpenAI）生成 2-3 句市场情绪总结
    │       └─ 如未配置 OpenAI Key，退回到标题拼接模式
    │
    └─ 4. 写入 Redis
            ├─ Key: fiserver:news:eth:summary   TTL: 1 小时
            └─ Key: fiserver:news:eth:articles  TTL: 1 小时

[FastMCP — get_latest_news_context()]
    └─ redis.get("fiserver:news:eth:summary")  → 直接返回字符串
```

### 如何接入新的新闻源

1. 在 `src/fiserver/core/data/sources/` 新建文件，例如 `newsapi.py`
2. 继承 `NewsSource` 并实现 `fetch()` 方法
3. 在类上添加 `@register_source("newsapi")` 装饰器
4. 在 `sources/__init__.py` 中 import 该模块（触发注册）

之后 `fetch_news()` 会自动聚合新数据源的结果，无需修改任何其他代码。

---

## 功能实现进度

| # | 功能 | 状态 |
|---|------|------|
| 0 | 项目骨架（三层架构） | ✅ 已完成 |
| 1 | 市场数据接入（Binance OHLCV） | 🔲 待实现 |
| **2** | **新闻抓取（CryptoPanic + Celery + LLM 总结）** | **✅ 已完成** |
| 3 | Wyckoff 分析逻辑 | 🔲 待实现 |
| 4 | 量能分析（OBV / VWAP / CVD） | 🔲 待实现 |
| 5 | 图表形态识别 | 🔲 待实现 |
| 6 | 历史记录 API（分页查询） | 🔲 待实现 |

---

## 环境变量说明（关键字段）

| 变量名 | 说明 | 默认值 |
|--------|------|--------|
| `CRYPTOPANIC_API_KEY` | CryptoPanic API Token | 空（需填写） |
| `CRYPTOPANIC_USE_FREE_TIER` | 是否使用免费接口 | `true` |
| `OPENAI_API_KEY` | OpenAI API Key，用于生成新闻总结 | 空（未配置时退回标题拼接） |
| `REDIS_URL` | 应用层 Redis（db 0） | `redis://localhost:6379/0` |
| `CELERY_BROKER_URL` | Celery Broker Redis（db 1） | `redis://localhost:6379/1` |
| `CELERY_RESULT_BACKEND` | Celery 结果后端 Redis（db 1） | `redis://localhost:6379/1` |
| `CELERY_NEWS_FETCH_INTERVAL` | 新闻抓取间隔（秒） | `300`（5 分钟） |

---

## 启动命令

```bash
# 安装依赖
pip install -e ".[dev]"

# 启动 FastAPI
fiserver-api

# 启动 FastMCP
fiserver-mcp

# 启动 Celery Worker（后台任务执行）
fiserver-worker

# 启动 Celery Beat（定时信号发送）
fiserver-beat
```
