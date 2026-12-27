# Enterprise RAG Knowledge Assistant 离线关键词检索技术规格

版本 0.1 · SDD 设计评审稿 · 对应 PRD 第 2 阶段的 FR-01 至 FR-05 检索部分

本次只定义规格。后续实现使用 Python 3.13 标准库和 unittest，在断网环境中只读本地合成语料。输出可核验的原文，不生成答案。以下模块名和签名是设计约定，本阶段不创建对应文件。

## 1. 调用流程与模块边界

每次请求依次校验输入、确定可信语料范围、加载文档、切分、逐块评分、排序截断、组装结果。校验失败不得访问语料。仅加载模块接触文件系统。无网络、持久索引或跨请求缓存。

| 模块 | 公开签名 | 职责 |
| --- | --- | --- |
| models | 下节定义的值对象，无公开函数 | 使用标准库冻结数据类和元组保存内部记录 |
| contract | `parse_request(payload: str) -> SearchRequest` | 解析单个 JSON 文本，执行结构和参数校验 |
| loader | `load_documents(root: Path) -> LoadReport` | 核验可信根、递归加载、收集文件诊断 |
| chunking | `split_document(document: Document, *, chunk_size: int = 500, chunk_overlap: int = 0) -> tuple[Chunk, ...]` | 依据原文位置切分 |
| retrieval | `parse_keywords(query: str) -> tuple[str, ...]` | 分词、大小写折叠、稳定去重 |
| retrieval | `score_chunk(chunk: Chunk, keywords: tuple[str, ...]) -> int` | 计算不同命中词数 |
| retrieval | `rank_chunks(chunks: Iterable[Chunk], keywords: tuple[str, ...], *, top_k: int = 3) -> tuple[Hit, ...]` | 过滤、排序和截断 |
| service | `search(request: SearchRequest, *, root: Path) -> SearchResponse` | 复核类型化输入，协调各模块并转换预期错误 |
| contract | `search_json(payload: str, *, root: Path) -> str` | 本地入口，解析请求并序列化统一响应 |

Path 来自 pathlib，Iterable 来自 collections.abc。root 由可信调用方传入且须符合第 3 节，查询者不能指定。底层参数错误抛出携带第 6 节错误码的 RequestError（ValueError 子类），根目录失败抛出 CorpusError。两个搜索入口将预期错误转换为响应。单文件错误进入诊断。不得用宽泛捕获将程序缺陷转换为空结果。

## 2. 数据模型与 JSON 契约

| 类型 | 必填字段与类型 |
| --- | --- |
| SearchRequest | query: str，top_k: int = 3，chunk_size: int = 500，chunk_overlap: int = 0。只有 query 无默认值 |
| Document | path: str，text: str，分别为相对路径和解码后的完整正文 |
| Issue | path: str，code: str，表示被跳过的文件或子目录及原因 |
| LoadReport | documents: tuple[Document, ...]，issues: tuple[Issue, ...] |
| Chunk | path: str，chunk_id: int，start_char: int，end_char: int，start_line: int，end_line: int，text: str |
| Hit | score: int，source: Chunk |
| SearchResponse | status: str，code: str，message: str，results: tuple[Hit, ...]，issues: tuple[Issue, ...] |

外部仅接收一个 JSON 对象。字段名区分大小写，禁止重复键、额外字段、非有限数值和隐式类型转换。默认值只用于缺省字段。响应字段全部出现，元组编码为数组，整数编码为 JSON 整数，字符串保留 Unicode，交换字节时使用无 BOM 的 UTF-8。禁止输出绝对路径、异常堆栈及未命中文档正文。JSON 对象键顺序无语义，数组顺序有语义。

请求示例（可省略三个数值字段）

```json
{"query":"报销 发票 报销","top_k":3,"chunk_size":500,"chunk_overlap":0}
```

假设只有 A.md，第一行正文为“差旅报销需要发票”，响应为

