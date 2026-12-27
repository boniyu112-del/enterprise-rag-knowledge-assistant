# V0.2.0 实施计划｜设计已批准

从 v0.1.0-offline-baseline（aaa8074）分支开发。先让一个问题完整走通，再补对照、负例和界面。复用现有 loader、chunking、retrieval 与冻结标准库回归。Chroma 本地单机足以演示持久化和删除，直接使用官方 SDK，暂不引入编排框架、远端向量服务或第二个生成评委。

## 环境证据

本机独立 CPython 3.13.14 AMD64，Windows。以下为本轮 PyPI JSON 查询的候选，均有非撤回发行 Wheel。链接指向具体版本。Windows 环境已按哈希锁安装及离线验证，账号和真实模型未验证。

| 用途 | 候选 | Requires-Python / Wheel |
|---|---|---|
| 模型 SDK | [openai 3.76.1](https://pypi.org/project/openai/3.76.1/) | >=3.10，py3-none-any |
| 本地索引 | [chromadb 1.5.9](https://pypi.org/project/chromadb/1.5.9/) | >=3.9，cp39-abi3-win_amd64 |
| API | [fastapi 0.168.5](https://pypi.org/project/fastapi/0.168.5/)、[uvicorn 0.58.0](https://pypi.org/project/uvicorn/0.58.0/) | 均 >=3.11，通用 |
| 契约 | [pydantic 2.14.4](https://pypi.org/project/pydantic/2.14.4/) | >=3.10，通用 |
| UI | [streamlit 1.69.0](https://pypi.org/project/streamlit/1.69.0/) | >=3.11，通用 |

- Pydantic 交集为 >=2.9,<3。Chroma 要求 httpx>=0.27，当前 OpenAI SDK 声明 httpx2>=2.12,<3，是不同发行包。已见 httpx2 2.18.2 通用 Wheel。抽查 onnxruntime 1.32.0、grpcio 1.86.1、numpy 2.5.5 有 cp313 Windows Wheel，tokenizers 1.0.1 有 cp311-abi3。不能据此认定所有传递依赖兼容。
- Streamlit 要求 pyarrow>=12,<27,!=25.0.0，排除 27.0.0。候选 [26.0.0](https://pypi.org/project/pyarrow/26.0.0/) 有 cp313-win_amd64。本轮使用独立 3.13 环境，官方 PyPI、仅 Wheel、先 dry-run，生成带 SHA-256 的平台锁，检查冲突、漏洞、pip check 和无网络导入。失败时先隔离 UI 环境，禁止修改基线解释器。Linux 单独解析。拒绝运行期自动下载和遥测。
- [Chroma 集合](https://docs.trychroma.com/docs/collections/manage-collections)与[距离设置](https://docs.trychroma.com/docs/collections/configure)、[结构化输出](https://developers.openai.com/api/docs/guides/structured-outputs)、[FastAPI 请求](https://fastapi.tiangolo.com/tutorial/body/)、[Streamlit 表单](https://docs.streamlit.io/develop/api-reference/execution-flow/st.form)作为实施依据。SDK 请求结构及本地离线行为已有验证，模型访问权限未验证。

## 费用和数据门禁

按标准美元价每百万 token 估算，不计缓存优惠、税费和其他服务。调用前重核价格及账号权限，模型不可用不自动换型。

| 项目 | 输入 | 输出 |
|---|---:|---:|
| [text-embedding-3-small](https://developers.openai.com/api/docs/models/text-embedding-3-small)，[1536 维](https://developers.openai.com/api/docs/guides/embeddings) | $0.02 | — |
| [GPT-5.4 mini](https://developers.openai.com/api/docs/models/gpt-5.4-mini) | $0.75 | $4.50 |

示例假设：一次索引 10,000 token，$0.0002。一次问题嵌入 100、生成输入 2,000、计费输出 400（含推理）共 $0.003302。一次索引加 100 次同规模问答约 $0.3304。实际按 usage 计，不是实测值或费用保证。

建议首轮硬上限 $1、最多 50 次生成、100 次问题嵌入、一次完整索引，先到即停。默认上限 $0。生成输入上限 4,000 token（含指令与 schema），max_output_tokens=800，问题嵌入最多 512 token，索引合计最多 50,000 token。调用前使用已验证的计数器与保守上界，不能估算即拒绝。单进程串行预留，持久记录本次审批额度与实际用量，重启不重置，超时保留预留，禁止 SDK 自动重试。每次请求超时 30 秒，预算外操作须重批。

- 仅明确例外批准后，向 OpenAI 官方端点提交白名单合成块正文、已批准的合成问题及必要固定指令和临时证据 ID。真实演示只选预审问题，任意输入仅在本地运行。索引全量外发与问答片段外发分别列明。不得发送本地路径、身份、日志、原始文件附件或真实业务资料。
- 密钥仅由操作者注入后端或构建进程，禁止写入源码、配置、UI、日志和测试快照。日志只含请求 ID、模式、模型、计数、延迟与结果码。禁用调试追踪和使用统计。使用合成数据也须审批。[OpenAI 数据控制](https://developers.openai.com/api/docs/guides/your-data)说明默认滥用监控日志可能保留内容最长 30 天，store=false 不保证零留存。禁止后台工具及第三方转发。
- 回退：禁用模型开关，停止新增服务，隔离新索引，继续运行原标准库入口。不得删除历史证据或静默把关键词结果标为混合结果。

## 排期与 TDD

单人专注开发估算，含测试及一次修正，不含审批、账户开通或平台兼容性阻塞。A 3–4 h，B 5–7 h，C 4–6 h，D 5–7 h，E 4–6 h，F 3–5 h，合计 24–35 h（约 3–5 个工作日）。A–D 可先展示真实引证问答，需完成联网审批。每任务先冻结预期并取得行为 RED，再最小 GREEN、重构与相关回归。只在最终封版或公共边界变化时跑完整基线。记录命令、失败原因、结果、成本与限制于一份验收记录，不重复编写阶段报告。

## 本地运行（Windows，项目根目录）

已锁定 [Windows CPython 3.13 依赖](../../requirements/v02/win-amd64-py313.lock)。初始解析用 [direct.in](../../requirements/v02/direct.in)。虚拟环境独立于旧基线。当前安装无需重装。

~~~powershell
.\.venv-rag\Scripts\python.exe -B -m semantic_rag.demo
~~~

打开 http://127.0.0.1:8501 后用 recovery checklist 或 最小权限 测试，再试 satellite telemetry。API 端口由启动器分配，UI 用进程间临时令牌连接。Ctrl+C 停止。演示持久目录为用户主目录下的 .rag-lab/v02-offline，仅运行一个实例。UI 只显示模拟答案。禁止填入真实数据或密钥。
