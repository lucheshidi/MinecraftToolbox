
# QFluentWidgets 在 Qt Designer 中的控件提升对照表

在 Qt Designer 中使用 **QFluentWidgets**（PyQt-Fluent-Widgets / PySide-Fluent-Widgets）时，静态可视化控件通常通过 **“提升为...”** 替换原生 Qt 控件（头文件默认填写 `qfluentwidgets`，除非特别注明）。弹窗、菜单、气泡提示等动态组件则直接通过 Python 代码调用。

## 1. 基础输入与按钮类

| 原生 Qt 控件 (基类) | 提升后的类名 (`qfluentwidgets`) | 说明 |
| :--- | :--- | :--- |
| `QPushButton` | `PushButton` / `PrimaryPushButton` | 标准按钮 / 主题强调色按钮 |
| `QPushButton` | `TransparentPushButton` / `ToggleButton` | 透明背景按钮 / 状态切换按钮 |
| `QPushButton` | `HyperlinkButton` / `PillPushButton` | 超链接按钮 / 胶囊形状按钮 |
| `QPushButton` | `DropDownPushButton` / `SplitPushButton` | 下拉按钮 / 拆分按钮 |
| `QToolButton` | `ToolButton` / `PrimaryToolButton` | 图标工具按钮 / 强调色工具按钮 |
| `QToolButton` | `TransparentToolButton` / `DropDownToolButton` | 透明工具按钮 / 带下拉箭头工具按钮 |
| `QToolButton` | `ToggleToolButton` / `SplitToolButton` | 切换工具按钮 / 拆分工具按钮 |
| `QCheckBox` | `CheckBox` | Fluent 风格复选框 |
| `QRadioButton` | `RadioButton` | Fluent 风格单选按钮 |
| `QComboBox` | `ComboBox` / `EditableComboBox` | 下拉选择框 / 可编辑下拉框 |
| `QSlider` | `Slider` | 滑动条 |
| `QWidget` | `SwitchButton` | 开关按钮（通常用 `QWidget` 占位提升） |

## 2. 文本与输入框类

| 原生 Qt 控件 (基类) | 提升后的类名 (`qfluentwidgets`) | 说明 |
| :--- | :--- | :--- |
| `QLabel` | `BodyLabel` / `CaptionLabel` / `StrongBodyLabel` | 正文、说明文字、加粗正文标签 |
| `QLabel` | `SubtitleLabel` / `TitleLabel` / `LargeTitleLabel` / `DisplayLabel` | 各级标题标签（自动适配深浅色主题） |
| `QLabel` | `ImageLabel` / `AvatarWidget` / `PixmapLabel` | 圆角图片标签 / 圆形头像组件 |
| `QLineEdit` | `LineEdit` / `SearchLineEdit` / `PasswordLineEdit` | 单行输入框 / 带搜索按钮输入框 / 密码框 |
| `QTextEdit` | `TextEdit` | 富文本编辑框 |
| `QPlainTextEdit` | `PlainTextEdit` | 纯文本编辑框 |
| `QSpinBox` | `SpinBox` / `CompactSpinBox` | 整数微调框 / 紧凑型微调框 |
| `QDoubleSpinBox` | `DoubleSpinBox` / `CompactDoubleSpinBox` | 浮点数微调框 / 紧凑型微调框 |

## 3. 日期与时间类

| 原生 Qt 控件 (基类) | 提升后的类名 (`qfluentwidgets`) | 说明 |
| :--- | :--- | :--- |
| `QPushButton` / `QWidget` | `DatePicker` / `ZhDatePicker` | 滚轮式日期选择器（英文 / 中文格式） |
| `QPushButton` / `QWidget` | `CalendarPicker` | 日历面板日期选择器 |
| `QPushButton` / `QWidget` | `TimePicker` / `AMTimePicker` | 24小时制 / 12小时制时间选择器 |
| `QDateEdit` | `DateEdit` / `CompactDateEdit` | 输入式日期编辑框 |
| `QTimeEdit` | `TimeEdit` / `CompactTimeEdit` | 输入式时间编辑框 |
| `QDateTimeEdit` | `DateTimeEdit` / `CompactDateTimeEdit` | 日期时间编辑框 |

## 4. 视图、容器与导航类

| 原生 Qt 控件 (基类) | 提升后的类名 (`qfluentwidgets`) | 说明 |
| :--- | :--- | :--- |
| `QListWidget` / `QListView` | `ListWidget` / `ListView` | Fluent 风格列表视图 |
| `QTableWidget` / `QTableView` | `TableWidget` / `TableView` | Fluent 风格表格视图 |
| `QTreeWidget` / `QTreeView` | `TreeWidget` / `TreeView` | Fluent 风格树形视图 |
| `QScrollArea` | `ScrollArea` / `SmoothScrollArea` / `SingleDirectionScrollArea` | 平滑滚动区域 |
| `QFrame` / `QWidget` | `CardWidget` / `ElevatedCardWidget` / `SimpleCardWidget` | 各类卡片容器 |
| `QWidget` | `HeaderCardWidget` | 带标题栏的卡片容器 |
| `QWidget` | `SegmentedWidget` / `Pivot` | 分段导航栏 / 顶部选项卡导航 |
| `QWidget` | `BreadcrumbBar` | 面包屑导航栏 |
| `QTabBar` / `QWidget` | `TabBar` | 浏览器风格多标签页栏 |
| `QStackedWidget` | `PopUpAniStackedWidget` / `OpacityAniStackedWidget` | 带弹出或淡入动画的堆叠窗口 |

## 5. 状态与进度指示类

| 原生 Qt 控件 (基类) | 提升后的类名 (`qfluentwidgets`) | 说明 |
| :--- | :--- | :--- |
| `QProgressBar` | `ProgressBar` / `IndeterminateProgressBar` | 确定进度条 / 不确定循环进度条 |
| `QWidget` | `ProgressRing` / `IndeterminateProgressRing` | 圆形进度环 / 加载转圈指示器 |
| `QWidget` | `InfoBadge` / `DotInfoBadge` / `IconInfoBadge` | 消息角标 / 红点提示 |
| `QWidget` | `HorizontalSeparator` / `VerticalSeparator` | 水平分割线 / 垂直分割线 |

## 6. 多媒体组件（注意头文件不同）

使用视频或音频播放栏时，提升时的**头文件需填写 `qfluentwidgets.multimedia`**：

| 原生 Qt 控件 (基类) | 提升后的类名 (`qfluentwidgets.multimedia`) | 说明 |
| :--- | :--- | :--- |
| `QWidget` | `VideoWidget` | 视频播放窗口 |
| `QWidget` | `SimpleMediaPlayBar` / `StandardMediaPlayBar` | 简易 / 标准媒体播放控制栏 |

## 注意事项

1. **构造函数限制**：`SettingCard`（设置卡）、`FluentWindow`（主窗口框架）、`Dialog`（弹窗）、`RoundMenu`（菜单）、`InfoBar`（消息条）等组件由于构造函数包含必选参数，**无法**在 Qt Designer 中直接提升，需在 Python 代码中实例化并加入布局。
2. **图标设置**：在 Designer 中提升按钮后，图标通常需要在加载 `.ui` 文件后的 Python 代码中通过 `btn.setIcon(FluentIcon.ADD)` 进行设置。
