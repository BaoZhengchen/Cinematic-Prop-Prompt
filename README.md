# Cinematic-Prop-Prompt

影视道具与静态资产提示词 Skill，适用于 Codex 和 Hermes。当前版本 **3.0.0**，调用名 `cinematic-prop-prompt`。

可以用它讨论设计、考据形制、看图找问题，也可以写单条提示词、从剧本拆道具、维护带复制按钮的 HTML 全案。覆盖器物、载具、动物、文书舆图、屏幕界面和屏幕配图。

## 使用示例

- **讨论**　“村道上主帅抬手示意亲兵，给马披全甲合适吗？只说意见。”
- **单图**　“给我一段白头翁的横版单视图提示词，纯色灰底，只要鸟。”
- **改稿**　“把这条提示词写短些。骑主匿名，三视图的顺序和尺寸标注原句保留。”
- **全案**　“把第 1 集第 2 场的道具整理成 HTML 全案，每张卡可以单独复制名称和提示词。”

普通请求默认在对话里完成。用户要提示词时，直接交一条能粘贴的文案。要维护全案时，优先沿用已有文件和卡号。可直接查阅[主规则](SKILL.md)、[示例提示词](examples/tea-cup.txt)和[示例 HTML 源码](examples/prop-sheet.html)。下载 HTML 后可在浏览器中打开。

## 安装

选择一个宿主对应的目录。保留 `SKILL.md` 和同级资源的目录结构。已有旧版时，先将旧目录移到 Skill 扫描范围外作为备份，避免同时加载两个版本。

**Codex** 在用户技能目录安装，然后在新对话中用 `$cinematic-prop-prompt` 调用。

```sh
git clone https://github.com/BaoZhengchen/Cinematic-Prop-Prompt.git ~/.agents/skills/cinematic-prop-prompt
```

**Hermes** 可以沿用 storyboard 分类。

```sh
git clone https://github.com/BaoZhengchen/Cinematic-Prop-Prompt.git ~/.hermes/skills/storyboard/cinematic-prop-prompt
```

## 检查

可选脚本使用 Python 3.9+ 标准库。在仓库根目录运行以下命令即可核对示例。

```sh
python scripts/lint_prop_prompt.py examples/tea-cup.txt --require "9 cm"
python scripts/verify_prop_html.py examples/prop-sheet.html --expect p1=examples/tea-cup.txt
python -B -m unittest discover -s tests
```

文案检查只应用显式指定的文字与长度要求。全案检查核对模板结构、复制目标和指定原文。详细约定见[全案与验收](references/delivery.md)。查看实际成图时仍需核对物体比例、字形、遮挡与动作是否成立。

[MIT 许可证](LICENSE)