```json
{
  "status":"ok","code":"OK","message":"",
  "results":[{
    "score":2,
    "source":{"path":"A.md","chunk_id":1,"start_char":0,"end_char":8,
              "start_line":1,"end_line":1,"text":"差旅报销需要发票"}
  }],
  "issues":[]
}
```

对上述语料查询“育儿假”的响应为

```json
{"status":"no_match","code":"NO_MATCH","message":"证据不足，未找到相关资料。","results":[],"issues":[]}
```

唯一候选文件解码失败时的响应为

```json
{"status":"load_error","code":"LOAD_FAILED","message":"知识库加载失败。","results":[],"issues":[{"path":"A.md","code":"INVALID_UTF8"}]}
```

## 3. 语料边界与加载规则（FR-01）

1. 建议固定项目内专用目录 data/synthetic，基准项目路径由可信应用位置确定，不依赖当前工作目录。只准使用经确认的合成文档，禁止扫描整个项目、其他项目、真实资料和密钥文件。扩展名无法证明数据来源，入库前须核实语料。测试使用隔离的临时项目根模拟同样布局。
2. root 必须为与指定目录一致的本地绝对路径。拒绝父级跳转、网络共享、设备路径和其他根。逐级核验路径，拒绝符号链接、目录联接和其他重解析点，不跟随链接遍历。严格解析后按路径组件验证范围，不使用字符串前缀判断。打开前再次检查候选为根内普通文件，拒绝多硬链接文件和特殊文件。不能确认安全时拒绝读取。根违规终止请求，子项违规记 UNSAFE_PATH 并跳过，不显示链接目标。
3. 递归枚举，扩展名按大小写不敏感匹配 .txt 和 .md，忽略其他格式且不读取其内容。路径以语料根为基准，使用 / 连接，保留原名大小写。文档按路径的 Unicode 码点升序处理，诊断按路径、错误码升序排列。Markdown 按原文处理，保留标记，不访问链接、不执行指令。
4. 读取字节后严格按 utf-8-sig 解码，只去掉开头一个 UTF-8 BOM。保留其余字符及 CRLF、LF、CR。禁止替换非法字节或回退到其他编码。解码失败记 INVALID_UTF8，读取或子目录枚举失败记 READ_ERROR，零字节、仅 BOM 或全为空白记 EMPTY_DOCUMENT。每个失败项记录一个 Issue，继续处理其余项。
5. 至少一个有效文档即可检索，保留全部诊断，结果仅覆盖已加载资料。无有效文档时按第 6 节区分空库和加载失败。日志仅记录相对路径和原因码。

## 4. 段落、块与来源坐标（FR-02、FR-04）

- 基准字符串 S 是移除起始 BOM 后未经改写的正文。按 Python str 的 Unicode 码点计数，中文、英文和单码点 emoji 各占一位。组合字符可能占多位。偏移量不按字节、UTF-16 单元或显示宽度计。
- CRLF 作为一次换行，占两个字符位置。单独 CR 或 LF 各作为一次换行。行号从 1 开始，换行符归前一行。空行或仅含 Unicode 空白的行分隔段落。每段从首个非空行行首到最后一个非空行行尾，排除末尾换行，保留行内首尾空格与段内原始换行。不同段不合并。
- 对段落区间 [a,b) 依次取 [a+i×L, min(a+(i+1)×L,b))，i 从 0 起，起点小于 b，L 为 chunk_size。默认 500，重叠固定 0。严格按位置切分，允许边界落在组合序列或 CRLF 中间。纯空白子块跳过，不产生空结果块。每个非空白字符恰好属于一个块。
- 每个文件的 chunk_id 按保留块顺序从 1 连续编号。字符偏移从 0 开始，左闭右开。text 必须等于 S[start_char:end_char]。start_line 和 end_line 分别定位首字符与 end_char−1 所在行，两端均包含。用原文坐标计算行号，匹配用的转换文本不得用于定位。
- 示例原文为 JSON 字符串 `"甲\r\n乙\r\n\r\n丙"`。第 1 块为 [0,4)，第 1 至 2 行。第 2 块为 [8,9)，第 4 行。来源仅对相同文档版本和切分参数有效。

