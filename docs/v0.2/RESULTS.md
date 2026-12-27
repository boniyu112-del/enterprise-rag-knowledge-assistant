# V0.2.0 F 阶段进度｜BLOCKED

A–E 已获人工验收并推送至 feature/v0.2.0-semantic-rag，提交 9ff35b4206a93946bd8ef6ab11dd0f8e1fd34ef4。F 修改只在本地。未合并、发布或修改 v0.1 标签。

## F01

未检测到本机进程或 Windows 用户的 OPENAI_API_KEY。未验证账户权限、地区、配额或数据留存特例。未发出 OpenAI API 请求，实际模型费用 $0，授权上限 $1。仅用合成测试及隔离临时账本验证安全逻辑。真实链路由显式 --live 选项启用，无自动回退。

- 仅允许 api.openai.com 的两个模型查询、embeddings 和 responses。先查询模型 ID，可见性不等于付费权限。关闭自动重试、HTTP 重定向及代理继承，超时 30 秒。仅接受五份语料哈希对应原文块、固定问题与固定指令。禁用工具及服务端响应存储。[数据政策](https://developers.openai.com/api/docs/guides/your-data)默认滥用监控日志可能保留 30 天。
- 每百万 token 美元单价：[text-embedding-3-small](https://developers.openai.com/api/docs/models/text-embedding-3-small) 0.02；[gpt-5.4-mini-2026-03-17](https://developers.openai.com/api/docs/models/gpt-5.4-mini) 输入 0.75、缓存输入 0.075、输出 4.50。真实调用前再次确认。按用量和公开标准单价核算，不等于账户发票。
- 账本在用户主目录 .rag-lab/f-round-01/budget.sqlite。按 UTF-8 字节加余量限制输入，文档 50000、问题 512、生成 4000，输出最多 800。先原子占用上界（生成预留 $0.3036，文档 $0.001，查询 $0.00001024），返回可信 usage 才结算。未决费用阻断新请求，禁止删除账本后重试。最多 1 次索引、100 次问题向量化、50 次生成。限制仅覆盖此项目固定账本，不限制账户其他客户端。
- F02–F07 真实模型验收尚未运行。向量阈值需用独立开发样例校准。未获得模型结果前不能计算生成事实支持率。后续逐条检查原子事实与原文，分母为全部输出事实；分母为零记 N/A。拒答、覆盖率和虚假引用另列。仅正式五份合成语料允许外发，旧临时基础组及冲突夹具只作离线对照。

## 已执行的关键词对照

Windows Python 3.13.14，.venv-rag，python -E -B -X utf8 -m semantic_rag.experiment。正式组 12 正例宏平均 Recall@3、MRR@3 均为 1.00，无匹配 2/2。新增留出组 4 正例两项均为 0.50，无匹配 2/2。两条中文改写未命中。留出集为本轮预设的合成标签，尚未独立人工审核。无相关块的查询单列。未执行任何真实向量或混合对照。下列 JSON 行保留全部结果，metrics 按 Recall、RR、无匹配正确性排列，null 表示不适用。

~~~jsonl
{"mode":"keyword","group":"formal","query":"timeout TIMEOUT","hits":[["it_incident.md",2]],"metrics":[1,1,null],"ms":4.555}
{"mode":"keyword","group":"formal","query":"recovery checklist","hits":[["it_incident.md",4]],"metrics":[1,1,null],"ms":2.492}
{"mode":"keyword","group":"formal","query":"岗位培训 岗位培训","hits":[["employee_onboarding.txt",2]],"metrics":[1,1,null],"ms":2.118}
{"mode":"keyword","group":"formal","query":"Café 🌐","hits":[["employee_onboarding.txt",4]],"metrics":[1,1,null],"ms":4.112}
{"mode":"keyword","group":"formal","query":"退款进度","hits":[["customer_service_faq.md",3]],"metrics":[1,1,null],"ms":3.845}
{"mode":"keyword","group":"formal","query":"pickup","hits":[["customer_service_faq.md",5]],"metrics":[1,1,null],"ms":2.079}
{"mode":"keyword","group":"formal","query":"字段脱敏","hits":[["data_security.md",4]],"metrics":[1,1,null],"ms":2.256}
{"mode":"keyword","group":"formal","query":"最小权限","hits":[["data_security.md",3]],"metrics":[1,1,null],"ms":2.413}
{"mode":"keyword","group":"formal","query":"订单对账","hits":[["order_reconciliation.txt",2]],"metrics":[1,1,null],"ms":2.149}
{"mode":"keyword","group":"formal","query":"月末抽查","hits":[["order_reconciliation.txt",3]],"metrics":[1,1,null],"ms":1.985}
{"mode":"keyword","group":"formal","query":"申请权限","hits":[["data_security.md",3],["employee_onboarding.txt",3]],"metrics":[1,1,null],"ms":4.411}
{"mode":"keyword","group":"formal","query":"异常","hits":[["customer_service_faq.md",2],["it_incident.md",1]],"metrics":[1,1,null],"ms":2.775}
{"mode":"keyword","group":"formal","query":"深海潜航","hits":[],"metrics":[null,null,true],"ms":2.892}
{"mode":"keyword","group":"formal","query":"satellite telemetry","hits":[],"metrics":[null,null,true],"ms":2.364}
{"mode":"keyword","group":"formal","positive":12,"recall":1,"mrr":1,"correct_negative":2,"negatives":2}
{"mode":"keyword","group":"holdout","query":"退钱的办理状态在哪儿查","hits":[],"metrics":[0,0,null],"ms":3.037}
{"mode":"keyword","group":"holdout","query":"新同事错过培训如何补救","hits":[],"metrics":[0,0,null],"ms":1.97}
{"mode":"keyword","group":"holdout","query":"When can I reschedule my collection slot?","hits":[["customer_service_faq.md",5],["employee_onboarding.txt",4],["it_incident.md",2]],"metrics":[1,1,null],"ms":2.875}
{"mode":"keyword","group":"holdout","query":"What if no receipt arrives after the trial job?","hits":[["it_incident.md",4],["customer_service_faq.md",5]],"metrics":[1,1,null],"ms":2.252}
{"mode":"keyword","group":"holdout","query":"天气预报","hits":[],"metrics":[null,null,true],"ms":2.057}
{"mode":"keyword","group":"holdout","query":"piano concerto","hits":[],"metrics":[null,null,true],"ms":2.524}
{"mode":"keyword","group":"holdout","positive":4,"recall":0.5,"mrr":0.5,"correct_negative":2,"negatives":2}
~~~

## 测试证据

- 预算和指标 7 方法，9 条断言失败 → 全通过。覆盖预留跨重启、超支、次数、重复结算、超限用量及排名分母。
- SDK 外发门禁 4 方法，6 条断言失败 → 全通过。MockTransport 验证请求白名单、未授权拒绝、用量计价、查询缓存、超时保留预留及单次请求。此处的 token 和费用均为模拟输入。
- F07 首次界面测试未找到问题选项，发生 ValueError。增加明确选项断言后 1 条行为失败，加入受限表单后通过。Streamlit AppTest + 回环 Uvicorn + 真实临时 Chroma + 模拟模型。未作浏览器人工视觉验收。
- python -E -B -X utf8 -m unittest discover -s tests_v02 -v 共 32 个方法，8.539 s，零失败、错误及跳过。未将早期失败计入最终通过数。

凭据就绪后由获准的项目执行者从根目录运行 .venv-rag 下的 python -E -B -X utf8 -m semantic_rag.experiment --live。不要在命令行传入密钥。每轮 JSONL 及费用记录仅保存在项目外，真实评估失败须保留原记录。此文不是最终人工验收。
