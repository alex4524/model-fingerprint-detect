#!/usr/bin/env python3
"""测首字延迟（TTFT）和输出 token 速度，走 OpenAI 兼容的 chat/completions 流式接口。

密钥只从环境变量读取（默认 API_KEY），不从命令行参数读，不打印，不写盘。
每次运行都会向目标模型发真实请求，会花钱。开跑前先确认预计花费。

指标口径（两列分开报，不要合成一个数）：
- ttft_any：第一个非空输出（正文或思考 token）到达的时间，相对发请求时刻。
- ttft_answer：第一个正文（content）token 到达的时间。
- total：流结束的总耗时。
- out_tps：completion_tokens / (结束时间 - ttft_any)。缺 usage 时写 None，不估算。
- cost：按 --price-in / --price-out（每百万 token 单价）算，单价必须由调用方给出。
"""
import argparse
import json
import os
import statistics
import sys
import time
import urllib.error
import urllib.request


def one_run(url, key, model, prompt, max_tokens, effort, timeout):
    body = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "stream": True,
        "stream_options": {"include_usage": True},
        "max_tokens": max_tokens,
    }
    if effort:
        body["reasoning_effort"] = effort

    req = urllib.request.Request(
        url,
        data=json.dumps(body).encode("utf-8"),
        method="POST",
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {key}",
        },
    )

    t0 = time.monotonic()
    t_any = t_answer = t_end = None
    answer_chunks = thinking_chunks = 0
    usage = None
    error = None
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            for raw in resp:
                line = raw.decode("utf-8", "replace").strip()
                if not line.startswith("data:"):
                    continue
                payload = line[5:].strip()
                if payload == "[DONE]":
                    break
                now = time.monotonic()
                try:
                    ev = json.loads(payload)
                except json.JSONDecodeError:
                    continue
                if ev.get("usage"):
                    usage = ev["usage"]
                for ch in ev.get("choices") or []:
                    d = ch.get("delta") or {}
                    answer = d.get("content") or ""
                    thinking = (d.get("reasoning_content") or "") + (d.get("reasoning") or "")
                    # 部分兼容接口把思考内容放在 reasoning_details[].text 里
                    for item in d.get("reasoning_details") or []:
                        if isinstance(item, dict) and item.get("text"):
                            thinking += item["text"]
                    if answer:
                        answer_chunks += 1
                        if t_answer is None:
                            t_answer = now
                    if (answer or thinking) and t_any is None:
                        t_any = now
                    if thinking:
                        thinking_chunks += 1
                t_end = now
    except urllib.error.HTTPError as e:
        error = f"HTTP {e.code}: {e.read(300).decode('utf-8', 'replace')}"
    except Exception as e:  # 网络、超时等
        error = f"{type(e).__name__}: {e}"

    result = {"error": error}
    if error:
        return result
    result["ttft_any"] = None if t_any is None else round(t_any - t0, 3)
    result["ttft_answer"] = None if t_answer is None else round(t_answer - t0, 3)
    result["total"] = None if t_end is None else round(t_end - t0, 3)
    completion = (usage or {}).get("completion_tokens")
    result["completion_tokens"] = completion
    result["prompt_tokens"] = (usage or {}).get("prompt_tokens")
    result["text_chunks"] = answer_chunks + thinking_chunks
    # 文字只到一个块里（整块返回）时，时间差不代表逐 token 生成速度，不算速度
    if result["text_chunks"] < 2:
        result["out_tps"] = None
        result["note"] = "文字整块返回，无法测逐 token 速度"
    elif completion and t_any is not None and t_end is not None and t_end > t_any:
        result["out_tps"] = round(completion / (t_end - t_any), 2)
    else:
        result["out_tps"] = None
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("-b", "--baseurl", required=True, help="Base URL，如 https://host/v1")
    p.add_argument("-m", "--model", required=True)
    p.add_argument("--key-env", default="API_KEY", help="存放密钥的环境变量名")
    p.add_argument("--prompt", default="用中文写一段约 300 字的短文，介绍长城。")
    p.add_argument("--runs", type=int, default=3, help="重复次数，默认 3")
    p.add_argument("--max-tokens", type=int, default=512, help="输出上限，控制花费")
    p.add_argument("-e", "--effort", default=None, help="推理强度，不传则不发送")
    p.add_argument("--timeout", type=float, default=180)
    p.add_argument("--price-in", type=float, default=None, help="输入单价，每百万 token，与接口计费货币一致")
    p.add_argument("--price-out", type=float, default=None, help="输出单价，每百万 token，与接口计费货币一致")
    p.add_argument("--dry-run", action="store_true", help="只打印将发出的请求数，不发请求")
    args = p.parse_args()

    base = args.baseurl.rstrip("/")
    url = base if base.endswith("/chat/completions") else base + "/chat/completions"

    if args.dry_run:
        print(f"dry-run: 将发 {args.runs} 个请求到 {url}，模型 {args.model}，max_tokens={args.max_tokens}")
        return 0

    key = os.environ.get(args.key_env)
    if not key:
        print(f"环境变量 {args.key_env} 为空，停止。", file=sys.stderr)
        return 1

    rows = []
    for i in range(args.runs):
        r = one_run(url, key, args.model, args.prompt, args.max_tokens, args.effort, args.timeout)
        r["run"] = i + 1
        if args.price_in is not None and args.price_out is not None and r.get("prompt_tokens") is not None:
            r["cost"] = round(
                (r["prompt_tokens"] * args.price_in + (r.get("completion_tokens") or 0) * args.price_out) / 1e6, 6
            )
        else:
            r["cost"] = None
        rows.append(r)
        print(json.dumps(r, ensure_ascii=False))

    ok = [r for r in rows if not r.get("error")]
    print("--- 汇总（中位数，仅成功样本）---")
    if not ok:
        print("全部失败，见上面每行的 error。")
        return 1
    for key_name in ("ttft_any", "ttft_answer", "total", "out_tps"):
        vals = [r[key_name] for r in ok if r.get(key_name) is not None]
        print(f"{key_name}: " + (f"{statistics.median(vals)}" if vals else "无数据（缺 usage 或未收到输出）"))
    print(f"成功 {len(ok)}/{len(rows)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
