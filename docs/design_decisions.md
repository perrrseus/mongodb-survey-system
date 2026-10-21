# 设计决策

以下是本阶段由人工需求明确确认、实现中遵守的决定：

- `username` 区分大小写，仅建立唯一索引，不引入邮箱或角色。
- 只使用 `users`、`surveys`、`responses` 三个核心 collection。
- questions、options 与 jump_rules 均嵌入 survey；response 独立存储。
- question 与 option 使用后端生成的稳定 `question_id` / `option_id`，不引用数组下标或显示文本。
- 填空能力明确分为 `text` 与 `number` 两类。
- 跳转规则只允许向后，按数组顺序取第一条命中规则，不实现通用表达式引擎。
- 匿名是业务匿名：系统仍保存 `respondent_id`，创建者侧统计不展示身份。
- 不创建 statistics collection；统计通过 responses 的 MongoDB Aggregation Pipeline 实时产生。
- 发布通过独立接口完成完整校验；发布后冻结问卷结构和 deadline。
- 重复提交只做普通后端查询检查，不引入事务、锁或复杂并发机制。
- 认证使用 Flask Session + Cookie，不使用 JWT。
- closed 是终态；deadline 到期只在访问和提交时动态判断，不改写 status。

