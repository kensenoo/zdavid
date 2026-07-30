# Hummingbot 能力、维护与 Freqtrade 对比评估

核验对象：[hummingbot/hummingbot](https://github.com/hummingbot/hummingbot)
对比对象：[freqtrade/freqtrade](https://github.com/freqtrade/freqtrade)
数据截点：2026-07-30 22:59 CST（UTC+8）
审查类型：第三方加密货币交易仓库审查

## 结论摘要

Hummingbot 是一个仍在积极维护的高频交易和做市框架，连接器覆盖中心化交易所、链上订单簿和 AMM/CLMM，并具备纸面交易、Strategy V2 回测、实盘订单、DEX 钱包签名和自动化 CLI。其 Apache-2.0 许可证也比 Freqtrade 的 GPL-3.0 更便于复用。

但是，截至本次核验，最新稳定版 [v2.16.0](https://github.com/hummingbot/hummingbot/releases/tag/v2.16.0) 仍保留 Foxbit 连接器对 WebSocket 字段执行 `eval()` 的代码路径。公开安全报告 [#8353](https://github.com/hummingbot/hummingbot/issues/8353) 给出了可执行代码的复现路径；维护者在修复 PR [#8367](https://github.com/hummingbot/hummingbot/pull/8367) 中明确确认这些 `eval()` 是真实问题，但该 PR 因遗漏导入、测试失败而关闭，修复尚未合并。另一个旧数据源仍对网络响应执行 `pickle.loads()`，虽然当前检索显示该类没有其他调用方，属于潜在而非当前常用路径。

因此本报告给出以下当前决策：

- **Hummingbot：`REJECTED`**。在上述安全路径由官方修复并进入正式版本前，不安装到本项目环境，即使目标只是 Paper Trade。
- **Freqtrade：`PAPER_ONLY`**。可以继续作为独立、无凭证、锁定稳定版的 Dry-run/回测候选，但不连接真实资金。
- **本项目：继续保留自有最小模拟架构。** 不直接合并任一大型交易框架的源码。

该决定针对当前版本快照，不代表永久否定 Hummingbot。安全修复发布后，应重新核验代码、CI、发行标签和容器默认配置。

## 1. Hummingbot 仓库与维护状态

GitHub 当前数据显示，仓库创建于 2019-04-02，默认分支为 `master`，许可证为 [Apache-2.0](https://github.com/hummingbot/hummingbot/blob/master/LICENSE)，未归档、未禁用。检索时共有 19,281 stars、4,792 forks、197 watchers，最新开发活动发生于 2026-07-30。

最新正式版本 v2.16.0 发布于 2026-07-29，即检索前一天。该版本包含新的 `hbot` 自动化 CLI、Lambdaplex 和 Gemini 连接器，以及 Bitget、Binance、Hyperliquid、Backpack、Gateway 和 Strategy V2 的多项修复。

### 发布连续性

最近 100 个正式发布覆盖的年度分布如下：

| 年份 | Hummingbot 正式发布数 |
| --- | ---: |
| 2019 | 18 |
| 2020 | 17 |
| 2021 | 16 |
| 2022 | 13 |
| 2023 | 12 |
| 2024 | 9 |
| 2025 | 10 |
| 2026（截至 7 月） | 5 |

可以确认 Hummingbot 自 2019 年以来一直保持正式发布。近两年发布频率低于早期，但 2026 年仍保持约 1—2 个月一个版本，并不能视为停止维护。

### 近半年维护强度

- 2026-01-30 至 2026-07-30：GitHub 搜索统计约 1,174 个提交。
- 同期合并 PR：109 个。
- 最新开发分支 [CI](https://github.com/hummingbot/hummingbot/actions/runs/30537043249) 成功；v2.16.0 的容器构建也成功。
- 最近 100 个提交分布在约 10 位作者之间，最多的作者占 37 个，其后为 24、10、9、7、6 等。

这表示项目仍有高强度开发，而且近期维护不像 Freqtrade 那样集中在一位核心维护者身上。另一方面，近期 CI 记录中同时存在失败的 PR、开发分支和 Dependabot 运行；最新主线成功，但不能将 CI 状态评价为始终全绿。

## 2. Hummingbot 核心能力

依据官方 [README](https://github.com/hummingbot/hummingbot/blob/master/README.md) 和代码，Hummingbot 的重点不是传统 K 线择时，而是实时订单簿、做市和多场所执行：

- Pure Market Making、Cross-Exchange Market Making、Avellaneda Market Making 等做市场景。
- Strategy V2 的 Controller、Executor、Script 结构，支持网格、DCA、方向性交易、流动性提供等执行器。
- 中心化交易所现货和永续合约连接器。
- CLOB DEX、AMM、CLMM 和路由器，通过 Gateway 执行链上交易与流动性操作。
- Paper Trade 交易所、模拟余额和订单簿驱动的模拟成交。
- Strategy V2 回测引擎、Dashboard 可视化和 Quants Lab 研究仓库。
- 交互式客户端、非交互 `hbot` CLI、REST/MQTT/外部 API 生态以及单实例进程控制。
- 订单创建、撤单、停止时取消未完成订单、链上签名和 XRPL AMM 取回流动性交易。

### 四家目标交易所

| 交易所 | Hummingbot 当前公开定位 |
| --- | --- |
| Binance | 现货、永续；赞助连接器 |
| Bitget | 现货、永续；赞助连接器 |
| OKX | 现货、永续；赞助连接器 |
| Kraken | 现货；社区维护连接器 |

Hummingbot 对 Binance、Bitget、OKX 的高频订单和永续连接更深入；Kraken 在当前 README 中只列现货。对我们的 BTC/USDT、ETH/USDT 现货模拟而言，这种广度不是当前必需条件。

## 3. 安装、后台进程与权限面

官方支持源码和 Docker 两条路径：

- 源码安装需要 Anaconda/Miniconda，执行 `make install` 创建 Conda 环境并编译 Cython 扩展。
- Docker 使用 `hummingbot/hummingbot:latest`，映射 `conf`、`logs`、`data`、证书、策略和控制器目录。
- 当前 Compose 使用 `network_mode: host`，容器直接共享宿主机网络栈，隔离性弱于普通 Docker bridge 网络。
- `hbot start` 可在后台启动机器人；`hbot deploy` 能一步创建/加载配置并开始运行，自动化执行面很大。
- 每个安装默认运行一个机器人；多个机器人需要多个安装或容器。

可选 Gateway 默认配置包含：

- `GATEWAY_PASSPHRASE=admin`
- `DEV=true`
- `restart: always`
- 映射 15888 端口

官方文档明确要求修改默认口令，并指出开发模式使用未加密 HTTP；生产模式需要 `DEV=false`、HTTPS 和证书。默认配置适合本地开发，但不能原样用于持有钱包私钥的生产环境。

## 4. 凭证、钱包与遥测

### 凭证保护

`hbot connect` 会把交易所凭证写入本地连接器配置，并使用用户的 keystore 密码加密。代码使用 Ethereum V3 Keyfile 风格的 PBKDF2/AES-CTR/MAC 结构；这一点比把密钥直接以明文放在普通配置文件中更好。

但机器人运行时仍需解密密钥到进程内存。只要出现进程级任意代码执行，攻击者仍可能读取已经解密的交易所密钥或钱包材料。因此“磁盘加密”不能抵消本报告发现的 RCE 风险。

Hummingbot 还支持链上连接器和 Gateway 钱包操作，权限面比仅连接 CEX 的 Freqtrade 更大。代码中存在 XRPL AMM `AMMWithdraw` 签名和提交路径；这不是普通交易所提现，但确实会执行链上移除流动性交易。

### 默认数据上报

Hummingbot 默认：

- `send_error_logs=true`
- `anonymized_metrics_mode=enabled`
- 每 15 分钟上报聚合交易量、连接器、客户端版本、系统信息和随机实例 ID

官方 [Reporting 文档](https://github.com/hummingbot/hummingbot-site/blob/main/docs/reporting.md) 声明不会发送 API Key、钱包地址和个人交易明细，并允许通过 `anonymized_metrics_disabled` 关闭。Paper Trade 连接器代码使用 `DummyMetricsCollector`，不会收集纸面成交量，但默认错误日志配置仍应单独关闭和复核。

README 所称过去一年超过 340 亿美元交易量来自这些客户端上报，是项目方汇总的“reported volume”，不是独立审计的资金量、收益或用户成功率。

## 5. Paper Trade 与回测边界

### Paper Trade

官方 [Paper Trade 文档](https://github.com/hummingbot/hummingbot-site/blob/main/docs/client/global-configs/paper-trade.md) 说明，它可以在不提供交易所 API Key 的情况下，使用真实公开订单簿模拟 Pure Market Making、Cross-Exchange Market Making 和 Avellaneda Market Making。用户通过 `*_paper_trade` 连接器和模拟余额运行。

其优点是更接近做市订单簿环境；局限是仍需连接公开交易所网络，而且纸面撮合不能完全重建真实排队位置、撮合优先级、延迟、市场冲击和部分成交。

当前 `hbot` CLI 的路线图仍把 `start --paper` 标为未来功能；纸面交易已经存在于引擎和交互客户端，但新 CLI 尚未形成一键、强制隔离的 Paper 模式。这增加了配置时误选真实连接器的可能。

### Strategy V2 回测

官方 [Dashboard 回测文档](https://github.com/hummingbot/hummingbot-site/blob/main/docs/dashboard/backtest.md) 提供时间范围、分辨率和 Trade Cost 参数，输出净收益、最大回撤、成交量、Sharpe、Profit Factor、方向准确率和关闭类型。

当前代码的典型限制包括：

- 默认 `trade_cost=0.0002`，需要用户改成自己的真实费率。
- Market 和 Limit Chaser 在第一根 K 线立即成交；Limit Maker/Limit 使用 K 线价格条件推断成交。
- 网格模拟根据高低价判断价位触达，并按指定价成交。
- 没有通用、显式的订单簿排队、滑点、市场冲击、延迟和部分成交模型。
- 部分执行器使用 close 判断触发，部分使用 high/low，模型之间的成交假设不完全一致。
- `hbot backtest` 仍在 CLI 路线图中，回测目前主要通过 Dashboard、脚本或相关研究组件使用。

因此 Hummingbot 的回测工具更适合做市控制器的快速筛选，不应直接作为高频策略实盘收益预测器。

## 6. 当前安全问题

### 6.1 Foxbit WebSocket `eval()`：当前阻断项

最新 v2.16.0 对应代码仍有三处危险路径：

- `foxbit_api_order_book_data_source.py` 对交易消息执行 `eval(raw_message['o']...)`
- 同一文件对订单簿差异消息执行 `eval(raw_message['o'])`
- `foxbit_utils.py` 对用户流字段执行 `eval(...)`

问题报告 #8353 提供了恶意 WebSocket 消息的复现方式。维护者在 PR #8367 的审查中明确表示 `eval()` 是真实问题、应改用 `json.loads()`；但该 PR 因漏掉 `import json` 且声称测试通过与实际不符而关闭。严格的 PR 审查是正面信号，但正式修复在核验时仍未进入主分支或 v2.16.0。

风险的直接触发面主要是 Foxbit 连接器及其 WebSocket 数据，并不表示任意 Binance/OKX 公开请求都会立即执行攻击。然而交易机器人持有高敏感密钥，仓库正式版本保留已知、可到达的任意代码执行路径，已经足以阻止默认安装建议。

### 6.2 旧远程订单簿 `pickle.loads()`：潜在风险

`remote_api_order_book_data_source.py` 从硬编码远程地址读取二进制数据并执行 `pickle.loads()`。Issue [#8359](https://github.com/hummingbot/hummingbot/issues/8359) 指出该类当前没有其他引用、地址似乎为遗留服务，因此现实可达性较低；但危险代码仍在仓库中。

GitHub Security Advisories API 当前没有返回公开 Advisory。没有 Advisory 不等于没有漏洞；当前问题是通过普通公开 Issue 跟踪的。

## 7. Issue、PR 与社区评价

可复核的协作数据如下：

- 当前 81 个开放 Issue、3,398 个已关闭 Issue、75 个开放 PR。
- 近半年新建 79 个 Issue，其中 47 个当前已关闭。
- 最近 100 个已关闭 Issue 的中位关闭时间约 19.8 天，37 个在 7 天内关闭。
- 最近 100 个提交由约 10 名作者共同完成，历史高贡献者也较分散。

相比 Freqtrade，Hummingbot 的维护团队分布更广，但开放 PR 和 Issue 积压明显更大、关闭速度较慢。连接器数量庞大是优势，也是持续维护压力来源。

近期问题能够反映真实运行风险：

- [#8353](https://github.com/hummingbot/hummingbot/issues/8353)：Foxbit 和遗留订单簿数据源的 RCE 报告，当前开放。
- [#8360](https://github.com/hummingbot/hummingbot/issues/8360)：非 SQLite 数据库可能崩溃，当前开放。
- [#8296](https://github.com/hummingbot/hummingbot/issues/8296)：OKX 永续账户 WebSocket 错误循环，当前开放。
- [#8248](https://github.com/hummingbot/hummingbot/issues/8248)：OKX 永续成交后因仓位数值格式崩溃，当前开放。
- [#8266](https://github.com/hummingbot/hummingbot/issues/8266)：PMM V1 无头运行内存泄漏，约两小时内关闭。
- [#8250](https://github.com/hummingbot/hummingbot/issues/8250)：Hyperliquid WebSocket 断线后不恢复，约三小时内关闭。

社区贡献和修复能力确实存在，但不能据此假定所有连接器具有相同质量。连接器应逐个视为独立风险面进行版本、测试和权限审查。

## 8. Hummingbot 与 Freqtrade 对比

下表使用同一天的 GitHub 快照和两份仓库审查结果：

| 维度 | Hummingbot | Freqtrade | 本项目判断 |
| --- | --- | --- | --- |
| 当前分类 | `LIVE_EXECUTION` + `PAPER_CAPABLE` | `LIVE_EXECUTION` + `PAPER_CAPABLE` | 两者都不是默认安全的研究库 |
| 当前准入决定 | **`REJECTED`** | **`PAPER_ONLY`** | 当前优先 Freqtrade 隔离模拟 |
| 主要定位 | 高频做市、多场所执行、CEX/DEX/AMM | K 线策略、回测、优化、Dry-run/实盘 | 我们当前更接近 Freqtrade 的研究模型 |
| Stars / forks | 19,281 / 4,792 | 52,756 / 10,971 | 只代表关注度，不代表收益或安全 |
| 许可证 | Apache-2.0 | GPL-3.0 | Hummingbot 更易复用；仍不因许可证而忽略安全 |
| 最新正式版 | v2.16.0，2026-07-29 | 2026.6，2026-06-29 | 两者均持续发布 |
| 近半年提交 | 约 1,174 | 约 1,616 | 均很活跃 |
| 近半年合并 PR | 109 | 397 | Freqtrade 合并吞吐更高 |
| 开放 Issue / PR | 81 / 75 | 25 / 8 | Hummingbot 积压更大 |
| 最近 100 个关闭 Issue 中位时间 | 约 19.8 天 | 约 0.75 天 | Freqtrade 当前响应更快 |
| 近期维护集中度 | 约 10 位作者参与，较分散 | 一位核心维护者 + 自动化占主要部分 | Hummingbot 团队分散度更好 |
| 现货支持 | Binance、Bitget、OKX、Kraken 等 | Binance、Bitget、OKX、Kraken 等 | 均覆盖目标场所 |
| 衍生品/链上 | 永续、CLOB DEX、AMM/CLMM、钱包签名 | 多家期货，主要通过 CCXT/CEX | Hummingbot 权限面和复杂度更高 |
| Paper 模式 | Paper Trade 连接器和模拟余额 | `dry_run=true` 和独立模拟数据库 | Freqtrade 的模式切换更明确 |
| 回测 | Strategy V2 / Dashboard，做市执行器导向 | 第一方 CLI，分析与偏差检测更成熟 | 当前 Freqtrade 更适合可复现研究 |
| 成本模型 | 可设 Trade Cost；缺少通用滑点/排队模型 | 包含费用；默认同样零滑点和理想 K 线成交 | 两者都必须外加保守滑点验证 |
| 密钥存储 | 本地加密 keystore | 配置文件/私有配置，展示时遮蔽 | Hummingbot 静态加密更好 |
| 默认遥测 | 错误日志和匿名交易量默认开启 | 未观察到同等默认交易量上报路径 | Hummingbot 需显式关闭并复核 |
| 容器默认 | host 网络；可选 Gateway 默认 HTTP/admin | localhost WebUI、稳定镜像路径更保守 | Freqtrade 默认隔离相对更好 |
| 当前阻断安全项 | 未修复 Foxbit `eval()` RCE；遗留 `pickle.loads()` | 本次审查未发现同等级当前阻断项 | Hummingbot 暂停安装 |
| 直接并入本仓库 | 许可证允许度较高但架构过重、安全阻断 | GPL 义务和架构过重 | 两者均不直接合并源码 |

### 哪个更适合我们

如果目标是历史 K 线策略、风险限制、样本外回测和逐步进入 Paper Trading，Freqtrade 的工作流更接近当前 `zdavid`。如果未来目标转为订单簿做市、跨交易所套利、DEX 流动性和大规模连接器编排，Hummingbot 的架构更有优势。

但选择顺序必须先过安全门槛。当前 Hummingbot 的已知 RCE 路径使其优势暂时不能转化为安装建议。

## Research decision

- **Status：Hummingbot `REJECTED`；Freqtrade `PAPER_ONLY`。**
- **Instrument / venue / market：** 若未来重新评估，仅 BTC/USDT、ETH/USDT 现货；OKX、Binance 为主，Bitget、Kraken 为参考。
- **Data window and retrieval time：** 本报告审查仓库和软件行为，不评估具体策略数据；资料检索于 2026-07-30 22:59 CST。
- **Evidence：** GitHub 仓库、发布、提交、Actions、Issue/PR、依赖、Docker、源码、Hummingbot 官方网站文档，以及上一份 Freqtrade 审查。
- **Assumptions：** 未提供具体策略、时间序列、费率、滑点和资金规模，不做盈利评价。

## Rule specification

- **Entry：** 无；仓库比较不能产生买入信号。
- **Exit / invalidation：** 无；没有具体交易规则。
- **Position cap：** 真实资金为 0。
- **No-trade conditions：** Hummingbot RCE 未修复；任何真实 Key/钱包私钥；期货、杠杆、DEX 主钱包；默认 Gateway 口令/HTTP；匿名指标和错误日志未审查；未完成样本外验证。

## Evaluation

- **In-sample / out-of-sample method：** 未提供策略，无法执行；未来必须按时间顺序做样本外或走步测试。
- **Metrics：** 收益、最大回撤、交易数、Profit Factor 和胜率不适用；GitHub 活跃度不能替代交易指标。
- **Failure modes and sensitivity：** RCE、密钥解密后的内存暴露、host 网络、Gateway HTTP、连接器质量不均、订单簿排队与部分成交缺失、零滑点、网络中断、链上签名、远程控制、遥测和运维积压。

## Risk gate

- **Hummingbot passed：** Apache-2.0、持续发布、最新主线 CI 通过、多人维护、加密凭证、Paper Trade、回测、多场所连接器。
- **Hummingbot failed：** 正式版本仍含公开已知的可达 `eval()` RCE；遗留不安全反序列化；容器/Gateway 默认配置偏开发；遥测默认开启；没有具体策略和样本外结果。
- **Freqtrade passed：** 持续维护、回测与偏差分析成熟、Dry-run 边界更明确。
- **Freqtrade failed：** 仍具完整实盘能力、GPL 集成约束、默认回测零滑点、没有经过验证的用户策略。
- **Next safe action：** 不安装 Hummingbot；订阅 #8353 及后续官方修复版本。若修复发布，重新确认三处 `eval()` 和 `pickle.loads()` 已移除、CI 通过、稳定镜像已更新，再考虑无凭证、禁用遥测、普通 bridge 网络、BTC/ETH 现货 Paper Trade。当前可继续评估独立的 Freqtrade Dry-run，但仍不连接资金。

## 最终建议

现阶段推荐顺序：

1. 保持 `zdavid` 自有模拟架构。
2. 如需成熟回测对照，优先隔离评估 Freqtrade 的稳定版 Dry-run。
3. Hummingbot 等待官方安全修复发布后再复核，不安装当前 v2.16.0。
4. 两者都不直接合并源码、不共享真实凭证、不作为稳定盈利证明。
