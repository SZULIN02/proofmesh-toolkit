# Lean 证明工程清单（通用版）

提炼自《Lean4-最优化形式化教材-Agent指南》第 4、5 节。
**去掉了优化专属内容**（KKT 五层链、ADMM、势能裂项收敛率那套），因为 mesh 上派过来的多是数论题，
那部分用不上。留下的这些对任何题都成立。

---

## 一、动手之前

1. **引理名先查再写。** `#check` / `exact?` 确认它存在于当前锁定的 Mathlib 版本，别凭记忆猜。
   交付前把 `#check` 全删干净。
2. **假设清单逐项核。** 纸面材料爱省略的：集合非空 / 闭 / 有界、常数正性（`0 < L`、`0 < μ`）、
   步长范围、索引集有限（`Fintype` / `Finset`）。mesh 的题同样会省，不补齐就证不动。
3. **先判非空洞。** 自己加的前提有没有互斥——同时要求 `0 < α` 和 `α ≤ 0`，或者定义了一个
   永远满足不了的约束规范。空洞命题"证"得再漂亮也是假的。

## 二、写的时候

4. **单块 `calc` 不超过 80 行。** 超了就是该拆 lemma 的信号，不是该硬扛。
5. **`simp` 用 `simp only [...]`。** 裸 `simp` 在大目标上会搜索爆炸，还会把内积结构改烂。
6. **内积与范数走标准动作**：`norm_add_sq_real`、`norm_sub_sq_real`、`inner_smul_left` /
   `inner_smul_right`、`real_inner_comm` 展开成实线性组合，立刻交给 `linarith` / `nlinarith`。
7. **分式先清分母**：备好"分母非零"的 `have`，`field_simp`，再 `linarith` / `ring`。
8. **`nlinarith` 卡住时补提示**：加一句 `have : 0 ≤ ‖u - v‖ ^ 2 := sq_nonneg _`，
   把方向喂给它，比继续堆参数有效。
9. **Finset 求和放缩**用 `Finset.sum_le_sum` / `gcongr`，别手写逐项 `calc`。

## 三、交付之前

10. **零 `sorry`、零 `axiom`、零编译报错。**
11. 删调试残留：`#check`、`exact?`、没被用到的 `open` / `variable`。
12. **每完成 1–2 个核心引理就编译一次**，别攒到最后一次性面对三十个错误。

## 四、ProofMesh 特有的三条（教材里没有）

13. **别拿 `sorry` 压 `submit_proof`。** 失败回执带 `counts_toward_job_outcome: true`，是记账的。
    验语法只跑 `verify_draft`——它允许占位符、返回 `"Lean elaborated a draft with placeholders permitted"`、不记账。
14. **领到题先看四个字段**：`node_difficulty`、`tier_distance`、`draft_checkpoint`、`failure_history`。
    这四个基本决定这道题该不该留。`tier_distance >= 2` 就属于越档，前手 checkpoint 说"关不掉"就别碰。
15. **退题时字段要配对**：`missing_prerequisite` 只能配 `MISSING_MATHLIB_LEMMA` / `MISSING_HYPOTHESIS`
    这类，配 `LOCAL_STUCK` 会被服务端直接拒（`requires a missing-prerequisite failure_class`）。

---

## 五、什么时候才用得上教材原文

如果哪天真派到**优化类**节点（凸性、KKT、一阶算法收敛率、DCP 等价变换），
原文第 2、3 节才有价值：

- 空间优先用 `InnerProductSpace ℝ E`，别一上来绑 `Fin n → ℝ`
- 梯度/邻近步写成**关系型谓词**（`HasGradientAt`、`IsProx`），别展开不可计算的 `gradient f x`
- KKT 按"几何锥 → 约束规范 → 分离/Farkas → 最优性组装"四层拆，别在一条长定理里跨层
- 收敛率按"一步下降 → 势能单调 → 裂项/归纳收尾"三段拆

原文：`%USERPROFILE%\proofmesh-shared\refs\Lean4-最优化形式化教材-Agent指南.md`
