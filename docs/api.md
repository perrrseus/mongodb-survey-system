# API 说明

所有请求和响应均使用 JSON；成功响应形如 `{"ok": true, "data": ...}`，失败响应包含 `error`，发布校验失败还包含 `errors` 数组。管理接口和填写接口都要求 Session 登录。

## 认证

| 方法 | 路径 | 说明 |
|---|---|---|
| POST | `/api/auth/register` | 注册并登录；`username` 区分大小写，密码至少 6 位 |
| POST | `/api/auth/login` | 登录并建立 Session |
| POST | `/api/auth/logout` | 清除 Session |

## 问卷与题目

| 方法 | 路径 | 说明 |
|---|---|---|
| POST/GET | `/api/surveys` | 创建问卷 / 列出当前用户问卷 |
| GET/PUT | `/api/surveys/{id}` | 查看 / 修改自己的 draft 基本信息 |
| POST | `/api/surveys/{id}/publish` | 完整校验后发布 |
| POST | `/api/surveys/{id}/close` | 将 published 问卷关闭 |
| POST | `/api/surveys/{id}/questions` | 添加嵌入式题目 |
| PUT/DELETE | `/api/surveys/{id}/questions/{qid}` | 修改 / 删除题目 |
| PUT | `/api/surveys/{id}/questions/order` | 按完整 `question_ids` 数组重排 |

删除被 jump rule 引用的题目会被拒绝。普通 PUT 不能改变 status 或 questions，发布后所有结构修改被拒绝。

## 填写与统计

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/public/surveys/{public_id}` | 返回填写所需的最小问卷数据 |
| POST | `/api/public/surveys/{public_id}/responses` | 后端重算路径并提交完整 response |
| GET | `/api/surveys/{id}/statistics` | 创建者获取整份问卷统计 |
| GET | `/api/surveys/{id}/questions/{qid}/statistics` | 创建者获取单题统计 |

提交 body 示例：

```json
{"answers": [{"question_id": "q_xxx", "value": "opt_xxx"}, {"question_id": "q_yyy", "value": 20}]}
```

