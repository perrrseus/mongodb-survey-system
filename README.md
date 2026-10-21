# MongoDB Survey System

“数据管理系统大作业 1”第一阶段项目：使用 Flask、PyMongo 与 MongoDB 实现的简化在线问卷系统。重点是 MongoDB 数据建模、问卷生命周期、动态跳转、后端校验、聚合统计和自动化测试；前端采用 Jinja2 与原生 JavaScript。

## 环境要求

- Python 3.11+（当前开发环境为 3.13）
- MongoDB 7/8
- 可选：`mongosh`，用于执行 collection validator 初始化脚本

## 安装与配置

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

支持环境变量 `MONGO_URI`（默认 `mongodb://localhost:27017`）、`MONGO_DB_NAME`（默认 `mongodb_survey_system`）与 `SECRET_KEY`。默认 Session 密钥只适合本地开发。密码通过 bcrypt 哈希，数据库不存储明文密码。

## 初始化 MongoDB

先启动 MongoDB，再执行：

```powershell
mongosh mongodb_survey_system schemas/mongo_validators.js
```

脚本创建/更新三个 collection 的基础 validator，并建立 `users.username` 唯一索引、`surveys.public_id` 唯一索引、`surveys.creator_id`、`responses.survey_id` 及 `responses(survey_id, respondent_id)` 普通索引。应用也会幂等确保索引存在，但 validator 需要运行上述脚本。

## 运行系统与测试

```powershell
python app.py
pytest -q
```

浏览器访问 `http://127.0.0.1:5000`。测试使用 mongomock 隔离数据，不会改写本地 MongoDB。

## 三个 collection 与核心 schema

- `users`：`_id`、区分大小写且唯一的 `username`、bcrypt `password_hash`、`created_at`。
- `surveys`：创建者、基本信息、`draft -> published -> closed` 状态、填写开关、deadline、稳定 public_id，以及嵌入的 `questions[]`。题型为 single_choice、multiple_choice、text、number；option 和 jump rule 继续嵌入。
- `responses`：每次成功提交一个 document，包含 survey_id、系统内部的 respondent_id、实际路径中已回答的 answers 与 submitted_at。答案只引用稳定 ID，数字保持 MongoDB 数字类型。

不创建 statistics collection；统计通过 responses 的 Aggregation Pipeline 实时产生。

## 核心业务规则

- draft 可暂存不完整题目；发布时统一严格校验，发布后结构与 deadline 冻结。
- jump rule 只允许向后，按数组顺序取首条命中规则。
- 提交时后端重新计算合法路径，拒绝夹带被跳过题目的答案；required 仅约束实际经过的问题。
- deadline 只动态判断，不自动修改 status；closed 不可重新打开。
- allow_anonymous 不移除内部 respondent_id，统计接口不返回填写者身份。
- 重复提交采用课程范围内的普通后端查询检查。

## 页面与 API

页面包括注册/登录、我的问卷、问卷编辑器、填写页和统计页。编辑器可修改基本信息、配置四类题目、validation 和 jump_rules，并可删除、调整顺序、发布和关闭。

API 覆盖认证、问卷 CRUD、独立发布/关闭、题目操作、填写提交及整卷/单题统计。完整约定见 [docs/api.md](docs/api.md)，设计依据见 [docs/design_decisions.md](docs/design_decisions.md)，真实 AI 使用记录见 [docs/ai_log.md](docs/ai_log.md)。

