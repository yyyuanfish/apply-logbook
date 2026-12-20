# ApplyLogbook 求职跟进簿

[English](README.md) · [使用与排错指南](references/guide.zh-CN.md) · [AI 技能入口](SKILL.md) · [MIT 许可](LICENSE)

把找工作、准备材料、投递、查收回复和跟进面试放在同一张表里。点开公司就能回到原职位、查找相关邮件，看到谁回复了、下一步要做什么。

| 公司与职位 | 进度 | 回复 | 截止日期 | 下一步 |
| --- | --- | --- | --- | --- |
| 示例工作室 · 研究助理 | 面试 | 人工回复 | 5 月 8 日 | 确认面试时间 |
| 示例公司 · 分析员 | 已准备 | 未核实 | — | 检查动机信 |

以上均为虚构示例。投递成功、系统自动回执和招聘人员的回复分开记录。

## 一分钟试用

**让 AI 帮你设置**。把仓库交给能读文件的 AI，或者上传下面提到的说明文件，然后直接复制这段话。

> 请阅读 SKILL.md 和 references/guide.zh-CN.md。先告诉我你实际能使用哪些工具，把首次配置问题集中问我，允许跳过。用虚构岗位做一次本地演示。先不要投递、连接账号、发邮件、写入外部平台或创建定时任务。

**在电脑上运行**。从 GitHub 的 Code 菜单下载 ZIP 并解压，也可以复制 HTTPS 地址后用 Git 克隆。进入能看到 `SKILL.md` 的目录，打开终端。需要 Python 3.10 或更新版本。macOS 或 Linux 可把 `python` 换成 `python3`，Windows 可按安装版本改用 `py -3.10`。

```sh
python scripts/logbook.py demo --lang zh
```

用浏览器打开终端输出的 `index.html` 路径。点公司看详情，搜关键词或筛选进度。演示只在临时目录生成两条虚构记录，不接触真实台账。基础功能只用 Python 标准库。系统缺少时区数据库时可安装 `tzdata`。

满意后初始化自己的工作区。

```sh
python scripts/logbook.py init --lang zh
python scripts/logbook.py doctor
python scripts/logbook.py check
```

