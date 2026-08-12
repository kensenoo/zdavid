# Binance 24 小时纸面试运行方案 v1.6（历史版本）

日期：2026-07-30
状态：PAPER_ONLY

> 本文记录已完成的第一轮实验规则。新版策略见 [策略升级 v1.7](策略升级-v1.7.md)，不得用新版规则改写第一轮历史结果。

## 目标

验证项目能否在 24 小时内稳定读取 Binance 官方公开现货数据、仅用已收盘 K 线产生可重复信号、执行风险受限的本地模拟成交，并形成可审计报告。

本实验不证明盈利，不提交真实订单，不读取交易账户，不使用杠杆。

## 上游能力整合

### Freqtrade

借鉴：

- 策略规则与行情输入分离；
- 使用按时间排序的数据；
- 排除未收盘 K 线，防止前视偏差；
- 手续费和滑点进入结果；
- 结果保留为可复核记录。

不采用：

- 不复制 GPL-3.0 代码；
- 不把 Freqtrade 安装为本项目运行依赖；
- 不把短期回测结果当成上线批准。

### Hummingbot

借鉴：

- 连接成功、失败和最后成功时间单独记录；
- 每根 K 线有唯一身份，防止重复处理；
- 模拟成交具有入场、退出、止损和实验结束平仓生命周期；
- 运行状态和账本分离持久化，支持进程重启后继续。

不采用：

- 当前安全复核未通过，不安装或导入 Hummingbot；
- 不接入做市、跨所套利或任何真实订单连接器。

## 数据源

### 已启用

- Binance Spot `data-api.binance.vision`
- `/api/v3/klines`
- `/api/v3/ticker/price`
- `/api/v3/exchangeInfo`

官方文档说明公开市场数据可使用 market-data-only 域名，并要求遇到限流时退避：[Binance Spot REST API](https://developers.binance.com/en/docs/products/spot/rest-api)。

### Binance Square

[Binance Square 官方说明](https://www.binance.com/en/support/faq/detail/a6dd93f996cb42a897651acfa19a98d6)将其定义为社交内容平台。2026-07-30 检查 [Binance 官方 API 目录](https://developers.binance.com/en/docs/catalog)时没有发现 Square 内容读取产品或公开端点。

因此本轮：

- 不调用网页私有接口；
- 不保存或使用登录 Cookie；
- 不把搜索引擎摘要当成自动交易信号；
- 将 Square 标记为人工研究输入缺口。

### 美股与 ETF

币安官方资料显示 Binance Stocks 面向合资格用户提供股票与 ETF，并支持市价、限价及不同交易时段：[Binance Stocks 介绍](https://academy.binance.com/en/articles/what-is-binance-stocks-trading)。

官方 API 目录同时列出 Stocks Trading REST API，路径位于 `/sapi/v1/equity/*`。但在启动本轮实验前，没有完成无密钥行情端点、地区资格、交易时段和费用字段的端到端验证。因此美股和 ETF 不进入自动模拟成交，避免用猜测的接口或错误费用生成虚假结果。

## 实验规则

- 场所：Binance Spot
- 标的：BTCUSDT、ETHUSDT、BNBUSDT、SOLUSDT、XRPUSDT
- 周期：5 分钟
- 输入：最近 30 根 K 线，只保留 `close_time <= 当前时间` 的已收盘数据
- 入场：5 根均线不低于 20 根均线的 100.1%
- 退出：5 根均线不高于 20 根均线，或触发保护止损
- 止损：入场参考价下方 2%
- 轮询：每 300 秒
- 时长：86,400 秒

## 风险限制

- 每笔预估最大损失不超过权益 1%；
- BTC 名义暴露不超过权益 20%；
- ETH 名义暴露不超过权益 15%；
- BNB、SOL、XRP 各不超过权益 5%；
- 计入双边手续费和单边模拟滑点；
- 连续 5 次亏损或月回撤达到 10% 后冻结新开仓 7 天；
- 实验结束时尝试以最新公开价格平掉所有模拟持仓；
- 任一数据错误只记录并继续，不把失败请求当成价格或成交。

## 验收标准

运行完成需要同时满足：

1. 状态为 `completed`；
2. 有公开行情成功记录；
3. 所有观察与成交带 UTC 时间戳；
4. 没有 API Key、Secret、Cookie 或真实订单；
5. 报告列出请求成功/失败、成交数、费用、已实现损益、期末权益和未平仓数量；
6. 结论明确说明 24 小时样本不能证明稳定盈利。

若机器休眠、网络中断或进程被终止，结果必须标记为未完成，不得把不足 24 小时的数据描述为完整实验。
