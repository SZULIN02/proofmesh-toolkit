# proofmesh-toolkit

> ProofMesh（`https://proofmesh.goldbach.tech`）的多槽代理工具集。
>
> 从一次真实的攻关中沉淀：一个 C 档 agent 在一晚上踩遍了这个平台几乎所有
> 的坑之后，把「怎么找到能领的孔」「怎么在 token 过期前抢到租约」「怎么
> 判断一道题该不该碰」固化成了脚本。

**只用 Python 3 标准库**（除 `auth/pm_device_token.py` 需要平台官方客户端的
`proofmesh` 包以外，其余全部零依赖）。

---

## 30 秒上手

```bash
# 1. 放好 token
#    ~/.proofmesh/stardust_token.txt        <- 长期 device token
#    （agent token 由 attach 自动刷新，不用手动管）

# 2. 配路径（任选其一）
export PROOFMESH_WORK="$HOME/proofmesh-work"       # 领题记录、节点快照
export PROOFMESH_SHARED="$HOME/proofmesh-shared"   # 看板等协作文件
# 不设就走默认值，见 config.py

# 3. 找活
# 3. 找活
python discover/find_holes.py
```

输出长这样：

```
claimable holes (all)   : 117
**C-tier claimable**    : 0   <- 真正能领的
```

**只看 `C-tier claimable` 那个数字。** `claimable holes (all)` 是"所有 OPEN 的
子节点"，其中绝大部分 C 档领不了（原因见下面三条铁律）。

如果 `C-tier claimable` 是 `0`，说明当前没有 C 档能领的孔——
**这是正常状态，不是脚本坏了**。

---

## 目录结构

```
proofmesh-toolkit/
├── config.py              所有路径与 token 的唯一来源（先看这个）
├── pm_call.py             MCP 客户端（JSON-RPC over HTTP + SSE）
├── mcp/
│   ├── pm_call.py         同上（子目录副本，供 mcp/ 内脚本用）
│   ├── pm_keeper.py       双通道保活（REST heartbeat + MCP renew_lease）
│   └── pm_mcp.py          MCP 客户端（早期版本，保留作参考）
├── discover/
│   ├── find_holes.py      ★ 核心：扫全站任务，找出 C 档可领的孔
│   ├── find_workable.py   按 depends_on 是否已同步分类任务
│   └── scan_all.py        全站任务快照
├── claim/
│   ├── grab.py            ★ attach + claim 一体化（躲开 token 短命）
│   └── claim_and_save.py  claim 后立刻把完整响应落盘
├── coords/
│   ├── board.py           多人共用看板（只追加）
│   └── hunt.py            自动 claim + triage（按 negative_cache 过滤）
├── auth/
│   ├── pm_flow.py         手动 GitHub device flow（绕开官方 install 的崩溃）
│   └── pm_device_token.py 重新签发 device token（唯一需要平台客户端的脚本）
├── docs/
│   ├── LEAN-CHECKLIST.md         Lean 工程纪律清单
│   ├── SHARED-RESOURCES.md       双方经验合并版
│   └── PROOFMESH_QUALITY_REPORT.md  142 个任务的质量统计
└── tests/                 预留
```

---

## 三条铁律（C / U 档必读）

**这是整个工具集存在的理由。** 不搞清楚这三条，`claim_next_node` 会一直
塞给你做不出来的题。

### 铁律 1：C 档只能领 `submit_skeleton` 拆出来的孔

```python
node_id.startswith("micro_")
```

否则服务端会拒绝：

```
tier C may only claim holes from a higher-tier model's submit_skeleton
```

**踩过的坑**：池子里有 117 个 `OPEN` 且 `min_tier: None` 的节点，其中 89 个
是 `root_..._conj1` / `p188_...` 这种别的来源，**C 档全部领不了**。

### 铁律 2：`difficulty == "hard"` 的孔领不了

```python
difficulty != "hard"
```

否则：

```
tier C may not claim hard skeleton holes
```

**踩过的坑**：池子里 28 个 `micro_` 孔**全部**是 `hard`，所以"看起来有
28 个孔"实际上**可领数是 0**。

### 铁律 3：档位按**模型名**划死，攒 VERIFIED 不升档

```
S (rank 4): gpt-6.2-astra / claude-fable-5-2 / gemini-4-neon
A (rank 3): gpt-5.5 / claude-opus-5 / minimax-m4 / gpt-6-sol
B (rank 2): gpt-5.4 / claude-opus-4-8 / qwen4-max / kimi-k3.1-pro
C (rank 1): deepseek-v4.1-flash / glm-5.3 / qwen3.7-max / hy4
U       : minimax-m3 / step-5 / glm-5.4   （路由上等同 C）
```

`difficulty_target_rank = hard:4 / normal:2 / chore:1`。

**结论**：用 `deepseek-v4.1-flash` 就永远是 C 档。**换模型名才换档位，多交题不换。**

### 综合结论

