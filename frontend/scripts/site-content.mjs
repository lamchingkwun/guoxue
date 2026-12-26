// Public editorial copy. Never generate static pages from user or server state.
export const guides = [
  {
    path: 'local/', title: '在本机体验排盘和问答', action: '先看示例', hash: 'start',
    summary: '第一次使用可以只看示例。首页在浏览器内排盘，不需要账户、模型或真实生日。',
    sections: [
      ['先看日柱', '选择“先看示例”。四柱中金色的一组是日柱，上面的戊对应五行中的土。下方的问题供你反思，不代表计算得出的现实结论。'],
      ['再核对依据', '展开“查阅依据”，查看历法约定和资料段落。继续提问会先填好草稿，确认内容后再发送。'],
      ['选择存储位置', '看清保存按钮标明的地点。想让记录只留在浏览器里，可在偏好中选择本机模式，并关闭模型直连。离线使用前先联网打开首页和所需资料，等待缓存完成。'],
    ],
  },
  {
    path: 'bazi/', title: '四柱与出生时辰', action: '查看四柱', hash: 'natal',
    summary: '四柱依次记录年、月、日、时。每一柱由一个天干和一个地支组成，四组共八个字。',
    sections: [
      ['从一组日期读起', '以公历 2000 年 1 月 1 日 12 时为例，直接使用钟表时间，四柱依次为己卯、丙子、戊午、戊午。第三组“戊午”是日柱，其中的“戊”称为日干。'],
      ['为什么年柱可能与生肖年份不同？', '这里的年柱以立春交节时刻为界，农历纪年以正月初一为界。两个日期之间，八字年柱和农历年份可能不同。核对结果时，请先确认所用的分界。'],
      ['时刻拿不准怎么办？', '保留未知时辰，先看年、月、日三柱。出生在交节当日时，年柱或月柱仍可能随具体时刻变化。23 时至午夜之间，还要核对是否按次日计算日柱。'],
    ],
  },
  {
    path: 'almanac/', title: '节气与黄历', action: '打开黄历', hash: 'almanac',
    summary: '在同一个日期里，可以分别查看公历、农历、相邻节气和传统黄历条目。它们记录的内容各有侧重。',
    sections: [
      ['先看日期', '例如公历 2026 年 4 月 5 日对应农历二月十八。切换相邻两天，对照农历日期、日干支和节气字段，就能看出三者如何变化。'],
      ['再看交节时刻', '节气标记太阳在黄道上的位置。日历上的节气名称通常标记整天，交节却发生在某一时刻。排盘若遇到交节日，需要同时核对当地钟点。'],
      ['如何读“宜”和“忌”？', '这些词记录民俗中对不同活动的分类。阅读时可以比较不同资料的用词和习惯。安排出行或活动仍需核对交通、天气和参与者的实际条件。'],
    ],
  },
  {
    path: 'knowledge/', title: '查阅典籍与核对引文', action: '进入典籍', hash: 'knowledge',
    summary: '从一个术语开始，再沿着切片编号、书名和章节回到上下文。阅读时区分原文、后人注解和现代整理。',
    sections: [
      ['用短词搜索', '例如输入“立春”，找到节气相关条目。打开章节后，比较立春、雨水和惊蛰的记录，查看它们描述的是民俗活动还是历法分界。'],
      ['留下可复核的位置', '记录条目编号、资料名称和章节。资料更新时，同一编号对应的内容可能变化。如果需要对照两次导出，还可以比较源文件校验值。'],
      ['遇到缺少出处的条目', '检索命中只能说明文字相关。若资料未列版本或标注待核实，请保留这一状态，引用前查对可靠的独立版本。找不到对应段落时，不要自行补写出处。'],
    ],
  },
  {
    path: 'fortune/', title: '如何对照大运与流年', action: '查看大运流年', hash: 'fortune',
    summary: '大运、流年、流月和流日对应不同时间尺度。先选定一张命盘，再改变要观察的年份。',
    sections: [
      ['查看起点', '传统排法用出生时刻、节气和性别等条件推算起运时间和顺逆。缺少条件时，先查年、月、日柱，保留未知信息。'],
      ['对照两个年份', '保持出生资料不变，选择相邻年份。将大运的起止年与流年的干支分开记录，再看不同月份的变化。'],
      ['记录一个反例', '把传统解读和实际经历分两栏。找一个符合解释的例子，再找一个不符合的例子。分数和标签不能推算事件发生的概率。'],
    ],
  },
  {
    path: 'tarot/', title: '用塔罗整理一个问题', action: '打开灵感占卜', hash: 'divination',
    summary: '把问题写成一个自己能采取行动的选择，再借牌面发现遗漏的角度。',
    sections: [
      ['把问题缩小', '例如，试着问“下次沟通前，我还能确认什么？”避开对他人想法和重大决定的预测。'],
      ['读图与查资料', '抽牌后先记下看见的画面，再到典籍中的占星塔罗分类查询牌名，比较正位、逆位和自己的理解。'],
      ['回到行动', '写下一件可以核对的小事。抽取结果具有随机性，不用于医疗、法律、投资或人身安全判断。'],
    ],
  },
  {
    path: 'ziwei/', title: '紫微斗数十二宫入门', action: '打开排盘', hash: 'natal',
    summary: '完整服务提供紫微命盘。先核对出生时辰与历法，再比较不同宫位。',
    sections: [
      ['准备资料', '连接应用服务后进入排盘，填写公历或农历日期、时刻并选择紫微。农历闰月需要明确勾选。纯静态模式只能使用其中一部分功能。'],
      ['定位宫位', '先定位命宫，再看身宫与哪一宫重合。打开术语表，可以对照这两个名称的含义。'],
      ['保留不确定性', '时辰不同可能改变宫位。时刻未知时不要自行填入一个时间来推断现实结果。不同流派的起例还需要单独核验。'],
    ],
  },
  {
    path: 'ollama/', title: '通过 Ollama 连接本地模型', action: '进入问答', hash: 'chat',
    summary: '本机检索无需模型。需要生成式解释时，可以把浏览器直连地址设为本机运行的兼容服务。',
    sections: [
      ['确认模型已就绪', '在自己的电脑上启动 Ollama，确认本地已安装模型的准确名称。下载模型和运行推理需要相应的存储空间和算力。'],
      ['配置浏览器', '打开偏好与模型，启用浏览器直连 AI。选择 Ollama，核对地址 http://localhost:11434/v1 并填写已安装的模型名。仅在该本地服务允许时留空密钥。测试连接后保存。'],
      ['排查连接', '如果模型列表无法读取，请核对端口、所用模型和服务允许的网页来源。浏览器的 localhost 指当前设备。直连会发送问题、近期对话和命盘摘要。关闭直连可返回普通问答。'],
    ],
  },
];

