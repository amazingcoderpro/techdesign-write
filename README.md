# techdesign-write（技术设计文稿生成）

把 PRD 转成**可直接据以编码、可直接据以拆用例**的实现级技术设计文稿。核心不是"写文档"，而是把 PRD 的模糊处变成有编号、有归属、有默认假设的显式条目——文档里每一个不确定点都必须是"待确认表里的一行"或"决策卡里的一条选择"。

## 能力

- 按固定 12 章骨架生成中文技术设计文稿（需求理解、架构、模块划分、接口与数据设计、流程与并发、异常与边界、决策记录、非功能设计、测试验收、发布回滚、风险与待确认事项）。
- 支持 `full`（实现级）与 `lite`（方案级）两档深度。
- 附带质量门禁脚本 `scripts/check_tech_design.py`，可机器判定章节齐全、功能点/用例/错误码闭合、决策卡完整、Mermaid 图、占位符残留等 16 项规则。
- 支持按项目类型（前端/客户端/数据管道/小程序等）读取对应场景补充段。

## 安装

把整个 `techdesign-write` 文件夹拷贝到对应工具的 skills 目录即可，例如：

```bash
# 个人级（当前用户所有项目可用，以 Claude Code 为例；其他工具换成对应的 skills 目录）
cp -r techdesign-write ~/.claude/skills/techdesign-write

# 或项目级（仅当前项目可用）
cp -r techdesign-write <项目目录>/.claude/skills/techdesign-write
```

## 使用

在支持技能自动匹配的工具里直接说出需求即可触发，例如：

- "帮我按这份 PRD 出一份技术设计文档，接口和数据表要写到能直接开发"
- "只要方案级就行，不用写字段细节，给我架构图和模块划分"
- "检查一下这份技术设计稿还缺什么，把没确认的地方整理成待确认清单"

生成后运行门禁脚本自检：

```bash
python3 scripts/check_tech_design.py <文稿路径>
```

## 目录结构

```
techdesign-write/
├── SKILL.md                         # 技能定义、执行流程与生成规则
├── references/
│   ├── template.md                  # 12 章骨架逐章填写规则与 lite 裁剪规则
│   ├── checklist.md                 # 机器项(M 系列)与人工项(H 系列)检查清单
│   ├── decision-card.md             # 技术决策卡规范
│   ├── intake-questions.md          # 阻断级缺失的批量提问模板
│   ├── scenario-addons.md           # 非纯后端场景的补充要求
│   └── example-output.md            # 完整产出示例
└── scripts/
    └── check_tech_design.py         # 质量门禁校验器
```

## 注意事项

- 门禁脚本输出 `FAIL` 项必须逐条修复后重跑，不允许"已知不合格仍交付"。
- 脚本只覆盖可机器判定的部分，人工项需按 `references/checklist.md` 逐条自查。
- 文稿中的接口字段、容量、时延等未经 PRD 或代码确认的信息必须标注 `[假设]` / `[估算]`，并写入第 12 章待确认表。
