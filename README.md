# zdavid — 多交易所加密货币交易研究工具

一个面向普通用户和开发者的 Python 加密货币交易研究项目，当前提供 Bitget、Binance、OKX 与 Kraken 公开行情，Bitget/Binance 只读账户检查，以及风险限制、TradingView 模拟信号接收和 Telegram 通知。

> [!IMPORTANT]
> 本项目默认且强制运行在模拟模式，不承诺盈利，也不构成投资建议。加密货币价格波动剧烈，请勿使用生活必需资金、借款或未经验证的策略进行交易。

当前研究版本：**v1.6（PAPER_ONLY）**。OKX、Binance 是主行情与模拟撮合规则来源，Bitget、Kraken 是参考价格源。当前版本可以执行带持久化账本的模拟交易，通过 CCXT 读取公开历史 K 线，并运行一个只使用 Binance 官方公开现货数据的 24 小时纸面实验；不具备实盘准入资格。方案与边界见 [Binance 24 小时纸面试运行方案 v1.6](docs/Binance24小时纸面试运行方案-v1.6.md)。

## 项目特点

- 📈 同时读取 Bitget、Binance、OKX、Kraken 现货行情
- ⚡ 订阅 Bitget、Binance WebSocket 实时价格
- 🔐 使用本地环境变量保存 API 凭证
- 👀 只读检查账户信息、资产和 API 权限
- 🛡️ 检查手续费覆盖、单币风险和组合风险
- 🔔 接收 TradingView Webhook 模拟信号
- ✈️ 通过 Telegram 发送只出站提醒
- 🧪 提供签名、风控、Webhook 和通知测试
- 🧾 提供手续费、滑点、止损仓位控制和持久化模拟账本
- 🕯️ 通过 CCXT 读取四家交易所公开历史 K 线，供回测和模拟信号使用
- ⏱️ 支持 Binance 公开行情驱动的可恢复 24 小时纸面实验
- 🩺 记录连接成功率、数据错误、重复 K 线和模拟成交生命周期
- 🪙 实验观察 BTC、ETH、BNB、SOL、XRP，其他币种暴露上限为 5%
- 🧯 连续 5 次亏损或月回撤 10% 后冻结新开仓 7 天
- ⛔ 默认不会自动提交订单、划转资金或提现

## 工作流程

```text
Bitget、Binance、OKX、Kraken 行情 / TradingView 信号
              │
              ▼
        输入验证与风险检查
              │
              ▼
        模拟记录与 Telegram 提醒
              │
              ▼
          等待人工审查
```

项目包含一个需要调用方显式传入确认参数的 Bitget 现货下单方法，但主程序、Webhook、24 小时实验和后台流程均不会调用它。它不是无人值守的自动交易机器人。

## 快速开始

### 1. 获取代码

```bash
git clone https://github.com/kensenoo/zdavid.git
cd zdavid
```

### 2. 创建独立环境并验证

```bash
bash scripts/bootstrap.sh
```

该脚本会在缺少时创建项目内的 `.venv`，按依赖清单安装运行和测试工具，然后自动运行测试。任务中发现新的可信项目依赖时，应将其写入依赖清单，不得只在本机临时安装或跳过验证。

Windows PowerShell 用户可手动执行：

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

### 3. 创建本地配置

```bash
cp .env.example .env
```

`.env` 已被 Git 忽略。不要把 API Key、Secret、Passphrase、Telegram Token 或 Webhook Secret 提交到仓库、聊天、截图和日志中。

### 4. 运行

```bash
python -m bot.main
```

默认配置读取四家交易所的公开行情并输出风险检查结果，不需要交易所 API Key。某个交易所暂时不可达时，其他数据源仍会继续运行。

输出中的 `role=primary` 表示 OKX、Binance，`role=reference` 表示 Bitget、Kraken。主场所不可用时只报告故障，不会自动把参考交易所升级为真实执行场所。

### 5. 执行一笔模拟交易

查看模拟账户：

```bash
python -m bot.paper_cli status
```

以 50,000 USDT 参考价模拟买入 BTC，并把 49,000 设为保护止损：

```bash
python -m bot.paper_cli buy \
  --symbol BTCUSDT \
  --price 50000 \
  --stop-price 49000
```

程序根据止损距离、手续费、滑点和权益上限自动计算数量。模拟卖出全部持仓：

```bash
python -m bot.paper_cli sell --symbol BTCUSDT --price 51000
```

检查一次公开行情，并为已经触及止损价的模拟持仓执行退出：

```bash
python -m bot.paper_cli check-stops
```

`check-stops` 是一次性检查，不是常驻进程。接入定时运行前，应先完成断线恢复、行情时效和重复执行测试。

读取公开历史 K 线（不传递 API Key，也不会读取账户或提交订单）：

```bash
python -m bot.paper_cli history \
  --exchange okx \
  --symbol BTCUSDT \
  --timeframe 1h \
  --limit 200
```

历史数据是后续回测的输入，不代表策略已经通过样本外验证。

状态保存在 `.paper/account-state.json`，逐笔成交追加到 `.paper/trade-ledger.jsonl`；该目录已被 Git 忽略。

