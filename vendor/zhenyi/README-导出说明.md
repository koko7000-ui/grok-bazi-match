# 真一（ZHENYI / Mingli-AI）盲派规则引擎与提示词导出包

来源：https://github.com/ZHENYI-ORG/Mingli-AI（MIT 开源源码，导出日期：2026-12-30）

## 包含内容
- `config/system_prompt.txt`：公开基础系统提示词
- `src/ai/ZhenyiAnalyzer.ts` & `OpenAIChat.ts`：排盘摘要拼接与调用大模型的提示词组装逻辑
- `src/core/judgment/`：盲派核心断事与做功规则引擎（`BlindJudgmentEngine.ts`、`v25/` 正反局/主线仲裁/古籍引擎、`rules/book-rule-registry.json` 结构化古籍规则库）
- `src/core/`：真太阳时计算、本地排盘、神煞匹配、五行打分源码
- `src/data/`：均时差、纳音、神煞规则数据表
- `docs/MODEL_INTEGRATION.md`：排盘与大模型集成接口说明

注：官方商业版私有系统提示词与训练语料未在开源仓库中公开。