## 5. 查询、评分与 Top-K（FR-03）

1. 使用 str.split() 的 Unicode 空白规则拆分。连续空白不产生空词。每词执行 str.casefold()，按折叠后的值去重，保留首次出现顺序。中文连续短语作为整体，不做中文分词、停用词过滤、标点剥离、正则解释或同义词扩展。
2. 仅对匹配副本执行相同的 casefold()，实现英文大小写不敏感。该规则也适用于其他 Unicode 字母。无 NFC、NFKC 或全半角转换。不同组合形式可能无法互相命中。拒绝查询中的孤立代理码点。
3. 设 Q 为去重词集合，F(c) 为块 c 正文的折叠副本。**score(c) = Σ(q ∈ Q) 𝟙[q 是 F(c) 的连续子串]**。每个不同词最多贡献 1 分，允许部分词命中。不同词即使相互包含也独立计分。文档内重复出现不增加分数。只匹配块内正文，不匹配路径或跨块拼接内容。
4. 丢弃零分块，按 (-score, path, chunk_id) 升序排序。路径按原始相对路径的码点序，块号按整数序。取前 K 个块，默认 K=3，不足 K 不补齐，同分也不得超过 K。同一文件可返回多个块。

## 6. 异常及状态契约（FR-01、FR-03、FR-05）

以下顺序决定首个错误。只有 ok 可带非空 results。输入错误及根目录错误的 issues 为空。其他响应保留加载诊断，即使部分文件失败也不改变无匹配提示。

| 条件 | status / code | message |
| --- | --- | --- |
| JSON 语法错误、重复键、非有限数值或输入不是文本 | invalid_request / INVALID_JSON | 请输入有效的 JSON。 |
| 顶层非对象或有未知字段 | invalid_request / INVALID_REQUEST | 请求结构无效。 |
| query 缺失、非字符串或含孤立代理码点 | invalid_request / INVALID_QUERY | 查询必须是有效的 Unicode 字符串。 |
| 空字符串或全空白 | invalid_request / EMPTY_QUERY | 请输入查询关键词。 |
| top_k 非正整数或类型错误 | invalid_request / INVALID_TOP_K | top_k 必须为正整数。 |
| chunk_size 非正整数或类型错误 | invalid_request / INVALID_CHUNK_SIZE | chunk_size 必须为正整数。 |
| chunk_overlap 非整数或不等于 0 | invalid_request / INVALID_OVERLAP | chunk_overlap 必须为整数 0。 |
| 根越界或命中禁止路径规则 | load_error / UNSAFE_ROOT | 知识库路径不安全。 |
| 根不存在、非目录或不可访问 | load_error / ROOT_UNAVAILABLE | 知识库目录不可用。 |
| 无有效文档，存在解码、读取或安全错误 | load_error / LOAD_FAILED | 知识库加载失败。 |
| 无候选或只有空文档，无其他失败 | load_error / EMPTY_CORPUS | 知识库中没有可用文档。 |
| 有有效文档，所有块均为零分 | no_match / NO_MATCH | 证据不足，未找到相关资料。 |
| 存在正分块 | ok / OK | 空字符串 |

整数参数排除布尔值、浮点数、数值字符串和 null。直接调用底层函数时同样校验自身参数，空关键词序列按 EMPTY_QUERY 处理。无匹配时禁止凭空补充答案或来源。

## 7. 需求与计划验收用例

后续获准实现时，使用 unittest、临时目录和本地合成文本，先验证测试因目标行为缺失而失败，再最小实现并回归。以下均为待执行场景。