### 6. Binance 24 小时纸面实验

先用短时冒烟测试验证当前机器的公开行情连接：

```bash
python -m bot.binance_experiment run \
  --duration-seconds 60 \
  --poll-seconds 15 \
  --run-dir .paper/binance-smoke
```

正式运行 24 小时：

```bash
python -m bot.binance_experiment run \
  --duration-seconds 86400 \
  --poll-seconds 300 \
  --run-dir .paper/binance-24h
```

查看状态和生成报告：

```bash
python -m bot.binance_experiment status
python -m bot.binance_experiment report \
  --output docs/Binance-24小时纸面试运行结果.md
```

实验只使用已经收盘的 5 分钟 K 线，每根 K 线只处理一次。默认观察 `BTCUSDT,ETHUSDT,BNBUSDT,SOLUSDT,XRPUSDT`，使用成本感知的 5/20 均线趋势：连续 3 根确认、信号优势覆盖双边手续费和滑点后再留 0.1%、实时最优买卖价差不得超过模拟滑点、亏损币种冷却 100 分钟、组合名义暴露不超过 30%，并保留 2% 保护止损。它仍是探索性模拟策略，不代表长期盈利。

## 产品支持边界

| 产品 | 当前状态 | 原因 |
| --- | --- | --- |
| Binance 加密货币现货 | 纸面成交 | 官方公开行情，无需 API Key |
| Binance Stocks / ETF | 仅记录接入缺口 | 官方已有 Stocks Trading API，但本轮尚未确认可复现的无密钥行情端点 |
| Binance Square | 仅人工研究 | 官方开发者目录没有公开内容读取 API，不使用私有接口或登录 Cookie |
| 保证金、合约、期权、跟单 | 排除 | 涉及杠杆、衍生品或自动跟随风险 |
| 真实订单、划转、提现 | 禁止 | 项目保持 PAPER_ONLY |

## 上游研究参考

