const zh = {
  // Header
  "app.title": "出行决策 Agent",
  "app.subtitle": "输入位置 + 想逛的店，检索附近商场并按距离推荐",

  // Empty state
  "empty.title": "出行决策 Agent",
  "empty.hint": "告诉我你在哪、想去哪些店，我会用高德地图检索附近商场，找出同时具备这些店铺、离你最近的那一个，并给出距离、地址和店铺信息。",
  "empty.features": "高德地图 POI · 会话记忆 · Agent Tools",

  // Chat input
  "chat.placeholder": "例如：我在红莲南路地铁站附近…  ⏎ 发送 · Shift+⏎ 换行",
  "chat.hint": "由 OpenAI Agents SDK + EdgeOne Makers 驱动 · 地图数据来自高德地图 Web 服务 API",

  // Preset questions
  "preset.1": "我在红莲南路地铁站附近，想去一个既有倍轻松又有西厅村屋、离得近的商场，帮我推荐。",
  "preset.2": "帮我翻译英文\"你好，欢迎来到北京！\"，并统计翻译字符数。",

  // Tool indicators
  "tool.malls": "商场推荐",
  "tool.weather": "天气查询",
  "tool.clothing": "穿衣建议",
  "tool.translate": "文本翻译",
  "tool.statistics": "文本统计",

  // Status & errors
  "status.error": "⚠️ 请求失败，请检查后端服务是否启动。",
  "status.stopped": "⏹ *已停止生成*",
  "status.backendError": "⚠️ 后端中断请求失败，服务端可能仍在运行。",

  // Debug panel
  "debug.title": "传输流",
  "debug.events": "事件",
  "debug.clear": "清除",
  "debug.empty": "等待 SSE 事件...",
  "debug.emptyHint": "发送消息后，所有原始后端数据将在此处显示。",

  // Conversation sidebar
  "sidebar.label": "会话列表",
  "sidebar.title": "会话",
  "sidebar.newChat": "新建聊天",
  "sidebar.loading": "正在加载会话...",
  "sidebar.loadMore": "加载更多",
  "sidebar.loadingMore": "加载中...",
  "sidebar.emptyTitle": "暂无会话",
  "sidebar.emptyHint": "点击「新建聊天」开始第一段对话。",
  "sidebar.delete": "删除会话",
  "sidebar.deleteConfirm": "确定要永久删除这个会话吗？此操作不可恢复。",

  // Aria labels (button hover/screen-reader)
  "aria.send": "发送",
  "aria.clearHistory": "清除历史",
  "aria.stopGeneration": "停止生成",

  // Language toggle
  "lang.switch": "English",

  // ─── Floating bottom-right action badges ─────────────────────────────
  "floatingLink.deploy": "一键部署",
  "floatingLink.github": "GitHub",
} as const;

export default zh;
