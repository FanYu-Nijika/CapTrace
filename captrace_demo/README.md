# CapTrace — Which month's credit did a partial return restore?
一张 40.01 的历史订单最多只拿到 10.00 抵扣。下月分两次退回 10.00 和 30.01 商品基数，释放的抵扣额是 2.49 和 7.51。不会让次月凭空多出 10.00 可用额度。

**Local replay:** from the project root, `python -m captrace captrace_demo/policy.json captrace_demo/events.json my-trace.json`. Zero dependencies. The eight unique event trace includes one identical transport replay; the posted and origin-month views balance globally but intentionally differ by month. Print links inside trace: `grant-guard`, `refund-carry`, `origin-bucket`, `event-order`.

This is an invented consumer-loyalty policy: SGD cents, 25% floor, 11 SGD per-order cap, 18 SGD per-account local-month cap, fixed Singapore UTC+08. It is not a real merchant's rules, bank data, an authorized ERP implementation, or advice. Mixed currencies and conflicting chronology fail before output.

**Knolo Lane 3 submission candidate.** The human entrant authorized Apache-2.0 public release. Knowledge cards and synthetic events are original and contain no personal/merchant data. This demo addresses promotional credit caps, cumulative rounding and origin-month accounting rather than generic invoice matching. Prizes follow judging, not guaranteed.

## 可核验的独立走查 / Reviewer quickstart
- **现场证据**：`proof/index.json` 存放 V5 两种 pin、实际问句、第一命中 objectId 和回执号。`proof/*.verify.json`、`*.cite.json` 是官方工具实际输出，不是手填模板。无关词查询的命中数为 0。它们只证明取到了对的规则，**金额另由独立数学与边界测试验算**。
- **追一笔**（在项目根目录）：`python -m captrace.explain RETURN-1`。将指出 -249 分实际属于哪两个报表月份，并列出本次推演引用的规则和回执。未使用 LLM、远程钱包或真实客户资料。
- **复现**（需要 Node 20+ / npm，仅首次从官方 npm 获取依赖）：在项目根目录运行 `npm ci --prefix captrace_demo --ignore-scripts --no-fund --no-audit`，然后 `python captrace_demo/verify_pack.py --deps captrace_demo/node_modules --output rebuilt-proof`。构建及 4 次查询后续都可离线进行。两次独立干净屋构建测试得到相同图像 pin；回执记录时间等可能不同，不要求两个回执文件字节相同。
- **单卡官方回放**：从根目录执行 `node captrace_demo/node_modules/@knolo/cli/bin/knolo.mjs receipt verify captrace_demo/proof/refund-carry.receipt.json --pack captrace_demo/proof/skills.v5`；把 `verify` 换为 `cite` 可重现引用。
- Privacy: isolated HOME, explicit whitelist of 4 original skill files, zero account data, no memory, transcripts, customer or channel data, no external publication. The image and receipts were created and verified privately before this authorized public release. A Knolo receipt's query is not hidden by caller redaction; all supplied questions deliberately describe synthetic, public-safe policy.
- This repository contains only the authorized synthetic CapTrace candidate. An external issue registration is separate from this repository and any prize depends on judging.

**Counterexample lab:** `python -m captrace.contrast` compares a small synthetic replay against the independent prefix-ledger oracle and three explicitly wrong interpretations, with every diverging event. See [three worked examples (中文)](反例解读.md) and [machine-readable output](counterfactuals.json).

**Scope of saved proof.** Every official retrieved chunk was compared with the complete original card body and its reported source/line locator during the two new clean builds. Downstream explanation now also checks the actual image byte SHA, source digest, source rule and receipt's first object, query, and saved result consistency. It refuses an accidental file mismatch instead of citing the wrong valid card. It does not implement, replace or claim to rerun official receipt verification each time; the official CLI command above does the real replay. The four cards are generic to our configured policy parameters; numbers are still computed by our independent accounting example.