export const privacy = [
  {
    path: 'privacy/', lang: 'zh-CN', label: '简体中文', title: '隐私与数据', action: '返回应用',
    summary: '资料保存在哪里，取决于你选择的使用方式。开启模型直连、同步或备份前，请先确认接收方。',
    sections: [
      ['本机模式', '档案与对话只保存在此设备的当前浏览器。清除网站数据、换浏览器或换设备后，原有资料可能无法恢复。网页访问仍会向网站请求程序和公开资料。'],
      ['服务模式', '档案和对话会同步到所连接的服务。服务器的保存期限和删除方式由服务运营者决定。清理浏览器数据不会同时删除服务器副本。'],
      ['命理手记', '手记通过 IndexedDB 保存在当前浏览器，按存储模式和所连接的服务分开。解读时可向当前服务或直连模型发送原问题、相关记录、典籍摘录和最近四轮追问。手写后记不参与解读。备份和手动加密同步会包含手记与后记。'],
      ['导出和删除', '在个人中心打开“备份与隐私”。可导出加密备份，分别清除浏览器记录、当前服务的个人记录和远端快照。请先删除服务记录再清理站点数据，访客标识丢失后不能通过账号找回。下载文件与接收者的副本要另行处理。'],
      ['分享与保留时间', '首页分享链接只传递五行与主题。服务链接七天后失效，可提前撤销。静态链接无法撤销。默认应用数据库没有定期自动清除，运行日志默认不记录问题和回答，按文件大小轮换，没有固定天数。'],
      ['模型与未成年人', '项目本身不以个人记录训练模型。服务端启用模型时，也可能发出提问与上下文。供应商的保留和训练政策由其决定。未成年人请在监护人指导下使用示例，避免输入本人或他人的真实资料。'],
      ['模型直连', '即使使用本机模式，也可以单独开启直连。请求会把所填密钥、相关对话和排盘摘要发送到你指定的模型端点。请只使用你信任的地址。'],
      ['备份和密文同步', '备份和密文同步均可选。请妥善保管导出文件和解密口令。启用密文同步会把加密后的内容发送至同步服务。'],
      ['使用统计与离线文件', '统计默认关闭。开启后只在本机保留聚合计数。离线缓存只预存程序和公开资料，不包含档案、对话或接口响应。'],
    ],
  },
  {
    path: 'privacy/zh-Hant/', lang: 'zh-Hant', label: '繁體中文', title: '私隱與資料', action: '返回應用程式',
    summary: '資料的儲存位置取決於你選擇的使用方式。開啟模型直連、同步或備份前，請先確認接收方。',
    sections: [
      ['本機模式', '檔案與對話只儲存在這部裝置目前的瀏覽器。清除網站資料、更換瀏覽器或裝置後，原有資料可能無法復原。瀏覽網頁仍會向網站請求程式和公開資料。'],
      ['服務模式', '檔案和對話會同步到所連接的服務。伺服器的保存期限和刪除方式由服務營運者決定。清除瀏覽器資料不會同時刪除伺服器副本。'],
      ['匯出與刪除', '在個人中心的「備份與私隱」匯出加密備份，分別清除瀏覽器紀錄、目前服務的個人紀錄和遠端快照。請先刪除服務紀錄再清理網站資料，訪客識別碼遺失後無法透過帳戶找回。下載檔案與收件者副本須另行處理。'],
      ['分享與保存期限', '首頁分享連結只帶有五行與主題。服務連結七天後失效，可提前撤銷。靜態連結無法撤銷。預設資料庫沒有定期自動清除，執行日誌預設不記問題和回答，按檔案大小輪換，沒有固定天數。'],
      ['模型與未成年人', '本專案不會使用個人紀錄訓練模型。服務端啟用模型時也可能傳送問題和上下文。供應商自行決定保留與訓練政策。未成年人請在監護人指導下使用示例，避免輸入真實資料。'],
      ['模型直連', '即使使用本機模式，也可以單獨開啟直連。請求會把所填金鑰、相關對話和排盤摘要傳送到你指定的模型端點。請只使用你信任的地址。'],
      ['備份和密文同步', '備份和密文同步均可選。請妥善保管匯出檔案和解密密碼。啟用密文同步會把加密後的內容傳送至同步服務。'],
      ['使用統計與離線檔案', '統計預設關閉。開啟後只在本機保留匯總計數。離線快取只預存程式和公開資料，不包含檔案紀錄、對話或介面回應。'],
    ],
  },
  {
    path: 'privacy/en/', lang: 'en', label: 'English', title: 'Privacy and data', action: 'Back to app',
    summary: 'Your mode determines where records are saved. Check the destination before enabling a model connection, synchronization or backups.',
    sections: [
      ['Device mode', 'Profiles and conversations stay in this browser on this device. Clearing site data or switching browsers or devices can make them unavailable. Loading the site still requests code and public materials from the host.'],
      ['Service mode', 'Profiles and conversations sync to the connected service. Its operator controls retention and deletion. Clearing this browser does not delete the server copy.'],
      ['Export and deletion', 'In the profile center, open backup and privacy controls to export an encrypted copy. Clear browser records, service records and encrypted snapshots separately. Delete the service copy before clearing site data. There is no account recovery for a lost visitor ID. Manage downloads and copies held by recipients separately.'],
      ['Sharing and retention', 'Home page links carry only an element and a topic. Server links expire after seven days and can be revoked earlier. Static links cannot be revoked. The default database has no scheduled purge. By default, application traces exclude questions and answers and rotate by size, with no fixed retention period.'],
      ['Models and younger users', 'This project does not use personal records for training. A server with a model enabled may send questions and context to its provider. Providers set their own training and retention policies. Minors should use examples with a guardian and avoid entering real personal information.'],
      ['Direct model connection', 'This option can be enabled even in device mode. Requests send the key you supply, relevant conversation content and a chart summary to the model endpoint you choose. Use an endpoint you trust.'],
      ['Backups and encrypted sync', 'Both features are optional. Protect your exported files and decryption passphrase. Enabling encrypted sync sends encrypted content to the sync service.'],
      ['Usage counts and offline files', 'Usage counting is off by default. If enabled, only aggregate counts are kept on this device. The offline cache contains app files and public reading material. It excludes profiles, conversations and API responses.'],
    ],
  },
];