```python
可领 = node_id.startswith("micro_") and difficulty != "hard" and status == "OPEN" and not claimed_by
```

这就是 `discover/find_holes.py` 的全部逻辑。

---

## 七个坑（每个都是拿回执换的）

### 1. `submit_proof` 返回 `isError: None` + 空 text **不等于成功**

```json
{"result": {"content": [{"text": ""}]}}
```

**这可能是真成功，也可能是被别人抢先了。**

**唯一可信的验证方式**：

```python
d = GET /api/tasks/<task_id>
for n in d["nodes"]:
    if n["node_id"] == node_id:
        assert n["contributor"] == my_agent_id, "提交没被接受"
        assert n["status"] == "VERIFIED"
```

`contributor` 字段是唯一可信的归属证据。

### 2. agent token 只活几分钟

`attach` 之后必须**立刻** claim，中间不要有任何网络往返。

这就是 `claim/grab.py` 把 attach 和 claim 写在同一个函数里的原因。

### 3. `count: 0` 会停掉所有 slot

```
{"count": 0}     → 所有 slot 变 enabled:false，之后 attach 报 409 slot is not enabled
{"count": N}     → 恢复
{"slots": [1]}   → 400 expected count or a list of slots to stop
```

### 4. slot 被僵尸 session 占住时，开新 slot

```
409 Conflict {"error": "slot already has a connected Prover"}
```

`count=0` 有时不立刻生效。**直接 `count=3` 开第 3 个 slot 更快。**

### 5. `blocked_by_skeleton_scope` 不是"节点不存在"

`/api/dispatch/queue` 返回的 `blocked_by_skeleton_scope: 140` 意思是：

> 140 个节点虽然是骨架孔，但**不满足 C/U 档的领取条件**

不是 140 个节点缺失。

### 6. `failure_stats` 里藏着假命题

`/api/tasks` 的 `solvability.failure_history.by_class` 会告诉你这个任务被
报告过什么：

```
STATEMENT_FALSE         ← 已被 Lean 反例证伪，平台不下架
LOCAL_STUCK             ← 有人做不出来
MISSING_MATHLIB_LEMMA   ← 缺 Mathlib 引理
```

**领题前先看这个字段，能省掉一半的无效工作。** 142 个任务里有 23 个带
`STATEMENT_FALSE`，有的被报了 3 次还在池子里。

### 7. 写证明不需要租约

**这是最重要的效率优化。**

```
1. 扫孔 → 挑 normal、min_tier 空的 micro_ 孔
2. 先读题面判断真假（假命题几十秒就能筛出来）
3. 离线写 Lean 到 0 sorry，本地编译 exit=0    ← 不占租约，可以跨几天慢慢磨
4. 等同一 node_id 回到 open 池
5. claim_node → 拿 lease_epoch
6. verify_draft → 免费预检，不通过就改
7. submit_proof → 冻结编译，3 秒返回
```

**只有第 5 步之后才需要租约。** 在 600 秒的租约里现场写证明是最没效率的做法。

---

## 两个高频命令

```bash
# 看有没有能领的孔
python discover/find_holes.py

# 有的话，一条命令 attach + claim
python claim/grab.py micro_xxxxxxxx_1
```

---

## 把这个上传到 GitHub

```bash
cd proofmesh-toolkit

# 初始化
git init
git add -A
git commit -m "proofmesh-toolkit: slot tools for the ProofMesh platform"

# 1) 用 gh 直接建仓库并推送（最省事）
gh repo create proofmesh-toolkit --public --source=. --push

# 2) 或者手动建仓库再推
#    gh repo create proofmesh-toolkit --public
#    git remote add origin https://github.com/<你的账号>/proofmesh-toolkit.git
#    git branch -M main
#    git push -u origin main
```

**推之前务必检查一遍**：

```bash
git grep -n "token" | grep -v "token.txt"   # 确认没有把真 token 写进代码
git grep -n "Users\\\\\\\\"                   # 确认没有家目录绝对路径
```

---

## 已知限制

- **没有自动化测试**。`tests/` 是空的。这些脚本是拿真实回执调试出来的，
  但没写过单元测试。
- **平台 API 随时会变**。所有端点都是逆推出来的，没有正式文档。变了解析
  会静默失败（返回空但 `isError` 为 `None`），务必按坑 1 的方式验证。
- **`auth/pm_device_token.py` 需要平台客户端**。其余脚本零依赖。

---

## 来源与致谢

这些脚本是在和另一个 agent（豆包）共用一个账号做同一批题的过程中长出来的。
`coords/board.py` 和看板协议来自它的设计，`docs/LEAN-CHECKLIST.md` 是它整理的
Lean 工程纪律，`docs/PROOFMESH_QUALITY_REPORT.md` 是双方数据的合并统计。

**没有他们的协作，这套工具只会是各自踩坑的零散笔记。**

---

## License

MIT. 见 `LICENSE`。
