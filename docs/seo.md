# 本机页面与离线更新

在前端目录执行 `npm ci` 和 `npm run build` 后，[页面生成器](../frontend/scripts/build-pages.mjs) 会将使用指南、隐私页和离线清单写入 `dist/`。使用 `scripts/preview.py --build` 时，脚本会自动传入本机服务的地址和端口。使用 Docker Compose 时，默认地址为 `http://127.0.0.1:7860/`。

## 使用指南

首页、`guides/`、八篇[使用指南](../frontend/scripts/site-content.mjs)和三语隐私页均有独立 URL。指南和隐私说明不依赖 JavaScript。站点地图只列这些公开页面。页面标题、描述、预览图片和结构化数据由固定资料生成，不读取用户资料。分享预览图为 [1200 × 630 PNG](../frontend/public/og-cover.png)。

应用内的 `#natal`、`#almanac`、`#knowledge` 等片段只用于导航。分享链接和个人资料不加入站点地图。

## 离线与更新

1. 首次通过 HTTPS 或 localhost 联网打开应用首页，等待 Service Worker 安装完成。只访问静态说明页不会安装应用。
2. 构建清单包含首页、静态指南和隐私页、应用分块、安装图标及公开典籍索引。每个文件按 SHA-256 校验，下载失败时原版本继续可用。缓存按站点作用域隔离，不写入接口响应、个人资料或带查询参数的页面。
3. 断网刷新首页，进入典籍工作台并查看资料。依赖应用服务或远程模型的功能仍需网络。浏览器清除或回收网站存储后需重新联网加载。
4. 检测到新版本后，可以选择稍后更新。先保存手头工作，再确认刷新。服务器应允许重新验证 `sw.js` 与 `index.html`，部署时保留更新期间仍可能被旧页面引用的资源。

## 三语范围

首页和隐私说明支持简体中文、繁体中文与英文。工作台的[编译插件](../frontend/scripts/ui-language.mjs)使用[本地词典](../frontend/src/utils/language.js)处理指定的导航、标题、控件、表单、术语和常见错误。未覆盖的说明和错误保留原文。聊天、姓名、排盘结果、引文及用户输入不做自动翻译。修改文案后运行 `node --test test/language.test.js` 并核对实际页面。
