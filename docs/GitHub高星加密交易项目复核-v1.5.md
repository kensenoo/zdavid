# GitHub 高星加密交易项目复核 v1.5

检索日期：2026-07-30。目标是为本项目补齐可复现的公开历史行情输入，同时保持 `PAPER_ONLY`；不是寻找或导入无人值守实盘交易机器人。

## 筛选结论

| 项目 | 星标快照 | 许可证 | 活跃度快照 | 能力与风险分类 | 决定 |
| --- | ---: | --- | --- | --- | --- |
| [ccxt/ccxt](https://github.com/ccxt/ccxt) | 43,444 | MIT | 2026-07-30 有推送；v4.5.70 于 2026-07-29 发布 | 同时具有公开和私有 API、下单能力；按 `LIVE_EXECUTION` 处理 | 仅锁定 `ccxt==4.5.70`，只封装公开 `fetch_ohlcv`；不传入凭证、不调用账户或订单接口 |
| [freqtrade/freqtrade](https://github.com/freqtrade/freqtrade) | 52,755 | GPL-3.0 | 2026-07-30 有推送 | 可执行交易机器人 | 不集成：许可证和完整实盘运行面不符合最小引入原则 |
| [hummingbot/hummingbot](https://github.com/hummingbot/hummingbot) | 19,281 | Apache-2.0 | 2026-07-30 有推送 | 可执行交易机器人 | 不集成：需要交易所连接与密钥配置，超出当前模拟范围 |
| [jesse-ai/jesse](https://github.com/jesse-ai/jesse) | 8,266 | MIT | 2026-07-30 有推送 | 支持实盘、模拟、杠杆与做空 | 不集成：功能面超出当前现货模拟范围 |

星标和活动信息是检索当天的快照，不是质量或收益保证。各项目的许可证、安装方式、是否存在私有 API / 订单调用、活动状态均已在其仓库主页和说明中复核。

## 本次最小集成

- 新增 `bot.ccxt_public.CcxtPublicDataClient`，仅允许 Binance、OKX、Bitget、Kraken 的公开现货 OHLCV。
- 新增 `python -m bot.paper_cli history`：输出 UTC 时间戳的 OHLCV JSON，供后续回测与模拟信号审查。
- 客户端构造参数只包含速率限制；接口不接收 API Key、Secret、Passphrase，也不暴露下单、撤单、划转或提现方法。
- 依赖锁定为 `ccxt==4.5.70`，安装在项目 `.venv`，可由 `bash scripts/bootstrap.sh` 重现。

## 研究与风险状态

状态：`PAPER_ONLY`。

当前模拟规则仍仅限 BTC/ETH 现货，使用保护止损、手续费、滑点、单币及组合风险上限、连续亏损与回撤熔断。历史 K 线只解决数据输入；尚未完成下列实盘前必需项：数据完整性校验和缓存、包含费用/滑点的时间顺序回测、样本外与走步测试、分交易所交易规则与运行时故障恢复验证。

因此不得根据本次集成启用 API 交易权限、杠杆、合约、跟单或真实订单。任何未来实盘提案都必须另行经过完整研究、代码审查和用户在操作时的明确确认。
