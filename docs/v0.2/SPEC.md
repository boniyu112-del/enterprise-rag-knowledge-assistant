# V0.2.0 增量规格｜已批准，A–E 离线版

## 数据流与所有权

~~~mermaid
flowchart LR
    UI[Streamlit] --> API[FastAPI]
    API --> S[Query service]
    D[Synthetic documents] --> L[Trusted loader and chunker]
    L --> K[Keyword ranking]
    L --> I[Index builder]
    I --> E[OpenAI embeddings]
    E --> V[Local Chroma]
    S --> K
    S --> Q[Query embedding]
    Q --> V
    K --> R[Rank fusion]
    V --> R
    R --> G[Evidence gate]
    G -->|Sufficient| M[OpenAI Responses]
    M --> C[Citation checks]
    G -->|Insufficient| X[Abstain]
    C --> API
    X --> API
~~~

Index builder 指独立于请求的批处理，真实文档向量化需要联网授权。图中两个向量入口共用同一编码器配置。FastAPI 单 worker 持有本地索引；构建时停用读取进程。Streamlit 仅向固定回环地址发请求，不持有模型凭据。新代码置于独立包 semantic_rag，单向调用基线。禁止向原模块引入第三方导入或修改原 JSON 契约。

## 索引协议

- 用现有 loader.load_documents 和 chunking.split_document 读取固定根，默认 500 字符、零重叠。沿用路径拒绝、BOM、原始换行、空白处理和行号。构建遇到诊断或空库时中止，旧索引保留但不得冒充当前数据。
- 候选 OpenAI text-embedding-3-small，显式 1536 维。校验响应索引与输入一一对应、向量非零且均为有限实数。记录请求及返回模型 ID、维度、编码配置版本；别名无不可变版本保证，编码器变更须整库重建。禁止跨模型比较。
- Chroma PersistentClient 仅本机私有、仓库外数据目录，禁用默认 embedding_function，显式传 embeddings / query_embeddings，HNSW 距离指定 cosine。禁止隐式下载和遥测，离线验证网络拦截。库内存向量及必要元数据，展示正文从当前本地快照取。
- 快照指纹用排序后的相对路径、原始文件 SHA-256、切分配置和编码配置的规范 JSON 计算。唯一块键为相对路径与数字 chunk_id 的规范 JSON 摘要。记录原文哈希、半开字符区间和闭合行区间。单写者按新快照创建集合，复用同配置同内容向量，upsert 后校验键集、计数和重启查询，再原子替换活动清单。删除通过新集合剔除旧键。失败丢弃未发布状态，恢复仅切换到与当前语料一致的快照。重跑相同指纹不写入。检索前核对快照，过期、缺失或损坏返回 INDEX_NOT_READY，不自动重建或降级。

## 检索与问答

1. 先校验输入。keyword 复用 parse_keywords、rank_chunks，单独模式保留原正分排序。semantic 取余弦相似度 1−distance。每路最多 10 个候选，语义低于阈值先剔除。阈值用独立开发样例校准并冻结，记录配置，未配置时禁用语义模式。禁止在验收集上调参。
2. hybrid 按块键合并，RRF = Σ 1/(60 + rank)，排名从 1 开始，缺席贡献 0。按融合分降序、相对路径升序、数字块号升序截取 K。保留原始关键词分、语义相似度、各路排名及最终分。融合分只用于排序。回切正文及坐标失败则阻断。无候选直接 NO_MATCH。无匹配、证据不足、冲突或注入风险均在生成前终止，生成次数必须为零。查询 Embedding 单独统计与计费；文档索引另计。若调用后才发现伪引文，记录已调用并拒绝输出，不能虚报零调用。
3. ask 最多提交 3 个已核实块，编号 S1–S3。固定开发者指令，问题与证据以独立、转义的结构化用户数据输入。禁止工具、URL 抓取、指令拼接及跨轮状态。输入含伪角色、隐藏指令或索取秘密时按不可信数据处理，不能证明安全时拒答。不得把提示词当作唯一防线。
4. 候选 gpt-5.4-mini-2026-03-17，Responses API，store=false，严格结构化输出。顶层仅允许 decision、claims、reason 三个必填字段；每条 claim 含 text 和非空 evidence 数组，每个元素包含 id、quote。decision 为 answer 或 abstain；reason 为 supported、missing、conflict 或 unsafe。拒答时 claims 为空。模型不得指定路径、行号或链接。
5. 服务端只接受当次 ID 及逐字存在的非空引文，逐条验证，来源由本地映射生成。关键事实缺失、冲突、无法验证的数字或引用、模型拒绝及不完整回复均不得显示草稿。明确缺口或冲突，拒绝无据回答。引文存在不能证明语义支持，逐事实人工核验作为发布门禁。输出以纯文本展示，不渲染外部资源或执行 Markdown。

## 本机接口

- POST /v2/search 和 /v2/ask，共用严格 JSON 对象。示例 `{"query":"recovery checklist","mode":"hybrid","top_k":3}`。query 去空白后 1–500 个 Unicode 字符，mode 取 keyword、semantic、hybrid，默认 hybrid。top_k 为严格整数 1–3，默认 3。拒绝额外字段、重复键、非法 Unicode、非有限值和布尔整数。请求体上限 8 KiB。GET /health 仅报就绪状态，零模型调用。
- 响应含 status、code、message、results、claims、generation_called。results 含本次 ID、原文块及来源坐标、两路排名与得分，缺席为 null。search 永不生成。ask 仅返回通过校验的 claims。无匹配返回 HTTP 200、no_match、NO_MATCH、“证据不足，未找到相关资料。”及空数组。证据缺口或冲突返回 200、insufficient、MISSING_EVIDENCE 或 CONFLICT。成功 200、ok、OK。
- 依次检查请求、授权、语料与索引、费用、检索、生成和引用。非法参数 422，未授权 403，预算耗尽 429，索引不可用 503，上游无效响应 502，超时 504。异常只返回稳定错误码和请求 ID，不回显密钥、原文或栈。依赖失败不得报无匹配。
- 两个服务仅绑定 127.0.0.1，限制 Host，禁开放 CORS。API 采用进程间短时随机令牌，浏览器不接触服务密钥。表单显式提交，按请求 ID 与载荷摘要防重，重复渲染零调用。无自动重试、流式输出或持久聊天记录。

## A–E 离线实现范围

- 启动器只能选择 Fake。词表与确定性哈希残差构造测试向量，0.55 为替身的演示阈值，不可用于真实模型。OpenAI SDK 仅通过内存 MockTransport 和保留的 .invalid 地址测试，未提供联网工厂。模拟调用分别按 document / query / generation 计数，真实费用恒为零。
- 演示问答采用保守抽取策略。只接受唯一、题头匹配且正文有内容的候选，返回经逐字核验的完整片段；更多候选按潜在冲突拒答。此限制会误拒有效问题。非法引用、风险指令和未知占位内容均不显示答案。规则不能证明开放域语义充分性。真实模型阈值、外发授权、预算持久化、完整费用核算和人工语义核验留待联网阶段。
- 绑定回环地址。一次会话内 API 缓存最近 128 个成功请求，按请求 ID 与载荷去重，ID 冲突 409，超限 413。历史快照留在本地，更新通过切换活动清单生效。离线问答不提供任意文件入口。
