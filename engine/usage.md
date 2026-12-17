# image-to-ai 原生渲染器

在 engine 目录下用 Python 3.10+：

~~~console
python render.py "D:\jobs\001" --check
python render.py "D:\jobs\001"
python -B test_render.py -v
~~~

目录必须已存在且为绝对路径。任务输入只有 plan.json（UTF-8，可带 BOM，最多 8 MiB，普通文件，不能是链接）。预检和离线测试只用标准库；预检不写文件、不加载 COM。渲染使用 Windows、pywin32、Illustrator、下述字体及支持硬链接的本地文件系统（如 NTFS），目录路径不含 %。请使用新的独占任务目录，不要并行修改。渲染只执行随包的固定 render.jsx，数据由 Python 白名单检查并重新编码为 JSON 字面量，不拼入原始 JSON、不执行输入脚本、不读取参考图。source 只是画板标签。

## 数据契约

只接受下列字段。所有层级拒绝重复键、未知键、null、非有限数、用布尔值代替数字或反之。字符串非空且不能全为空白，不含控制符、换行、孤立代理项、BOM；默认最多 120 个字符，text 内容与 notes 每项最多 2048 个字符。颜色均为 #RRGGBB。数组默认 1–20000 项，例外见下。原点在画板左上，向右下为正，单位 pt；PNG 100%，1 pt 对应 1 px。数组由后添加的对象覆盖先添加的对象。

- 根必填：w、h（1–16000 整数），background（纯色），source（字符串），required（非空、不重复的组名字符串数组；每个名字必须存在，允许清单外的组），notes（字符串数组，可空），sections（1–500 层）。不接受 base、文件路径字段、脚本、图像或外部资源引用。
- section 必填 name（全局唯一，不得为“00  画布”）、groups；可选 art（布尔，默认 false）。允许零到多个 art 层，内部仅可用 rect、ellipse、path。
- group 必填 name（全局唯一，不得为“纸色”）、items。总计最多 20000 个图元，至少一个 text 和一个非背景几何对象。引擎另加底层纸色矩形。
- 所有图元必填 t；可选 name、opacity（数值，0 < 值 ≤ 100，默认 100）。
- rect、ellipse 必填 x、y（左上角）、w、h（至少 0.01）；仅 rect 可选 r（0–16000，默认 0，实际限制为短边的一半）。
- path 必填 points（2–1000 个点）；每个点精确为 [x,y] 或 [x,y,左柄x,左柄y,右柄x,右柄y]，手柄为绝对坐标。可选 closed（布尔，默认 false）。
- 上述三种几何对象至少提供 fill（纯色）、gradient（2–32 纯色等距线性渐变）、stroke（纯色）之一。fill 与 gradient 互斥。仅渐变可选 angle（−360 至 360 度，默认 0）；仅描边可选 sw（0.01–1000，默认 1，圆端圆角）。含描边半宽的外框、路径锚点及手柄都须在画板内。
- text 必填 x、y（水平对齐点、基线，0 ≤ x ≤ w，0 < y ≤ h）、size（0.1–1296）、text（单行字符串）。可选 fill（默认 #713c29）、align（left 默认、center、right）、targetWidth（0.01 至画板宽，水平缩放）、bold/light/mono（布尔，默认 false，最多一项 true；依次对应 MicrosoftYaHei-Bold、MicrosoftYaHeiLight、Consolas，常规为 MicrosoftYaHei）。禁止同文同位叠字：横向差小于较小字号的 0.5 且纵向差小于其 0.7。预检查锚点和指定宽度，不猜实际字体边界；渲染后查实际边界。

~~~json
{
  "w": 200, "h": 100, "background": "#FFFFFF", "source": "山景",
  "required": ["标题", "山"], "notes": [],
  "sections": [
    {"name":"界面", "groups":[{"name":"标题", "items":[
      {"t":"text", "x":100, "y":30, "size":16, "text":"山景", "align":"center"}
    ]}]},
    {"name":"插画", "art":true, "groups":[{"name":"山", "items":[
      {"t":"path", "points":[[10,80],[80,60,60,50,90,65],[160,85]], "stroke":"#002233"}
    ]}]}
  ]
}
~~~

## 输出与失败

退出 0 表示本次模式的程序检查未报错；预检只向 stdout 打印 JSON。渲染先在新临时目录生成，重开 result.ai 后输出 result_full.png（全部）、result_native.png（隐藏 art）、result_art.png（只显示 art，透明背景，无插画时透明空画板）、result.tsv（DOC、GROUP、BOX、TEXT、EDIT_OK）、report.json，最后一份是报告。输出任一名称已占用时拒绝渲染，不覆盖；预检不检查占用。不要将旧输出当成本次结果。

报告含 ok、issues、items、texts、groups、artLayers、notes、required、count（层、组、路径、活字、栅格、置入数，含纸色）、edit、sha256（AI）。结构核对包括逐组数量、活字内容与位置/宽度、实际可见边界（0.01 pt 容差）、原生性、改字与移动。非零退出表示失败；结构不符时保留输出和 issues，输入/COM/文件异常向 stderr 输出错误，可能无报告。发布逐文件排他而非六文件事务；中断后换新任务目录。结构检查不判定画面、路径造型、文案正确性或未列入 required 的设计意图。
