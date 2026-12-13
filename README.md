# Zuken to Altium Skill

把 Zuken 二进制 `.pcb` 转成 Altium Designer 可直接打开的 ASCII `.PcbDoc`，同时生成一份连通性检查报告。可以在 Codex 中调用，也可以直接运行 Python 脚本。检查和转换都在本地完成，无需启动 Zuken 或 Altium。

[下载最新版](https://github.com/epcellic/zuken-to-altium-skill/releases/latest) · [English guide](zuken-to-altium/SKILL.md) · [格式解析笔记](zuken-to-altium/references/zuken-format.md)

> **适用范围**　解码器基于一块 18 层板及其拼板开发，其他文件可能包含尚未识别的结构。转换结果适合看板、查线和调试。制板或开钢网前，请用原始 Gerber 核对铜层、板框、阻焊和锡膏开口，并重新确认叠层和设计规则。

## 选择下载文件

| 文件 | 用法 |
| --- | --- |
| [zuken-to-altium.zip](https://github.com/epcellic/zuken-to-altium-skill/releases/latest/download/zuken-to-altium.zip) | 解压后得到完整的 `zuken-to-altium` 目录，可手动安装或运行命令行。 |
| [zuken-to-altium.skill](https://github.com/epcellic/zuken-to-altium-skill/releases/latest/download/zuken-to-altium.skill) | 在支持导入 `.skill` 的客户端中直接导入。 |

两份附件包含相同的脚本、配置、模板和说明。运行转换需要 Python 3.9 或更新版本，以及 Shapely 2.x。请在运行脚本的 Python 环境中安装依赖。

```sh
python -m pip install "shapely>=2,<3"
```

## 在 Codex 中使用

将整个 [zuken-to-altium](zuken-to-altium) 文件夹放到 Codex 的技能目录中，例如 `~/.codex/skills/zuken-to-altium/`。确认该目录下直接包含 `SKILL.md`。打开新会话，指定要处理的文件。

> 使用 $zuken-to-altium 检查 board.pcb 的铜层和板框，转换为 board_ascii.PcbDoc，并列出未转换的对象、开路网络和可能的短路。

## 在命令行中使用

在解压目录或仓库根目录下运行以下命令。将 `board.pcb` 替换为输入文件副本的路径，输出文件请使用新文件名。

```sh
cd zuken-to-altium
python scripts/zuken2altium.py inspect board.pcb
python scripts/zuken2altium.py convert board.pcb board_ascii.PcbDoc --report report.json
```

1. **检查输入。** 确认铜层数量及顺序。如果出现 `MISSING`，复制 [profile.json](zuken-to-altium/assets/profile.json)，补充实际图层名，给两条命令都加上 `--profile my-profile.json` 后重试。
2. **核对报告。** 查看 `report.json` 中的 `open_nets`、`touching_nets` 和 `warnings`。不同网络接触可能是设计中的有意连接，也可能是解码误差。遇到 `STOPPED` 时，按[扩展指南](zuken-to-altium/references/extending.md)排查。
3. **打开板图。** 在 Altium Designer 中打开 `board_ascii.PcbDoc`，对照原图查看正反面和焊盘方向。如需二进制 PcbDoc，可手动另存，或使用 [Windows 辅助脚本](zuken-to-altium/scripts/altium_save.ps1)。详见 [Altium 注意事项](zuken-to-altium/references/altium-notes.md)。

## 已知限制

- 仅面向 Zuken 板级数据库。CADSTAR、PADS、Protel、P-CAD 的同名扩展文件，以及 Zuken 的 `.rul` 和 `.mrl` 均不支持。
- 覆铜输出为固定区域，无法自动重铺。每个过孔在各层使用同一直径。叠层厚度、介质和设计规则使用占位值。
- 部分异形焊盘、非圆孔和铜层文字尚未完整解析。转换结果不包含 3D 模型和文档层。

## 许可证

[MIT License](LICENSE) © 2026 epcellic
