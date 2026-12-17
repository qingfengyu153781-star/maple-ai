# 枫页 Maple AI

把 UI 参考图重绘为可编辑的 Adobe Illustrator 源文件。适用于 Windows 上的 DeepSeek Harness（DSH），包含桌面插件和可独立使用的 Skill。

[下载 v1.0.0](https://github.com/qingfengyu153781-star/maple-ai/releases/tag/v1.0.0) · [制作规范](PROMPT.md) · [渲染器字段说明](engine/usage.md) · [MIT 许可](LICENSE)

![枫叶系列 · 宣传横幅](gallery/04.png)

## 使用

在 DSH 里发图并说 **「用枫页把这张图做成可编辑的 AI 文件」**。同一制作任务中可以继续发图。无需自己整理坐标或 JSON。

1. Windows 本机安装 Illustrator（实测 2020）、Python 3.12、微软雅黑与 Consolas，使用本地 NTFS 目录。先运行一次 DSH 桌面版创建 desktop 配置，选择支持图片输入的视觉模型。
2. 完整解压发行包，在项目目录打开 PowerShell，关闭 DSH 后运行：

~~~powershell
python -m pip install -r requirements.txt
python install.py
~~~

3. 重新打开 DSH。插件工具 `maple_image_to_ai` 的唯一参数是工作区相对图片路径，例如 `{"image":"design/home.png"}`。聊天附件或没有可用路由时，参照 [Skill](SKILL.md) 由当前看图模型整理。

## 工作流与限制

视觉模型先列组件和逐行文字，再生成形状、贝塞尔曲线、渐变与活字。渲染器不接受截图贴图、外部图片或模型生成的可执行脚本。Illustrator 保存、重开、试改文字和移动路径，输出完整图、关闭装饰图及独立装饰图。插件尝试视觉复核，最多三版；核对差异后再使用。在线模型路由取决于宿主版本，开发测试包含真实 Illustrator 渲染及模拟模型回放，并非所有宿主均已联调。

- 输入：有文字与几何元素的静态 PNG、JPEG、WebP；最多 20 MiB、4000 万像素，单边不超过 16000。不是照片无损矢量化工具。
- 隐私：图片和预览会发送到当前选择的模型服务并消耗额度，只使用有权处理的素材。
- 输出：工作区 Maple-AI- 开头的独立目录，查看 result.json 所指向的版本、result.ai、report.json 和 review.json。若未完成视觉复核，手工检查文案与排版。
- 离线测试：`python -B engine/test_render.py -v`。安装前备份桌面配置，已有同名项目时停止。卸载时关闭 DSH，移除 desktop/cordis.patch.yml 内 maple-ai:begin 至 maple-ai:end 注册块，以及 desktop/package.json 中 @local/maple-ai 依赖；再移走对应插件及 skills/maple-ai 目录。

## 枫叶系列 · 14 张重绘作品

这是制作方法的展示：水彩和人物另行绘制，界面使用 Illustrator 原生对象。**不是通用插件自动生成的效果承诺**。点击图片查看原尺寸。图中界面、命令及文字仅为画面内容。

![01 · 品牌探索](gallery/01.png)

04 宣传横幅见页首。

<table>
<tr><td width="33%" valign="top"><a href="gallery/02.png"><img src="gallery/02.png" alt="任务进度" width="100%"></a><br>02 · 任务进度</td><td width="33%" valign="top"><a href="gallery/03.png"><img src="gallery/03.png" alt="对话侧栏" width="100%"></a><br>03 · 对话侧栏</td><td width="33%" valign="top"><a href="gallery/05.png"><img src="gallery/05.png" alt="关于" width="100%"></a><br>05 · 关于</td></tr>
<tr><td width="33%" valign="top"><a href="gallery/06.png"><img src="gallery/06.png" alt="预览设置" width="100%"></a><br>06 · 预览设置</td><td width="33%" valign="top"><a href="gallery/07.png"><img src="gallery/07.png" alt="测试确认" width="100%"></a><br>07 · 测试确认</td><td width="33%" valign="top"><a href="gallery/08.png"><img src="gallery/08.png" alt="诊断" width="100%"></a><br>08 · 诊断</td></tr>
<tr><td width="33%" valign="top"><a href="gallery/09.png"><img src="gallery/09.png" alt="环境准备" width="100%"></a><br>09 · 环境准备</td><td width="33%" valign="top"><a href="gallery/10.png"><img src="gallery/10.png" alt="个性化" width="100%"></a><br>10 · 个性化</td><td width="33%" valign="top"><a href="gallery/11.png"><img src="gallery/11.png" alt="隐私与分享" width="100%"></a><br>11 · 隐私与分享</td></tr>
<tr><td width="33%" valign="top"><a href="gallery/12.png"><img src="gallery/12.png" alt="仪表盘" width="100%"></a><br>12 · 仪表盘</td><td width="33%" valign="top"><a href="gallery/13.png"><img src="gallery/13.png" alt="界面设置" width="100%"></a><br>13 · 界面设置</td><td width="33%" valign="top"><a href="gallery/14.png"><img src="gallery/14.png" alt="欢迎页" width="100%"></a><br>14 · 欢迎页</td></tr>
</table>

## 授权

源码与技术文档采用 MIT 许可。gallery 下的作品仅供展示，不随代码进行 MIT 授权。相关产品名称、品牌、角色与商标归各自权利人所有；本项目不是 Adobe 或 DeepSeek 官方产品。