- [freqtrade/freqtrade](https://github.com/freqtrade/freqtrade)：借鉴可复现回测、时间顺序验证和偏差审查思路；不复制 GPL 代码。详见 [能力与维护评估](docs/Freqtrade能力维护与适用性评估-2026-07-30.md)。
- [hummingbot/hummingbot](https://github.com/hummingbot/hummingbot)：借鉴连接健康检查、断线恢复和纸面订单生命周期思路；因当前安全复核未通过，不作为依赖安装。详见 [与 Freqtrade 对比](docs/Hummingbot能力维护与Freqtrade对比-2026-07-30.md)。

两者都是研究来源，不是本仓库的子模块、打包依赖或代码副本。

## 常用配置

在本机 `.env` 中修改：

| 配置项 | 默认值 | 用途 |
| --- | --- | --- |
| `PAPER_MODE` | `true` | 强制模拟模式；主程序拒绝关闭 |
| `EXCHANGES` | `okx,binance,bitget,kraken` | 行情来源及读取优先级 |
| `PRIMARY_EXCHANGES` | `okx,binance` | 主行情与策略评估场所 |
| `SYMBOLS` | `BTCUSDT,ETHUSDT` | 关注的现货币对 |
| `TAKER_FEE_BPS` | `10` | 单边预估手续费，单位为基点 |
| `MAX_SYMBOL_RISK_PCT` | `0.05` | 单个币种风险上限 |
| `MAX_TOTAL_RISK_PCT` | `0.10` | 组合风险上限 |
| `STREAM_TICKERS` | `false` | 订阅公开实时行情 |
| `TEST_PRIVATE_API` | `false` | 测试私有 REST 签名和账户权限 |
| `STREAM_ACCOUNT` | `false` | 订阅账户资产变化 |
| `BINANCE_TEST_PRIVATE_API` | `false` | 测试 Binance 只读账户接口 |
| `BINANCE_STREAM_TICKERS` | `false` | 订阅 Binance 公开实时行情 |
| `RUN_TRADINGVIEW_WEBHOOK` | `false` | 启动模拟信号 Webhook |
| `PAPER_EXECUTION_ENABLED` | `false` | 将合格 Webhook 信号写入模拟撮合账本 |
| `PAPER_EXECUTION_EXCHANGE` | `okx` | 模拟撮合的规则与行情来源：`okx` 或 `binance` |
| `PAPER_INITIAL_CASH_USDT` | `10000` | 首次创建模拟账户时的现金 |
| `PAPER_SLIPPAGE_BPS` | `5` | 单边模拟滑点，单位为基点 |
| `PAPER_MAX_TOTAL_EXPOSURE_PCT` | `0.30` | 全部模拟持仓的组合名义暴露上限 |
| `TELEGRAM_ENABLED` | `false` | 发送 Telegram 模拟提醒 |

## 使用场景

### 公开实时行情

```dotenv
STREAM_TICKERS=true
SYMBOLS=BTCUSDT,ETHUSDT
```

公开行情不需要账户凭证。

### 只读账户连通性

将以下内容仅写入本机 `.env`：

```dotenv
TEST_PRIVATE_API=true
BITGET_API_KEY=your_key
BITGET_API_SECRET=your_secret
BITGET_API_PASSPHRASE=your_passphrase
```

建议使用独立 API Key、绑定 IP 白名单并关闭提现权限。首次接入应仅授予读取权限。

Binance 使用独立的本地配置：

```dotenv
BINANCE_TEST_PRIVATE_API=true
BINANCE_API_KEY=your_key
BINANCE_API_SECRET=your_secret
```

Binance 客户端只实现账户读取，没有下单、撤单、划转或提现方法。首次创建 Key 时不要开启现货交易和提现权限。

### TradingView 模拟信号

```dotenv
RUN_TRADINGVIEW_WEBHOOK=true
TRADINGVIEW_WEBHOOK_SECRET=replace_with_a_long_random_value
```

程序在 `POST /tradingview` 接收 JSON：

```json
{
  "secret": "replace_with_a_long_random_value",
  "id": "btc-1h-001",
  "action": "buy",
  "symbol": "BTCUSDT",
  "price": "{{close}}",
  "stop_price": "63000",
  "timeframe": "1h"
}
```

默认情况下 Webhook 只验证并记录模拟信号。只有同时设置 `PAPER_EXECUTION_ENABLED=true` 时，合格信号才会进入本地模拟账本；仍不会调用真实下单接口。买入信号必须提供唯一 `id` 和 `stop_price`。若需接收 TradingView 的公网请求，请使用受保护的 HTTPS 部署，并限制请求来源和访问频率。

### Telegram 提醒

```dotenv
TELEGRAM_ENABLED=true
TELEGRAM_BOT_TOKEN=your_bot_token
TELEGRAM_CHAT_ID=your_chat_id
```

Telegram 模块只发送提醒，不读取消息、不接受交易命令。

## 测试

```bash
bash scripts/bootstrap.sh
```

`pytest` 已记录在 `requirements-dev.txt`，GitHub Actions 会在每次推送和 Pull Request 时从清单安装依赖并运行测试。测试不需要真实 API Key，也不会发起真实交易。

## 目录结构

```text
zdavid/
├── bot/
│   ├── bitget.py          # Bitget REST、WebSocket 与订单数据校验
│   ├── binance.py         # Binance 公开行情与只读账户连接
│   ├── ccxt_public.py     # 公开 OHLCV 历史数据（无账户、无下单）
│   ├── okx.py             # OKX 公开现货行情
│   ├── kraken.py          # Kraken 公开现货行情
│   ├── main.py            # 程序入口
│   ├── market_rules.py    # OKX/Binance 当前现货规则
│   ├── paper.py           # 模拟撮合、持仓、账本与熔断
│   ├── paper_cli.py       # 手动模拟交易入口
│   ├── binance_experiment.py # Binance 24 小时纸面实验与报告
│   ├── paper_engine.py    # TradingView 到模拟成交
│   ├── risk.py            # 手续费与风险限制
│   ├── strategy.py        # 仅使用已收盘 K 线的确定性趋势规则
│   ├── telegram.py        # 只出站 Telegram 通知
│   └── tradingview.py     # 模拟信号 Webhook
├── docs/
│   └── 加密货币交易技能-对话导入.md
├── tests/
├── .github/workflows/ci.yml
├── .env.example
├── AGENTS.md
├── requirements-dev.txt
├── requirements.txt
├── scripts/bootstrap.sh
└── README.md
```

## 安全原则

- 不承诺收益、胜率或固定回报。
- 默认只研究和模拟，不自动执行真实交易。
- 不在仓库中保存任何账户凭证。
- API Key 必须关闭提现权限，并优先使用只读权限和 IP 白名单。
- 在手续费、滑点和样本外回测未经验证前，不将策略用于实盘。
- 任何真实交易都必须由用户在操作时明确确认。

详细研究架构与第三方 Skill 审查记录见 [加密货币交易技能：对话导入](docs/加密货币交易技能-对话导入.md)。

## 开发路线

- [x] Bitget 公开行情读取
- [x] Binance 公开行情与只读账户连接
- [x] OKX、Kraken 公开行情连接
- [x] OKX、Binance 主场所优先级
- [x] 私有 REST 签名与只读账户检查
- [x] 公开行情和账户 WebSocket
- [x] 基础风险限制
- [x] TradingView 模拟 Webhook
- [x] Telegram 模拟提醒
- [x] 风险定仓、模拟撮合与持久化交易日志
- [x] 最大回撤和连续亏损熔断
- [x] 公开历史 K 线读取（CCXT，未缓存）
- [ ] 历史 K 线缓存和数据校验
- [ ] 含手续费、滑点的回测引擎
- [ ] 时间顺序样本外和走步测试
- [x] CI 自动测试
- [ ] CI 安全扫描
- [ ] OKX 只读账户权限检查
- [ ] 分交易所手续费、滑点和最小订单规则

## 参与贡献

欢迎提交 Issue 或 Pull Request。新增策略或交易功能时，请同时提供：

- 可复现的数据区间和来源
- 完整的入场、退出和无交易规则
- 手续费与滑点假设
- 样本外测试结果
- 风险限制与失败处理

请勿提交 API Key、账户截图、钱包私钥或任何真实资金信息。
