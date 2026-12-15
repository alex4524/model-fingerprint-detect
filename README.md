# model-fingerprint-detect

一个给 AI 助手用的技能：用数字指纹检测，判断一个模型接口背后更像哪个参考模型。

适合怀疑「这个中转站是不是真的卖的那个模型」时用。

## 这个技能是什么

`SKILL.md` 教助手怎么调用第三方工具 [lmfpd](https://lm.ikale.io/docs/cli/detect/)（`npx lmfpd@latest`）跑指纹检测、怎么读结果、怎么避免误报。

本仓库只是技能说明，检测能力来自 lmfpd，与其作者无隶属关系。

## 一条命令安装（推荐，通用）

先装好 Node.js（自带 npx）。然后在终端运行：

```bash
npx -y skills add https://github.com/alex4524/model-fingerprint-detect -g -y
```

- `npx` 会自动下载安装工具 `skills`，不用先 `npm install`。
- `-g` 装到你的用户目录，所有项目都能用。不加 `-g` 只装到当前文件夹。
- 不加 `-y` 时，它会让你选要装给哪个工具（Claude Code、Codex 等）。
- 想指定工具：加 `-a claude-code` 或 `-a codex`。

装完对助手说：「帮我做模型指纹检测」或「测一下这个接口是不是真的 xx 模型」。

## 手动安装：按工具选一种

| 工具 | 放到哪个目录 |
|---|---|
| Claude Code | `~/.claude/skills/model-fingerprint-detect/SKILL.md` |
| Codex | `~/.agents/skills/model-fingerprint-detect/SKILL.md`（也有文章写 `~/.codex/skills`，不生效就换） |
| Kiro | `~/.kiro/skills/model-fingerprint-detect/SKILL.md` |

例（Claude Code）：

```bash
mkdir -p ~/.claude/skills/model-fingerprint-detect
curl -fsSL https://raw.githubusercontent.com/alex4524/model-fingerprint-detect/main/SKILL.md -o ~/.claude/skills/model-fingerprint-detect/SKILL.md
```

## 直接跑工具（不装技能也能跑）

```bash
# 默认一轮 3 个请求，先用最省的档
npx lmfpd@latest -b https://api.example.com/v1 -k "$API_KEY" -m your-model --count 3 --output result.json

# 离线重新分析已保存的结果，不发请求、不花钱
npx lmfpd@latest --input result.json --json
```

## 说明

- 在线检测会向目标模型发真实请求，可能花钱。跑之前先报预计请求数，得到确认再跑。离线分析（`--input`）不发请求，不花钱。
- 密钥只放环境变量，不写进回复、文件或日志。
- 结果只报「与哪个参考模型最接近、置信度多少、几轮一致」，不能证明上游就是那个模型。
- 技能内容按 2026-12-13 的工具文档写成，以官方文档为准。
