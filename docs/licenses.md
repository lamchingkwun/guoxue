# 授权与来源清单

项目自有代码、文档和示例的整体许可证待权利人确认。仓库暂未声明项目级开源许可证，本地构建的 Python 包也未声明许可证类型。以下记录用于追溯各组件，不能据此推断整个仓库的授权。

| 范围 | 仓库中的依据 | 发布前核对 |
| --- | --- | --- |
| Know-your-fate 衍生的历法和占星组件 | [上游 MIT 文本](../LICENSE-Know-your-fate)，含 Feng Tang 和命数天问贡献者署名 | 标明上游版本、复用文件和本地改动，保留署名与许可全文 |
| lunar-python 1.4.8 | [来源说明](../backend/tools/vendor/NOTICE-lunar-python.md) 和 [MIT 文本](../backend/tools/vendor/LICENSE-lunar-python) | Python 核心包与完整服务均使用，核对打包后的文件 |
| PyMeeus 0.5.12 | [来源说明与删减记录](../backend/tools/vendor/NOTICE-pymeeus.md)、[LGPL](../backend/tools/vendor/LICENSE-pymeeus-LGPL3.txt) 和 [GPL](../backend/tools/vendor/LICENSE-pymeeus-GPL3.txt) | 完整服务使用，保留相应源码、文本和说明。核心包未包含该组件 |
| 典籍、编译及整理文字 | [Markdown 语料](../knowledge_base/) 与 [导出索引](../frontend/public/kb-index.json) 中的来源字段 | 逐篇核对原著、具体版本、译文或现代整理文字。未核实条目继续标记为待核实 |
| 城市和坐标 | [离线城市表](../backend/tools/data/cities.json) | 补充数据来源、处理过程和使用条件。核心包也包含此表 |
| 界面标识、图片和字体 | [前端资源](../frontend/public/assets/) 与 [界面源文件](../frontend/src/) | 核对创作人、素材来源、商标及可分发范围 |
| 本次新增的山水与节气轮 | [纵幅](../frontend/src/art/river.webp)、[横幅](../frontend/src/art/ridges.webp)由程序绘制。[交互节气轮](../frontend/src/components/SolarDial.vue)由 SVG 和组件代码构成 | 未使用参考站点的收费组件或截图。项目自有部分随整体许可待定 |
| 书写字体子集 | [Ma Shan Zheng](https://github.com/googlefonts/mashanzheng) 和 [ZCOOL XiaoWei](https://github.com/googlefonts/zcool-xiaowei/) 的字形子集，分别为 `ma.woff2`、`xiao.woff2` | 随静态构建保留 [Ma Shan Zheng OFL](../frontend/public/OFL-mashanzheng.txt) 和 [ZCOOL XiaoWei OFL](../frontend/public/OFL-zcoolxiaowei.txt) 及署名。分发前核对子集命名和修改记录 |
| 声景、交互及演示 | [音频实现](../frontend/src/utils/vfx/soundscape.js)、[演示截图与动图](media/) | 录制使用示例资料。检查画面包含的标识、字体、资料摘录和其他外部资源 |
| 品牌字样 | Noto Serif SC 2.02，固定为 600 字重，保留「天枢阁」「天樞閣」所需的五个字形，子集改名为 Tianshu Wordmark | [SIL Open Font License](../frontend/public/OFL-notoserifsc.txt)，字库保留原版权声明 |
| README 横幅、语言按钮与界面预览 | [日间](media/pavilion.webp)和[玄夜](media/pavilion-night.webp)横幅使用项目山水与品牌字样，配字使用 Noto Serif 和 Noto Sans SC。[立春排盘](media/lichun.webp)和[桌面工作台](media/studio.webp)均使用示例数据截图 | 文字已渲染为像素，未附字体文件。技术栈和仓库状态徽章由 [Shields.io](https://shields.io/) 提供 |
| [分享预览](../frontend/public/og-cover.png)与安装图标 | 使用[天枢阁标识](../frontend/public/assets/tianshu-mark.svg)和[夜间山水](../frontend/src/art/ridges-night.webp)。预览图文字使用 Noto Serif、Noto Serif SC 和 Noto Sans SC | 图内文字已渲染为像素，未附字体文件 |
| 浏览器依赖 | [npm 锁文件](../frontend/package-lock.json) | 核对实际构建所用版本与每个包的许可文件。锁文件标注 lunar-javascript 为 MIT，ECharts 为 Apache-2.0，GSAP 使用单独的标准许可 |
| 服务、测试和可选适配器 | [服务依赖](../requirements-web.txt)、[本地依赖](../requirements.txt)、[Python 打包配置](../pyproject.toml) | 按实际环境导出含传递依赖的版本与许可清单，另核对容器基础镜像 |

## 发布检查

1. 权利人明确项目级许可及适用范围后，再同步根目录、README、包元数据和贡献条款。
2. 为每项外来资源保留原始地址、版本或提交、作者、许可文本、修改记录和核验日期。私下授权证据由维护者保管，不在公开仓库上传个人通信。
3. 检查 wheel、源码包、镜像和静态站点各自包含的文件。核心包也会携带典籍索引，移除未获分发许可的材料后应重新导出索引并构建全部产物。
4. 维护者逐项确认后再公开分发。发现来源问题时，在公开反馈里仅提供条目编号、相关路径和可公开的权属依据。
