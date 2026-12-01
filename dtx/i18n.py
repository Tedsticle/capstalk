"""Interface translations. English text is the key; missing entries fall back to English.

Traditional Chinese is produced from the Simplified table with OpenCC.
To add a language, add a table to STRINGS keyed by its code from languages.py.
"""
_current = "en"
_opencc = None

ZH = {
    # settings window
    "Discord Translator – Settings": "Discord 翻译器 – 设置",
    "Overlay": "悬浮窗", "Messages": "消息", "Translation": "翻译", "Audio": "音频", "Hotkeys": "快捷键",
    "Starting…": "正在启动…",
    "Move / resize overlay with the mouse": "用鼠标移动 / 调整悬浮窗大小",
    "Position / size": "位置 / 大小", "Font": "字体", "Font size": "字号", "Bold": "粗体",
    "Text colour": "文字颜色", "Accent colour": "强调色", "Background darkness": "背景深度",
    "Black outline around text (easier to read over the game)": "文字加黑色描边（在游戏画面上更易读）",
    "Messages stack from": "消息排列方向", "Bottom (newest at bottom)": "底部（最新的在下方）", "Top": "顶部",
    "Show a test message": "显示测试消息",
    "The game must be in Borderless or Windowed mode for the overlay to appear on top. "
    "Exclusive fullscreen hides every desktop window.":
        "游戏必须使用无边框或窗口模式，悬浮窗才能显示在上方。独占全屏会遮住所有桌面窗口。",
    "Message stays for": "消息停留时间",
    "0 = never disappears (only pushed out by newer messages).": "0 = 不会消失（只会被新消息顶掉）。",
    "Fade-out time": "淡出时间", "Max messages shown": "最多显示消息数",
    "Show speech in my language too (untick = only show translated speech)":
        "也显示我的语言的语音（取消勾选 = 只显示翻译过的内容）",
    "Show the original-language text under the translation": "在译文下方显示原文",
    "Show language tag (e.g. ZH→EN)": "显示语言标签（例如 EN→ZH）",
    "Show status notices in the overlay": "在悬浮窗中显示状态提示",
    "Mark who is speaking with a coloured letter (recognised by voice)": "用彩色字母标出说话的人（通过声音识别）",
    "Works best on sentences of a few seconds. Very short remarks may get no letter. “Clear messages” starts the letters again from A.": "对几秒钟以上的句子效果最好，很短的话可能不会标字母。“清除消息”会让字母重新从 A 开始。",
    "Save a transcript to the “transcripts” folder": "把文字记录保存到“transcripts”文件夹",
    "Transcripts record what other people said. Only turn this on if the people you talk to are fine with it.":
        "文字记录会保存其他人说的话。只有在对方同意的情况下才开启。",
    "My language": "我的语言",
    "Everything else is translated into this language. The app's menus switch to it after a restart, "
    "where a translation exists.": "其他语言都会翻译成这种语言。重启后程序界面也会切换到该语言（如果有翻译）。",
    "Other languages I hear": "我会听到的其他语言",
    "Optional. Comma-separated codes, e.g. “zh, fr” (zh = Mandarin, ja, ko, es…). Listing them stops "
    "short phrases being mistaken for another language. Leave empty to allow any language.":
        "可选。用逗号分隔的语言代码，例如“en, ja”（en = 英语，ja、ko、es…）。填写后可以避免短句被误判为别的语言。留空表示允许任何语言。",
    "Translate other languages into my language": "把其他语言翻译成我的语言",
    "Performance": "性能", "Quality": "高质量", "Balanced": "均衡", "Light (no GPU)": "轻量（无显卡）",
    "Quality: most accurate, for strong NVIDIA cards. Balanced: about a third of the GPU work, slightly "
    "less accurate. Light: runs on the processor only, least accurate.":
        "高质量：最准确，适合高端 NVIDIA 显卡。均衡：显卡负载约为三分之一，准确度略低。轻量：只使用处理器，准确度最低。",
    "Speech model": "语音模型", "large-v3 – most accurate": "large-v3 – 最准确",
    "large-v3-turbo – fast, nearly as accurate": "large-v3-turbo – 快速，准确度接近",
    "small – lightest": "small – 最轻量",
    "Run on": "运行设备", "Auto (GPU if available)": "自动（有显卡就用显卡）", "GPU": "显卡", "CPU": "处理器",
    "CPU threads": "处理器线程数",
    "Live preview while someone is still talking": "对方说话时实时预览",
    "Preview refresh every": "预览刷新间隔", "Vocabulary hints": "词汇提示",
    "English names and game terms that help the model spell things correctly (about 150 words at most).":
        "英文名称和游戏术语，帮助模型正确拼写（最多约 150 个词）。",
    "Listen to app": "监听的程序",
    "Listen to ALL system audio instead (includes game sound)": "改为监听所有系统声音（包括游戏声音）",
    "Input level": "输入音量", "Ignore audio quieter than": "忽略低于此音量的声音",
    "Speech is detected by how it sounds, not how loud it is, so this rarely needs changing. Raise it only "
    "to ignore faint background sound.": "语音是根据声音特征而不是音量来识别的，一般不需要修改。只有想忽略微弱的背景声时才调高。",
    "Pause that ends a sentence": "多长的停顿算一句话结束", "Longest single message": "单条消息最长时间",
    "Show / hide overlay": "显示 / 隐藏悬浮窗", "Move / resize mode": "移动 / 调整大小模式",
    "Clear messages": "清除消息", "Pause / resume listening": "暂停 / 继续监听",
    "Could not register: {} (already used by another app, or unsupported key).":
        "无法注册：{}（已被其他程序占用，或不支持该按键）。",
    "Hotkeys work while the game is focused.": "游戏在前台时快捷键也有效。",
    # tray
    "Show overlay": "显示悬浮窗", "Move / resize overlay": "移动 / 调整悬浮窗",
    "Pause listening": "暂停监听", "Settings…": "设置…", "Open transcripts folder": "打开文字记录文件夹",
    "Quit": "退出",
    # status
    "Paused": "已暂停", "Listening resumed": "已继续监听",
    "Loading speech model “{}”… (the first run downloads it)": "正在加载语音模型“{}”…（首次运行需要下载）",
    "Speech model ready on GPU": "语音模型已在显卡上就绪",
    "Speech model ready on CPU (slower)": "语音模型已在处理器上就绪（较慢）",
    "Could not load the speech model: {}": "无法加载语音模型：{}",
    "Loading translation model… (the first run downloads it)": "正在加载翻译模型…（首次运行需要下载）",
    "Translation model ready": "翻译模型已就绪",
    "Downloading GPU libraries (one time): {} / {} MB": "正在下载显卡运行库（仅一次）：{} / {} MB",
    "Could not download GPU libraries: {}": "无法下载显卡运行库：{}",
    "Waiting for {} to start…": "正在等待 {} 启动…", "Listening to {}": "正在监听 {}",
    "all system audio": "所有系统声音", "{} closed": "{} 已关闭",
    "Audio capture error: {}": "音频采集出错：{}", "Transcription error: {}": "转写出错：{}",
    # overlay samples
    "This is where subtitles will appear.": "字幕会显示在这里。",
    "Drag to move, drag an edge to resize.": "拖动可移动，拖动边缘可调整大小。",
    # first-run setup
    "Welcome": "欢迎", "Discord Translator – Setup": "Discord 翻译器 – 首次设置",
    "Live translated subtitles for Discord voice chat.": "为 Discord 语音聊天提供实时翻译字幕。",
    "What is your language?": "你的语言是什么？",
    "Everything people say in other languages is translated into it.": "别人用其他语言说的话都会翻译成这种语言。",
    "Which other languages will you hear? (optional)": "你会听到哪些其他语言？（可选）",
    "Leave everything unticked to allow any language.": "全部不勾选表示允许任何语言。",
    "Performance mode": "性能模式",
    "NVIDIA graphics card found: {}": "检测到 NVIDIA 显卡：{}",
    "No NVIDIA graphics card found. The app will use the processor.": "没有检测到 NVIDIA 显卡，程序将使用处理器。",
    "Save transcripts of conversations to a file": "把对话文字记录保存到文件",
    "Start": "开始",
    "The first start downloads the speech models (1–4 GB). This happens once.":
        "首次启动会下载语音模型（1–4 GB），只需下载一次。",
    "recommended": "推荐",
    # main window
    "Sound from Discord": "Discord 的声音",
    "No speech heard yet. Join a voice channel and it will show up here.":
        "还没有听到语音。加入语音频道后会显示在这里。",
    "Show a test subtitle": "显示测试字幕", "Move / resize subtitles": "移动 / 调整字幕", "Pause": "暂停",
    "Lock subtitles in place": "锁定字幕位置",
    "Drag the dashed box to where you want subtitles, drag its edges to resize it, then click the button "
    "again to lock it in place.": "把虚线框拖到你想显示字幕的位置，拖动边缘可调整大小，然后再点一次按钮锁定位置。",
    "Subtitles stay for": "字幕停留时间", "Text size": "文字大小",
    "Also show speech that is already in my language": "也显示本来就是我的语言的语音",
    "Mark who is speaking with a coloured letter": "用彩色字母标出说话的人",
    "Advanced settings…": "高级设置…", "Custom (set in Advanced)": "自定义（在高级设置中）",
    "Any language (click to choose)": "任何语言（点击选择）",
    "Good to know": "使用提示",
    "• Set your game to Borderless or Windowed mode, or the subtitles stay hidden behind it.":
        "• 请把游戏设为无边框或窗口模式，否则字幕会被游戏挡住。",
    "• {} moves the subtitles, {} hides them, {} clears them, {} pauses.":
        "• {} 移动字幕，{} 隐藏字幕，{} 清除字幕，{} 暂停。",
    "• Closing this window keeps the app running. Find it again by the icon next to the clock.":
        "• 关闭这个窗口后程序仍在运行，可以通过时钟旁边的图标重新打开。",
    "Downloading {}: {} / {} MB": "正在下载{}：{} / {} MB",
    "Speech heard at {}": "在 {} 听到语音", "Last subtitle ({}): {}": "最新字幕（{}）：{}",
    "Tick the languages other people speak. Leave everything unticked to allow any language (slightly less "
    "reliable on short phrases).": "勾选其他人说的语言。全部不勾选表示允许任何语言（短句的识别会略差一些）。",
    "Open Discord Translator": "打开 Discord 翻译器",
    "Still running. Click this icon to open it again, or right-click it to quit.":
        "程序仍在运行。点击这个图标可以重新打开，右键点击可以退出。",
    "This is a test subtitle. Real ones appear here when someone speaks.": "这是一条测试字幕。有人说话时，字幕会显示在这里。",
    "speech model": "语音模型", "translation model": "翻译模型", "GPU libraries": "显卡运行库",
    "Optional. Ticking them stops short phrases being mistaken for another language.":
        "可选。勾选后可以避免短句被误判为别的语言。",
}

STRINGS = {"zh": ZH}


def set_language(code):
    global _current
    _current = code or "en"


def tr(text):
    if _current == "en" or not text:
        return text
    table = STRINGS.get(_current.split("-")[0])
    if not table:
        return text
    out = table.get(text, text)
    if _current == "zh-TW" and out is not text:
        global _opencc
        try:
            if _opencc is None:
                import opencc
                _opencc = opencc.OpenCC("s2twp")
            out = _opencc.convert(out)
        except Exception:  # noqa: BLE001
            pass
    return out
