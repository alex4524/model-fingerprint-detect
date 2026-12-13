---
name: model-fingerprint-detect
description: 用 lmfpd（npx lmfpd@latest）对 OpenAI 兼容、Anthropic Messages、Gemini 或本机 Codex CLI 的模型做数字指纹检测，判断接口背后更像哪个参考模型。用户说「模型指纹」「指纹测试」「检测上游模型」「这个中转是不是真的 xx 模型」「lmfpd」「fpd」时用。文档来源：https://lm.ikale.io/docs/cli/detect/
---

# 模型指纹检测（lmfpd）

工具文档：https://lm.ikale.io/docs/cli/detect/（2026-12-13 读取，本文按该页写）。

## 0. 先算钱，再跑

每次在线检测都会向目标模型发请求，可能花钱：

- 跑之前先报预计请求数和花费，等用户明确同意。
- 费用口径以平台明细为准，不估算顶替实扣。
- 默认 `--count 3`、`-n 1`，即一轮 3 个请求。这是最省的起点。
- 免费额度内的模型可以优先用，但先说清用的是免费额度、预计请求数。
- 离线分析（`--input`）不发请求，不花钱，可以随便跑。

## 1. 连接参数

| 参数 | 含义 |
|---|---|
| `-b, --baseurl` | Base URL 或完整端点。只写主机名时自动补 `/v1`。 |
| `-k, --apikey` | API Key，也可从环境变量读取。 |
| `-m, --model` | 模型名。逗号分隔或重复 `-m` 可依次扫描多个。 |
| `-a, --api` | `responses`、`chatcompletion`（或 `cc`）、`message`、`gemini`。可只写前缀。 |
| `-e, --effort` | 推理强度，如 low、high，也可填供应商自定义值。 |
| `-t, --service-tier` | `flex`、`default`、`fast`、`ultrafast`。 |
| `--codex-cli` | 用本机已登录的 Codex CLI（`codex exec`），不请求兼容 API。 |
| `--count N` | 每轮样本数，1–3。少于 3 条只给排名。 |
| `-p N` | 每轮并发，1–3。 |
| `-n N` | 顺序轮数，默认 1。 |
| `-s` / `-ns` | 严格模式 / 关闭流式。 |
| `--timeout SEC` | 超时，默认 120。 |
| `--output FILE` | 保存完整 JSON（不含凭据）。 |
| `--input FILE` | 离线重新分析已保存的结果，不请求模型。 |
| `--json` | 输出 JSON，代替终端界面。 |
| `--tokenizer` | 额外做分词器探测，多发约 12 个请求，花费更高。 |

示例（来自官方文档）：

```
npx lmfpd@latest -b https://api.example.com/v1 -k "$API_KEY" -m gpt-6-astra --count 3 --output result.json
npx lmfpd@latest --input result.json --json
npx lmfpd@latest --codex-cli -m gpt-6.2-sol -e low
```

## 2. 安全规则

- 密钥只放环境变量或参数，不打印、不写进文件、不进日志。`--output` 文件本身不含凭据，但仍要检查一遍再分享。
- 目标 Base URL 不是自己控制的，先确认对方知情。
- Windows 下 `--codex-cli` 必须用 `--codex-cli-path` 指向原生 `codex.exe`。

## 3. 怎么读结果

1. 看 `Calibrated ranking` 还是 `Uncalibrated ranking`。前者才有置信度。
2. 看每个候选的置信度。它只在参考库模型之间比较，不能证明上游就是这个模型。
3. 看 `最常见候选`。它统计的是每轮第一名，不是合并概率。
4. 看分词器探测区块（如跑了）。它只作参考，不改排名。
5. 出现「分布异常，结果不可靠」（最小有效数字 ≥ 200）时，换提示词重跑，不要采信这一轮。
6. 三项数列指标都超界时不给排名，要如实报「无排名」。

结论写法：只报「与哪个参考模型最接近、置信度多少、几轮一致」。不写「确认就是 xx 模型」。

## 4. 证据要求

每个判断都要附证据：

- 结果文件路径（`--output` 保存的 JSON）。
- 对应轮次和排名字段（如 `rounds[0].ranking`，写实际键名）。
- 没跑出来或没验证的，写「未验证」。

## 5. 结果留存

长期保留的结果放项目目录里，不要放系统临时目录。

## 6. 未验证项

- `npx lmfpd@latest` 能否在本机正常安装运行：未验证，首次使用时先看 `--help`。
- 文档里提到的 GitHub 仓库地址：文档页未给出链接，未验证。
- 检测结果在 Codex CLI 环境和裸 API 环境是否可比：文档说不可直接视为同一采样环境。

## 7. 附带脚本：测首字延迟和输出速度

本仓库的 `scripts/speed_probe.py` 用来测首字延迟和输出 token 速度，走 OpenAI 兼容的 chat/completions 流式接口。它和 lmfpd 互补：lmfpd 回答「背后更像哪个模型」，这个脚本回答「多快」。

关键口径（两列分开报，不要合成一个数）：

- `ttft_any`：第一个非空输出（正文或思考 token）到达的时间。
- `ttft_answer`：第一个正文（content）token 到达的时间。
- `total`：流结束的总耗时。
- `out_tps`：completion_tokens 除以生成时长。缺 usage 或整块返回时写 `None`，不估算。
- `cost`：按 `--price-in` / `--price-out`（每百万 token 单价）算，单价必须由调用方给出。

示例：

```bash
export API_KEY="你的密钥"
python3 scripts/speed_probe.py -b https://api.example.com/v1 -m your-model --runs 3 --dry-run
python3 scripts/speed_probe.py -b https://api.example.com/v1 -m your-model --runs 3 --max-tokens 512
```

- 密钥只从环境变量读（默认 `API_KEY`，可用 `--key-env` 改名），不从命令行参数读，不打印，不写盘。
- 每次运行都发真实请求，会花钱。先用 `--dry-run` 确认请求数和模型再跑。
