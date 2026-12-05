---
name: company-primary-source-analysis
description: 公司分析必须读近3-5年年报经营信息（财务/分业务/产销/客户/风险原文）+近24个月公告时间轴+公司官网；报告设独立「一手资料与经营复盘」章节
metadata: 
  node_type: memory
  type: feedback
  originSessionId: 48b87f9f-398f-4d5c-8818-942dcba89ea3
---

用户 2026-11-30 要求：分析公司时要分析近几年财报中的财务信息和公司经营信息、公告、以及公司官网信息。已写入 buddy_stock skill：`references/company-primary-sources.md`、`company-analysis.md` 模块 8a/Phase 0.5、`company-workflow.md`、`commands/analyze.md`、SKILL.md 分析纪律 #15。

**Why:** 只看数据库财务和二手研报会漏掉公司真实经营变化、战略与风险；公告和官网是验证财报与事件时间线的一手来源。

**How to apply:**
- 年报：近 5 个完整年度（至少 3 年；新上市取上市以来），提取财务 + 分业务/分地区 + 产销/产能/库存 + 前五大客户/供应商 + 研发/员工 + MD&A + 风险因素原文 + 审计意见。
- 公告：近 24 个月全部公告筛重大事项，形成时间轴（日期/类型/要点/利好利空/强度/链接）；资本动作向前追溯 3-5 年。
- 官网：公司简介/管理层/产品技术/生产基地/投资者关系/新闻/资质，记录 URL+访问日期，与年报/公告交叉验证，冲突以年报/公告为准。
- 报告必设「📚 一手资料与经营复盘」独立章节：5年财务+经营表、3年分业务/地区表、公告时间轴、官网核对、一手与二手差异、来源清单。
- 缺失项标注“未获取”并说明替代来源；禁止编造或用“数据暂不可得”跳过；关键数据 ≥2 源。
- 与既有模块 3a（最近两季单季）、8（近5年财务）、13（公告-股价印证）联动。

关联：[[tech-theme-company-analysis]]、[[moat-analysis-mandatory]]、[[report-cross-validation-rule]]、[[holdings-context-for-reports]]