向导把答案保存在代码目录以外的私人文件夹。安装和初始化都不会自动开启定时任务。[跟着案例走完投递、回复和提醒](references/guide.zh-CN.md#walkthrough)。

## 不同 AI 怎么使用

| 使用环境 | 启动方式 |
| --- | --- |
| [Codex](https://developers.openai.com/codex/skills/) | 打开克隆目录，让它先读 `AGENTS.md` 和 `SKILL.md`。安装到兼容的技能目录后，可用 `$apply-logbook` 调用。 |
| [Claude Code](https://code.claude.com/docs/en/skills) | 将整个包放进 `~/.claude/skills/apply-logbook/` 后，用 `/apply-logbook` 调用。 |
| [Gemini CLI](https://geminicli.com/docs/cli/skills/) 或 [GitHub Copilot](https://docs.github.com/en/copilot/concepts/agents/about-agent-skills) | 支持的版本可将包放到项目的 `.agents/skills/apply-logbook/`，再查看技能列表。 |
| 其他能读文件的 AI | 指定 `SKILL.md`、本说明和中文指南。有终端能力时可以直接运行脚本。 |
| 纯聊天 AI | 粘贴技能说明、需要的指南段落和脱敏后的资料，让 AI 返回表格和草稿。自行保存，下次带上最新表格继续。 |
| 不使用 AI | 命令行也能登记进度、生成报表、计算提醒，并按需同步已审核的记录到 Notion。 |

保证 `apply-logbook` 文件夹下面直接就是 `SKILL.md`，同级有 `scripts/` 和 `references/`。避免解压后多套一层目录。项目遵循 [Agent Skills 格式](https://agentskills.io/specification)。只有能访问浏览器、邮箱或调度器的宿主，才可以执行相应的外部操作。

<a id="setup"></a>
## 第一次打开会问什么

| 问题 | 示例回答 |
| --- | --- |
| 想找什么岗位、地点和工作形式，有哪些排除项？ | “先找分析类的岗位，地点等我确认。” |
| 从哪些地方找？ | “公司官网和我发过来的职位。” |
| 用哪几份简历，语言和排版有什么要求？ | “从我的私有目录选模板，按招聘方要求调整。” |
| 到岗时间、工作资格等哪些事项要本人确认？ | “没有明确告诉你的先留给我。” |
| 在哪里看进度？ | “先用本地网页，之后同步到 Notion。” |
| 具体写到哪里？ | “我的私人求职数据库。”写入前核对数据库、备忘录或目录。 |
| 要核对哪个邮箱账号？ | “工作 Outlook，先只写草稿。” |
| 什么时候运行、每轮多少、在哪里通知、什么时候静默？ | “工作日检查，最多准备两份，发私聊提醒。” |

另需选择时区。现在不知道的可以先留空。不要把密码、令牌和证件号码写进答案。连接邮箱、写外部表格、投递、发邮件以及启用定时任务的授权分别确认。

## 流程图

```mermaid
flowchart TD
  A[配置私人工作区并试跑] --> B[核对已有申请和来信]
  B --> C[筛选新岗位并查重]
  C --> D[按职位调整简历和动机信]
  D --> E{资料完整且已授权？}
  E -->|否| F[保留草稿并记录待办]
  E -->|是| G[递交并核对实际回执]
  F --> H[更新同一条记录]
  G --> H
  H --> I[更新本地报表及获准使用的外部表格]
  I --> J[查看回复、面试与截止时间]
  J --> K[新消息或进入提醒时间段后通知]
  K -->|下一次获准运行| B
```

## 在哪里看进度

- **本地网页**。运行 `check` 后打开 `~/.apply-logbook/index.html`。同一目录还有 `applications.csv` 和 `applications.md`。忘了路径可运行 `doctor`。
- **Notion**。打开第一次配置时选定的数据库。主表可显示投递状态、是否有回复、截止日期和下一步。点开公司可以查职位链接、邮件检索词和岗位摘要。支持让 AI 连接 Notion 或使用[内置同步脚本](references/guide.zh-CN.md#notion)。
- **备忘录、其他笔记或表格**。可以把 Markdown 放在私人笔记目录，导入 CSV，或者授权 AI 始终更新同一条备忘录或工作表。[切换跟踪位置](references/guide.zh-CN.md#other)。
- **Outlook 和日历**。自己决定是否只读、允许写草稿或允许发送。连接后的 AI 核对邮件，也可以自己登记回复。[如何连接和检查发件权限](references/guide.zh-CN.md#outlook)。
- **面试和测评提醒**。在 AI 宿主或操作系统里另行启用定时任务，检查面试邀请、改期、补材料和测评，处理时限不明的情况。[配置、测试和停止定时任务](references/guide.zh-CN.md#schedule)。

**隐私默认设置**。包里没有预填的个人账户、国家偏好、雇主名单、工作资格、简历和求职历史。默认保存在本机的数据库和报表是普通文件，请保护好目录，并检查所用 AI 服务可以读取哪些资料。

## 在 ApplyPilot 基础上增加了什么

本项目独立改编自 Yvonne He 的 [ApplyPilot](https://github.com/yvonnehe772/applypilot)，保留[原始版本](https://github.com/yvonnehe772/applypilot/tree/1e84f9d6916afdbe41e74ec5247e5ea4929db925)的 [MIT 许可和版权声明](LICENSE)。

沿用原项目的首次配置、岗位筛选、简历选择、授权和投递凭据规则。新增本地历史记录与可检索报表、回复状态、Notion 同步与回读、分阶段提醒、双语操作指南和定时任务模板。工作流还覆盖本人手动投递、多语言材料、动机信上传、发件账号核对、避免重复联系、面试改期和网页超时后的恢复。

[常见问题和排错](references/guide.zh-CN.md#debug) · [English guide](references/guide.md)