| 用例 | 需求 | 输入与预期 |
| --- | --- | --- |
| T01 | FR-01 | 嵌套目录内 TXT、.Md、含 BOM 文件成功加载，Markdown 标记不变，PDF 跳过。 |
| T02 | FR-01、NFR-05 | 好文件与非法 UTF-8、拒读文件、空白文件并存。好文件可检索，三项诊断路径及原因正确。 |
| T03 | FR-01、FR-05 | 空目录、仅空文件得到 EMPTY_CORPUS。全部损坏得到 LOAD_FAILED。根缺失得到 ROOT_UNAVAILABLE。均不得返回 NO_MATCH。 |
| T04 | FR-02 | 单段 499、500、501、1000 个非空白字符依次产生 1、1、2、2 块。501 的两块区间为 [0,500)、[500,501)。 |
| T05 | FR-02、FR-04 | 核对第 4 节混合行示例，另测单 CR、LF、空白行、缩进、emoji、组合字符及切在 CRLF 中间。逐块回切原文并核验行号，非空白正文无遗漏或重复。 |
| T06 | FR-03 | A.md 为“差旅报销需要发票”，B.txt 为“报销流程”。查询“报销 发票”得 A=2、B=1。K=1 只返回 A，K=2 返回两者。 |
| T07 | FR-03 | 查询“RAG rag　报销 报销”，正文“Rag RAG 报销报销”得 2。查询“报销流程”不命中“报销的流程”。 |
| T08 | FR-03、NFR-02 | 多于三个同分块，含 A.md 的第 2、10 块和 B.txt。默认只取前三，A 在 B 前，2 在 10 前。打乱枚举顺序运行三次结果与来源一致。 |
| T09 | FR-03、FR-05 | T06 语料查询“育儿假”返回 NO_MATCH、空列表和逐字一致的提示。另测部分文件损坏仍保留诊断。 |
| T10 | FR-03 | 缺少 query、null、空串、全空白、孤立代理码点按第 6 节报错，不扫描目录。 |
| T11 | FR-02、FR-03 | K 和块长分别传入 0、负数、布尔、浮点或字符串，重叠传入非零或 false。核对错误码与多错误优先级。 |
| T12 | FR-01、NFR-04 | 越界根、同前缀兄弟目录、父级跳转、外链、目录联接及硬链接不得读取目标。正文指令和 Markdown 链接不触发操作。 |
| T13 | FR-03、FR-04、FR-05 | 核对第 2 节 JSON 示例、默认参数、重复键和未知字段。响应不含绝对路径，原文大小写不变。 |
| T14 | FR-03、FR-04 | 关键词跨块时不命中。查询“报销 销”命中“报销”得 2。组合与预组字符不自动等同。 |

验收时在无第三方依赖、断网的 Python 3.13 环境运行全套测试（NFR-01）。对全部命中回查原文和来源，无匹配预设用例须全部符合提示契约（NFR-03）。记录未执行或受平台限制的场景，不得计为通过。针对 NFR-06，后续固定合成标注集，以返回的相关块数除以全部标注相关块数计算每个有相关块查询的 Recall@K，分别记录无匹配表现、端到端延迟及运行环境。性能阈值待定。

## 8. 局限、扩展与评审事项

- 逐次读入并扫描语料，适合小规模本地实验。子串可能误命中，零重叠可能漏掉跨界词，不能判断语义、证据冲突或回答是否充分。路径检查以受控静态目录为前提，不覆盖并发恶意替换文件的场景。
- FR-06、FR-07 后续可消费 Chunk，另外记录文档版本、模型版本、维度和向量索引映射。FR-08 可在独立检索通道间按同版本来源去重融合，保留各自评分语义。FR-09 可消费已验证的 Hit 和证据状态，无命中跳过生成，证据不足时禁止编造。以上仅为扩展边界，不引入实现、占位依赖或模型调用。
- FR-10 至 FR-13 的接口、容器及 CI 留待独立阶段。本 JSON 契约仅供本地调用。
- 评审建议确认专用目录 data/synthetic、块号从 1 开始与字符偏移从 0 开始的约定、空库的独立状态及质量评估规模。已确认的默认参数见第 2 节。
