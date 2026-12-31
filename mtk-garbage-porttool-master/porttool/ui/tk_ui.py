# 导入必要的库和模块
import queue
import webbrowser
import threading
import os
import tempfile
from tkinter import (
    ttk,
    Toplevel,
    scrolledtext,
    StringVar,
    IntVar,
    BooleanVar,
    Canvas,
    Text,
    PhotoImage,
    Label,
    WORD,
)
from tkinter.filedialog import askopenfilename as _tk_askopenfilename, askdirectory as _tk_askdirectory
from tkinter import messagebox
from os import getcwd
from pathlib import Path
from multiprocessing.dummy import DummyProcess

# 导入自定义模块
from ..core.configs import global_flags, support_chipset, support_chipset_portstep
from ..core.logtag import split_tag, tagline
from ..core.utils import portutils, tool_version
from .update import (
    fetch_update_info,
    render_markdown,
    version_status,
    download_update,
    stage_update,
    launch_update_installer,
    discard_update_files,
)

_ASSETS_DIR = Path(__file__).resolve().parent.parent / 'assets'

# 原生文件对话框存活计数：日志区的悬停聚焦不能在此期间抢焦点，
# 否则 Windows 会把主窗口激活到文件对话框前面。
_native_dialog_depth = 0

def _askopenfilename(parent=None, **kwargs):
    """统一入口：给原生文件对话框指定父窗口，并标记其存活期。"""
    global _native_dialog_depth
    _native_dialog_depth += 1
    try:
        return _tk_askopenfilename(parent=parent, **kwargs)
    finally:
        _native_dialog_depth -= 1

def _askdirectory(parent=None, **kwargs):
    """统一入口：给原生目录对话框指定父窗口，并标记其存活期。"""
    global _native_dialog_depth
    _native_dialog_depth += 1
    try:
        return _tk_askdirectory(parent=parent, **kwargs)
    finally:
        _native_dialog_depth -= 1

class FileChooser(Toplevel):
    """文件选择弹窗类：用于选择底包、移植源文件"""
    def __init__(self, parent, pack_type, chipset=None):
        super().__init__(parent)
        # 绑定到主窗口：避免主窗口被激活后把文件选择弹窗压到后面
        self.transient(parent.winfo_toplevel())
        self.title("请选择底包的boot, system和要移植的源")
        self.pack_type = pack_type  # 接收输出类型（zip/img）
        # 当前移植方案是否 recovery-only：仅需选择底包Recovery + 移植Recovery 两个镜像
        self.is_recovery = bool(
            support_chipset_portstep.get(chipset, {}).get('flags', {}).get('recovery_only_mode', False)
        ) if chipset else False
        if self.is_recovery:
            self.title("请选择底包Recovery镜像和移植Recovery镜像")
        # 当前移植方案是否 kernel-only：只需底包boot + 移植源boot（无 system 参与）
        self.is_kernel_only = bool(
            support_chipset_portstep.get(chipset, {}).get('flags', {}).get('kernel_only_mode', False)
        ) if chipset else False
        if self.is_kernel_only:
            self.title("请选择底包boot镜像和移植源boot镜像")
        # 移植源类型（仅img输出时可切换，zip输出时强制为zip）
        self.source_type = StringVar(value='zip')
        # 底包相关变量
        self.baseboot = StringVar()
        self.basesys = StringVar()
        # 移植源相关变量
        self.portzip = StringVar()    # zip卡刷包路径
        self.portboot = StringVar()   # 单镜像boot.img路径
        self.portsys = StringVar()    # 单镜像system.img路径
        
        # 自动填充已存在的底包路径（如果base目录有对应的img）；LK去警告模式无需预填
        basesys_path = Path("base/system.img")
        baseboot_path = Path("base/boot.img")
        if basesys_path.exists():
            self.basesys.set(basesys_path.absolute())
        if baseboot_path.exists():
            self.baseboot.set(baseboot_path.absolute())
        
        self.frame = []  # 存储所有文件选择的frame组件
        self.__setup_widgets()
        self.focus()  # 聚焦当前弹窗
    
    def __setup_widgets(self):
        """初始化弹窗内的所有UI组件"""
        def __match(val) -> str:
            """根据索引返回对应的标签文本"""
            match val:
                case 0: return "底包boot镜像"
                case 1: return "底包system镜像"
                case 2: return "移植包(zip)"
                case 3: return "移植用boot.img"
                case 4: return "移植用system.img"
                case _: return ""
        
        def __choose_file(val: StringVar, index: int = 0):
            """文件选择按钮回调：选择文件并更新对应变量"""
            # #170 后顺手：按框类型过滤后缀（boot/recovery 含 .bin，system 仅 .img，移植包 .zip）
            _ft = {
                0: [("Boot/Recovery 镜像", "*.img *.bin"), ("所有文件", "*.*")],
                1: [("System 镜像", "*.img *.bin"), ("所有文件", "*.*")],
                2: [("移植包 ZIP", "*.zip"), ("所有文件", "*.*")],
                3: [("Boot/Recovery 镜像", "*.img *.bin"), ("所有文件", "*.*")],
                4: [("System 镜像", "*.img *.bin"), ("所有文件", "*.*")],
            }.get(index, [("所有文件", "*.*")])
            path = _askopenfilename(parent=self, initialdir=getcwd(), filetypes=_ft)
            if path:
                val.set(path)
            self.focus()
        
        def __toggle_source_type():
            """切换移植源类型时的UI显示逻辑（仅img输出时生效）"""
            if self.pack_type != 'img':
                return
            
            zip_frame = self.frame[2][0]        # zip移植包选择框
            img_boot_frame = self.frame[3][0]   # 单镜像boot选择框
            img_sys_frame = self.frame[4][0]    # 单镜像system选择框
            
            if self.is_kernel_only:
                # kernel-only：移植源仅需 boot（zip 或 img-boot），不显示移植用system
                if self.source_type.get() == 'zip':
                    zip_frame.pack(side='top', fill='x', padx=5, pady=5)
                    img_boot_frame.pack_forget()
                    img_sys_frame.pack_forget()
                else:
                    zip_frame.pack_forget()
                    img_boot_frame.pack(side='top', fill='x', padx=5, pady=5)
                    img_sys_frame.pack_forget()
                return
            if self.source_type.get() == 'zip':
                zip_frame.pack(side='top', fill='x', padx=5, pady=5)
                img_boot_frame.pack_forget()
                img_sys_frame.pack_forget()
            else:
                zip_frame.pack_forget()
                img_boot_frame.pack(side='top', fill='x', padx=5, pady=5)
                img_sys_frame.pack(side='top', fill='x', padx=5, pady=5)
        
        # 初始化所有文件选择的frame（底包boot、底包system、zip源、img boot、img system）
        for index, current_var in enumerate([
            self.baseboot, self.basesys, self.portzip, self.portboot, self.portsys
        ]):
            frame = ttk.Frame(self)
            label = ttk.Label(frame, text=__match(index), width=16)
            entry = ttk.Entry(frame, textvariable=current_var, width=40)
            button = ttk.Button(frame, text="选择文件", command=lambda x=current_var, i=index: __choose_file(x, i))
            self.frame.append([frame, label, entry, button])
        
        # ========== Recovery 模式布局：只显示 底包Recovery + 移植Recovery ==========
        if self.is_recovery:
            # 标签改为 Recovery 语义
            self.frame[0][1].config(text="底包Recovery镜像")
            self.frame[3][1].config(text="移植Recovery镜像")
            for i in (self.frame[0], self.frame[3]):
                for idx, widget in enumerate(i):
                    if idx == 0:  # frame组件
                        widget.pack(side='top', fill='x', padx=5, pady=5)
                    elif idx == 2:  # entry输入框
                        widget.pack(side='left', fill='x', padx=5, pady=5)
                    else:  # label/button
                        widget.pack(side='left', padx=5, pady=5)
            ttk.Label(
                self,
                text="说明：仅支持输出 img 镜像。底包Recovery提供与设备匹配的内核和boot参数，移植Recovery提供第三方ramdisk（如TWRP）。",
                foreground="blue"
            ).pack(side='top', fill='x', padx=5, pady=5)
            # 底部确定按钮
            bottomframe = ttk.Frame(self)
            bottombutton = ttk.Button(bottomframe, text='确定', command=self.destroy)
            bottombutton.pack(side='right', padx=5, pady=5)
            bottomframe.pack(side='bottom', fill='x', padx=5, pady=5)
            return

        # ========== kernel-only 模式布局：只需 底包boot + 移植源boot（无 system 参与） ==========
        if self.is_kernel_only:
            # 底包：只显示 boot 框
            for idx, widget in enumerate(self.frame[0]):
                if idx == 0:
                    widget.pack(side='top', fill='x', padx=5, pady=5)
                elif idx == 2:
                    widget.pack(side='left', fill='x', padx=5, pady=5)
                else:
                    widget.pack(side='left', padx=5, pady=5)
            self.frame[1][0].pack_forget()  # 隐藏底包system
            # 移植源类型选择（zip/img 均可）
            sourcetype_frame = ttk.Frame(self)
            ttk.Label(sourcetype_frame, text="移植源类型：", width=16).pack(side='left', padx=5, pady=5)
            ttk.Radiobutton(
                sourcetype_frame, text="zip卡刷包", variable=self.source_type, value='zip',
                command=__toggle_source_type
            ).pack(side='left', padx=5)
            ttk.Radiobutton(
                sourcetype_frame, text="单独img镜像", variable=self.source_type, value='img',
                command=__toggle_source_type
            ).pack(side='left', padx=5)
            sourcetype_frame.pack(side='top', fill='x', padx=5, pady=5)
            # 移植源框（zip 包 / 移植用boot），隐藏移植用system
            for i in (self.frame[2], self.frame[3]):
                for idx, widget in enumerate(i):
                    if idx == 0:
                        widget.pack(side='top', fill='x', padx=5, pady=5)
                    elif idx == 2:
                        widget.pack(side='left', fill='x', padx=5, pady=5)
                    else:
                        widget.pack(side='left', padx=5, pady=5)
            self.frame[4][0].pack_forget()  # 隐藏移植用system
            __toggle_source_type()  # 按当前源类型修正显示
            ttk.Label(
                self,
                text="说明：仅移植内核只需底包boot与移植源boot，输出 boot.img（无需 system）。",
                foreground="blue"
            ).pack(side='top', fill='x', padx=5, pady=5)
            # 底部确定按钮
            bottomframe = ttk.Frame(self)
            bottombutton = ttk.Button(bottomframe, text='确定', command=self.destroy)
            bottombutton.pack(side='right', padx=5, pady=5)
            bottomframe.pack(side='bottom', fill='x', padx=5, pady=5)
            return

        # 布局底包相关frame（固定显示）
        for i in self.frame[:2]:
            for idx, widget in enumerate(i):
                if idx == 0:  # frame组件
                    widget.pack(side='top', fill='x', padx=5, pady=5)
                elif idx == 2:  # entry输入框
                    widget.pack(side='left', fill='x', padx=5, pady=5)
                else:  # label/button
                    widget.pack(side='left', padx=5, pady=5)
        
        # 根据输出类型控制移植源类型选择框的显示
        if self.pack_type == 'img':
            # img输出：显示移植源类型选择框
            sourcetype_frame = ttk.Frame(self)
            ttk.Label(sourcetype_frame, text="移植源类型：", width=16).pack(side='left', padx=5, pady=5)
            ttk.Radiobutton(
                sourcetype_frame, 
                text="zip卡刷包", 
                variable=self.source_type, 
                value='zip', 
                command=__toggle_source_type
            ).pack(side='left', padx=5)
            ttk.Radiobutton(
                sourcetype_frame, 
                text="单独img镜像", 
                variable=self.source_type, 
                value='img', 
                command=__toggle_source_type
            ).pack(side='left', padx=5)
            sourcetype_frame.pack(side='top', fill='x', padx=5, pady=5)
        else:
            # zip输出：隐藏移植源类型选择，显示提示文本
            tip_frame = ttk.Frame(self)
            ttk.Label(
                tip_frame, 
                text="提示：输出zip时仅支持zip格式的移植源", 
                foreground="blue"
            ).pack(side='left', padx=5, pady=5)
            tip_frame.pack(side='top', fill='x', padx=5, pady=5)
        
        # 布局移植源相关frame
        for i in self.frame[2:]:
            for idx, widget in enumerate(i):
                if idx == 0:  # frame组件
                    if self.pack_type == 'zip':
                        # zip输出：仅显示zip移植包选择框
                        if i == self.frame[2]:
                            widget.pack(side='top', fill='x', padx=5, pady=5)
                        else:
                            widget.pack_forget()
                    else:
                        # img输出：默认显示zip选择框，img选择框初始隐藏
                        if i == self.frame[2]:
                            widget.pack(side='top', fill='x', padx=5, pady=5)
                        else:
                            widget.pack_forget()
                elif idx == 2:  # entry输入框
                    widget.pack(side='left', fill='x', padx=5, pady=5)
                else:  # label/button
                    widget.pack(side='left', padx=5, pady=5)
        
        # 底部确定按钮
        bottomframe = ttk.Frame(self)
        bottombutton = ttk.Button(bottomframe, text='确定', command=self.destroy)
        bottombutton.pack(side='right', padx=5, pady=5)
        bottomframe.pack(side='bottom', fill='x', padx=5, pady=5)
    
    def get(self) -> tuple:
        """获取选择的文件路径和源类型
        返回格式：(baseboot, basesys, port_source, source_type)
        """
        self.wait_window(self)
        # Recovery 模式：底包Recovery + 移植Recovery，强制 img 源/输出
        if self.is_recovery:
            return [self.baseboot.get(), '', self.portboot.get(), 'img']
        # kernel-only 模式：只需底包boot + 移植源boot（无 system 参与）
        if self.is_kernel_only:
            if self.source_type.get() == 'zip':
                return [self.baseboot.get(), '', self.portzip.get(), 'zip']
            else:
                return [self.baseboot.get(), '', (self.portboot.get(), ''), 'img']
        # zip输出时强制source_type为zip
        if self.pack_type == 'zip':
            return [self.baseboot.get(), self.basesys.get(), self.portzip.get(), 'zip']
        else:
            if self.source_type.get() == 'zip':
                return [self.baseboot.get(), self.basesys.get(), self.portzip.get(), 'zip']
            else:
                return [self.baseboot.get(), self.basesys.get(), (self.portboot.get(), self.portsys.get()), 'img']

# 日志过滤复选框取值 -> LogLabel 过滤类别（三个复选框共用一个 IntVar，天然互斥；0=显示全部）
_LOG_FILTER_MAP = {1: 'prop', 2: 'warn', 3: 'error'}

class LogLabel(scrolledtext.ScrolledText):
    """带滚动条的日志显示组件（线程安全：任意线程 print 只入队，主线程批量写入）

    支持按类别过滤：全部 / 只看设备属性 / 只看警告 / 只看错误。
    类别完全由来源处的隐藏标记决定（见 porttool/core/logtag.py），接收端不做任何关键词猜测：
    没有标记的行只在「全部」视图显示，不进任何过滤视图。
    完整历史保存在 _records，切换过滤时按历史重绘，已输出的日志同样受过滤影响。
    """

    def __init__(self, parent):
        super().__init__(parent)
        self._log_q = queue.Queue()
        self._records = []            # 完整历史：[(文本, 类别, 是否自带换行)]
        self._filter = None           # None=全部；'prop'/'warn'/'error'
        self._last_ended_nl = False   # 上一块是否已以换行结尾（用于丢弃 print 的行结束符）
        # 主线程轮询队列（Python 3.15 起子线程直接调任何 tkinter API 都会抛 RuntimeError）
        self.after(100, self._log_pump)

    def write(self, *vars, end='\n'):
        """自定义写入日志方法（任意线程可调，写入交给主线程 pump）

        队列里存 (正文, end) 二元组，由主线程按入队顺序统一处理。
        print() 会分两次调用 write（正文一次、行结束符一次），若在这里就把 end 拼上，
        行结束符会被补成两个换行，「全部」视图每条日志后就多出空行。
        """
        self._log_q.put((''.join(vars), end))

    def _split_records(self, chunk):
        """把一次 write 的文本拆成 [(文本, 类别, 是否自带换行)]，保留原始换行结构。

        chunk 开头的类别标记对整块所有行生效（多行输出如 traceback 整体归类）；
        标记在入库前剥离，用户永远看不到。空行不归类。
        """
        kind, clean = split_tag(chunk)
        out = []
        parts = clean.split('\n')
        for i, part in enumerate(parts):
            nl = i < len(parts) - 1
            if not part and not nl:
                continue  # chunk 以 \n 结尾时切出的末尾空片段
            out.append((part, kind if part.strip() else None, nl))
        return out

    def _log_pump(self):
        """主线程：批量把队列中的日志写入 Text"""
        try:
            while True:
                text, end = self._log_q.get_nowait()
                if text == '\n' and self._last_ended_nl:
                    continue  # print 的行结束符：上一块已以换行结尾，丢弃，避免多出空行
                # 正文自带换行时不再补 end（print 的行结束符、symlink_fix/utils 的 write(x+'\n')）
                chunk = text if text.endswith('\n') else text + end
                self._last_ended_nl = chunk.endswith('\n')
                shown = []
                for rec in self._split_records(chunk):
                    self._records.append(rec)
                    if self._filter is None or rec[1] == self._filter:
                        shown.append(rec[0] + ('\n' if rec[2] else ''))
                if shown:
                    self.insert('end', ''.join(shown))
                    self.see('end')  # 自动滚动到末尾
        except queue.Empty:
            pass
        self.after(100, self._log_pump)

    def set_filter(self, name):
        """切换显示过滤（None/'prop'/'warn'/'error'），并按完整历史重绘。"""
        self._filter = name
        self._rerender()

    def _rerender(self):
        """按当前过滤条件重绘全部历史日志。"""
        self.delete('1.0', 'end')
        buf = [t + ('\n' if nl else '') for t, cat, nl in self._records
               if self._filter is None or cat == self._filter]
        if buf:
            self.insert('end', ''.join(buf))
        self.see('end')

    def clear(self):
        """清空日志：先丢弃队列中尚未写入的行，再清空 Text 与历史。"""
        try:
            while True:
                self._log_q.get_nowait()
        except queue.Empty:
            pass
        self._records.clear()
        self._last_ended_nl = False
        self.delete('1.0', 'end')

    def flush(self):
        """兼容stdout的flush方法"""
        pass

class MyUI(ttk.Labelframe):
    """主UI框架类"""
    def __init__(self, parent):
        super().__init__(parent, text="MTK 低端机移植工具")
        self.update_source = StringVar(value='GitHub')  # 更新源：GitHub / Gitee
        self._update_lock = threading.Lock()  # 更新检查互斥锁（静默/手动串行）
        # 主线程调度队列：子线程一律把要执行的 tkinter 回调放进队列，由主线程 after 轮询执行
        # （Python 3.15 起子线程直接调用任何 tkinter API 都会抛 RuntimeError，含 event_generate/after）
        self._main_q = queue.Queue()
        self.after(100, self._main_pump)
        # 用 labelwidget 实现标题+检查更新按钮（必须在 super 之后创建，parent=self）
        self._header_frame = ttk.Frame(self)
        # 左上角 LOGO（点击跳转作者主页）
        try:
            _logo_img = PhotoImage(file=str(_ASSETS_DIR / 'app_header.png'))
            self._logo_label = ttk.Label(self._header_frame, image=_logo_img, cursor='hand2')
            self._logo_label.image = _logo_img  # 防止被垃圾回收
            self._logo_label.pack(side='left', padx=(2, 6))
            self._logo_label.bind('<Button-1>', lambda e: webbrowser.open('https://github.com/LJY-33684'))
        except Exception:
            pass  # LOGO 缺失时静默跳过，不阻塞启动
        self._title_label = ttk.Label(self._header_frame, text="MTK 低端机移植工具", font=('Microsoft YaHei', 9, 'bold'))
        self._title_label.pack(side='left', padx=(0, 8))
        self._check_update_btn = ttk.Button(self._header_frame, text="检查更新", width=10, command=self._on_check_update)
        self._check_update_btn.pack(side='left')
        # 更新源选择框（参照芯片类型样式）
        ttk.Label(self._header_frame, text="更新源").pack(side='left', padx=(10, 2))
        self._update_source_menu = ttk.OptionMenu(
            self._header_frame,
            self.update_source,
            'GitHub',
            'GitHub', 'Gitee'
        )
        self._update_source_menu.pack(side='left')
        # 获取移植包链接（kocleo提供；1.3-beta6p1 起）
        self._port_pkg_link = Label(
            self._header_frame,
            text="点击获取移植包（KoCleo提供）",
            foreground='#0057e7',
            cursor='hand2',
            font=('Microsoft YaHei', 9),
        )
        self._port_pkg_link.pack(side='left', padx=(10, 0))
        self._port_pkg_link.bind(
            '<Button-1>',
            lambda e: webbrowser.open('https://kc.fuquan.moe/5.%E7%A7%BB%E6%A4%8D%E5%8C%85%E5%A4%A7%E5%85%A8'),
        )
        self.configure(labelwidget=self._header_frame)
        self._set_window_icon()
        # 核心配置变量
        self.chipset_select = StringVar(value='mt65')  # 芯片类型
        self.pack_type = StringVar(value='zip')        # 输出类型（默认zip）
        self.patch_magisk = BooleanVar(value=False)    # 是否修补magisk
        self.target_arch = StringVar(value='arm64')    # magisk架构
        self.magisk_apk = StringVar(value="magisk.apk")# magisk apk路径
        self.clean_base_after = BooleanVar(value=False)  # 完成后清除base缓存目录
        self._fit_base_size_var = BooleanVar(value=bool(global_flags.get('fit_base_size', True)))  # 全局开关：按底包镜像大小打包
        self._ignore_size_var = BooleanVar(value=bool(global_flags.get('ignore_sysimg_size_limit', False)))  # 全局开关：忽略底包镜像大小限制

        # ========== 新增：防止重复点击的核心变量 ==========
        self.is_running = False  # 标记是否正在执行移植流程
        self.port_button = None  # 保存一键移植按钮对象
        
        self.item = []      # 移植条目列表
        self.itembox = []   # 移植条目复选框列表
        self.__setup_widgets()  # 初始化UI

    def _enqueue_main(self, cb):
        """子线程安全地把回调排到主线程执行"""
        self._main_q.put(cb)

    def _main_pump(self):
        """主线程：轮询执行子线程排队的回调"""
        try:
            while True:
                cb = self._main_q.get_nowait()
                try:
                    cb()
                except Exception:
                    pass
        except queue.Empty:
            pass
        self.after(100, self._main_pump)

    def __start_port(self):
        """一键移植按钮回调：执行移植逻辑（修复重复点击问题）"""
        # 1. 检查是否正在运行，防止重复点击
        if self.is_running:
            print("【提示】移植流程正在执行中，请勿重复点击！", file=self.log)
            return
        
        # 2. 检查移植条目是否为空
        if len(self.item) == 0:
            print(tagline('error', "Error: 移植条目为0，请先加载移植条目！"), file=self.log)
            return
        
        # 3. 标记为运行中，并禁用按钮（核心：防止重复点击）
        self.is_running = True
        self.port_button.config(state='disabled')
        print("【提示】开始执行移植流程...", file=self.log)
        
        try:
            # 当前移植方案（芯片类型下拉框）
            chipset = self.chipset_select.get()
            is_recovery = bool(
                support_chipset_portstep.get(chipset, {}).get('flags', {}).get('recovery_only_mode', False)
            )
            is_kernel_only = bool(
                support_chipset_portstep.get(chipset, {}).get('flags', {}).get('kernel_only_mode', False)
            )
            # 校验：Recovery 模式仅支持 img 镜像输出（zip 输出无意义）
            if is_recovery and self.pack_type.get() == 'zip':
                print(tagline('error', "错误：仅移植Recovery模式仅支持 img 镜像输出，请将输出类型切换为 img！"), file=self.log)
                self.is_running = False
                self.port_button.config(state='normal')
                return

            # 获取选择的文件路径（传递输出类型和当前方案给FileChooser）
            # 文件选择期间暂停日志区悬停聚焦，避免主窗口被激活后盖住选择框
            self._file_chooser_active = True
            try:
                files = FileChooser(self, self.pack_type.get(), chipset).get()
            finally:
                self._file_chooser_active = False
            baseboot, basesys, port_source, source_type = files
            
            # 校验：zip输出时必须用zip源
            if self.pack_type.get() == 'zip' and source_type != 'zip':
                print(tagline('error', "错误：输出zip卡刷包时仅支持zip格式的移植源！"), file=self.log)
                # 重置状态+启用按钮
                self.is_running = False
                self.port_button.config(state='normal')
                return
            
            # 检查底包文件是否存在
            if is_recovery:
                # Recovery 模式：只校验底包Recovery + 移植Recovery，不需要 system
                if not (baseboot != '' and Path(baseboot).exists()):
                    print(tagline('error', "底包Recovery镜像未选择或不存在"), file=self.log)
                    self.is_running = False
                    self.port_button.config(state='normal')
                    return
                if not (port_source != '' and Path(port_source).exists()):
                    print(tagline('error', "移植Recovery镜像未选择或不存在"), file=self.log)
                    self.is_running = False
                    self.port_button.config(state='normal')
                    return
            elif is_kernel_only:
                # kernel-only：只需底包boot，不需要底包system
                if not (baseboot != '' and Path(baseboot).exists()):
                    print(tagline('error', "底包boot镜像未选择或不存在"), file=self.log)
                    self.is_running = False
                    self.port_button.config(state='normal')
                    return
            else:
                for file_path in [baseboot, basesys]:
                    if not Path(file_path).exists() or file_path == '':
                        print(tagline('error', f"文件{file_path}未选择或不存在"), file=self.log)
                        # 重置状态+启用按钮
                        self.is_running = False
                        self.port_button.config(state='normal')
                        return
            
            # 检查移植源文件是否存在
            if is_recovery:
                pass  # 已在上面校验
            elif is_kernel_only:
                if source_type == 'zip':
                    if not Path(port_source).exists() or port_source == '':
                        print(tagline('error', f"移植包{port_source}未选择或不存在"), file=self.log)
                        # 重置状态+启用按钮
                        self.is_running = False
                        self.port_button.config(state='normal')
                        return
                else:
                    portboot, _portsys = port_source
                    if not Path(portboot).exists() or portboot == '':
                        print(tagline('error', "移植用boot.img未选择或不存在"), file=self.log)
                        # 重置状态+启用按钮
                        self.is_running = False
                        self.port_button.config(state='normal')
                        return
            elif source_type == 'zip':
                if not Path(port_source).exists() or port_source == '':
                    print(tagline('error', f"移植包{port_source}未选择或不存在"), file=self.log)
                    # 重置状态+启用按钮
                    self.is_running = False
                    self.port_button.config(state='normal')
                    return
            else:
                portboot, portsys = port_source
                if not (Path(portboot).exists() and Path(portsys).exists()) or portboot == '' or portsys == '':
                    print(tagline('error', "移植用boot.img或system.img未选择或不存在"), file=self.log)
                    # 重置状态+启用按钮
                    self.is_running = False
                    self.port_button.config(state='normal')
                    return
            
            # 日志输出选择的文件路径
            if is_recovery:
                print(f"底包Recovery路径：{baseboot}\n移植Recovery路径：{port_source}", file=self.log)
            elif is_kernel_only:
                print(f"底包boot路径：{baseboot}", file=self.log)
                if source_type == 'zip':
                    print(f"移植包路径：{port_source}", file=self.log)
                else:
                    print(f"移植用boot.img路径：{port_source[0]}", file=self.log)
            else:
                print(f"底包boot路径：{baseboot}\n底包system路径：{basesys}", file=self.log)
                if source_type == 'zip':
                    print(f"移植包路径：{port_source}", file=self.log)
                else:
                    print(f"移植用boot.img路径：{port_source[0]}\n移植用system.img路径：{port_source[1]}", file=self.log)
            
            # 配置移植参数（深拷贝，避免勾选值污染模块级全局配置）
            import copy
            newdict = copy.deepcopy(support_chipset_portstep[self.chipset_select.get()])
            for key, tkbool in self.item:
                newdict[key] = tkbool.get()
            # 按底包镜像大小打包（UI 独立开关，默认勾选）
            newdict['fit_base_size'] = self._fit_base_size_var.get()
            # 忽略底包镜像大小限制（UI 独立开关，默认不勾；与上一项同时勾选时此项优先）
            newdict['ignore_sysimg_size_limit'] = self._ignore_size_var.get()
            
            # Magisk相关配置
            newdict['patch_magisk'] = self.patch_magisk.get()
            newdict['magisk_apk'] = self.magisk_apk.get()
            newdict['target_arch'] = self.target_arch.get()
            newdict['clean_base_after'] = self.clean_base_after.get()
            
            # 校验：kernel-only 模式仅支持 img 输出（zip 输出会生成无 system 内容的坏包）
            if is_kernel_only and self.pack_type.get() == 'zip':
                print(tagline('error', "错误：仅移植内核模式（kernel-only）仅支持 img 输出，请将输出类型切换为 img！"), file=self.log)
                self.is_running = False
                self.port_button.config(state='normal')
                return
            # 确定输出类型（zip→genimg=False，img→genimg=True）
            genimg = True if self.pack_type.get() == 'img' else False

            # #61：img 输出下 generate_script 不生效（仅 zip 输出走脚本生成）——显式提示，避免静默空转（与 CLI #70 对齐）
            if genimg and newdict.get('generate_script'):
                print('【提示】generate_script 仅 zip 输出生效，img 输出下该条目将被忽略（非错误）', file=self.log)
            
            # 定义移植进程的执行函数（封装逻辑，确保流程结束后重置状态）
            def run_port_process():
                try:
                    # 启动移植逻辑（Recovery 模式：basesys 置空，移植源为单 recovery 元组）
                    _port_src = (port_source, '') if is_recovery else port_source
                    _base_sys = '' if is_recovery else basesys
                    _pu = portutils(
                        newdict, baseboot, _base_sys, _port_src, 'img' if is_recovery else source_type, genimg, self.log
                    )
                    self.last_outdir = str(_pu.outdir)
                    port_process = _pu.start
                    port_process()  # 执行移植
                except (Exception, SystemExit) as e:
                    # SystemExit 也必须捕获：子模块若直接 sys.exit()，线程会静默结束，
                    # 界面只显示"流程结束、按钮已恢复"，失败原因丢失
                    import traceback
                    print(tagline('error', f"【移植异常】执行过程出错：{str(e)}"), file=self.log)
                    # 打印完整堆栈，便于定位问题（只给一行 str(e) 很难排查）
                    print(tagline('error', traceback.format_exc()), file=self.log)
                finally:
                    # 无论成功/失败，都重置状态+启用按钮
                    self.is_running = False
                    self.port_button.config(state='normal')
                    print("【提示】移植流程结束，按钮已恢复可用！", file=self.log)
            
            # 启动移植进程（避免UI阻塞）
            DummyProcess(target=run_port_process).start()
            
        except Exception as e:
            # 捕获所有异常，确保状态重置
            import traceback
            print(tagline('error', f"【执行异常】{str(e)}"), file=self.log)
            print(tagline('error', traceback.format_exc()), file=self.log)
            self.is_running = False
            self.port_button.config(state='normal')
    
    # ========== LK去警告 功能（原版 LKTool 全功能，除清空日志） ==========
    def _lk_selected(self):
        """返回当前勾选的要处理镜像路径列表"""
        folder = self.lk_dir_var.get().strip().strip('"')
        if not folder or not Path(folder).is_dir():
            return []
        if not getattr(self, 'lk_files', None):
            return []
        return [p for p, v in self.lk_files if v.get()]

    def _lk_browse(self):
        d = _askdirectory(parent=self, title='选择固件目录（含 lk.img / lk2.img 等 LK 镜像）')
        if d:
            self.lk_dir_var.set(d)
            self._lk_detect()

    def _lk_detect(self):
        """重新检测目录中的 lk/lk2 镜像（重建勾选列表）"""
        folder = self.lk_dir_var.get().strip().strip('"')
        for w in self.lk_filebox.winfo_children():
            w.destroy()
        self.lk_files = []
        if not folder or not Path(folder).is_dir():
            self.lk_hint.config(text="目录不存在", foreground='red')
            self.lk_status.set("目录不存在")
            return
        from ..core.LKPatch import detect_lk_files, read_file, human_size
        found = detect_lk_files(folder)
        if not found:
            self.lk_hint.config(text="该目录下没有 lk.img / lk2.img", foreground='red')
            self.lk_status.set("未检测到镜像")
            return
        for p in found:
            v = BooleanVar(value=True)
            ttk.Checkbutton(self.lk_filebox, variable=v,
                            text='%s   (%s)' % (Path(p).name, human_size(Path(p).stat().st_size))
                            ).pack(side='left', padx=(0, 12))
            self.lk_files.append((p, v))
        same = ''
        if len(found) >= 2:
            try:
                d0 = read_file(found[0])
                if all(read_file(f) == d0 for f in found[1:]):
                    same = '  ·  内容完全相同（A/B 双槽，需同时刷入）'
            except OSError:
                pass
        self.lk_hint.config(text='检测到 %d 个镜像%s' % (len(found), same), foreground='#0066cc')
        self.lk_status.set('检测到 %d 个镜像' % len(found))
        print(f"【LK检测】目录 {folder} 检测到 {len(found)} 个 LK 镜像", file=self.log)

    def _lk_scan(self):
        from ..core.LKPatch import scan_report
        if not self._lk_selected():
            print(tagline('warn', "请先选择固件目录并勾选要处理的镜像"), file=self.log)
            return
        scan_report(self.lk_dir_var.get().strip().strip('"'), self.log, self._lk_selected())

    def _lk_patch(self):
        from ..core.LKPatch import patch_files, _out_dir
        sel = self._lk_selected()
        if not sel:
            print(tagline('warn', "请先选择固件目录并勾选要处理的镜像"), file=self.log)
            return
        folder = self.lk_dir_var.get().strip().strip('"')
        patch_files(folder, self.log, sel,
                    patch_a=self.lk_var_a.get(), patch_b=self.lk_var_b.get(),
                    auto_backup=self.lk_var_bak.get(), gen_report=self.lk_var_ver.get(),
                    inplace=self.lk_var_inplace.get())
        self.last_outdir = _out_dir(folder)

    def _lk_verify(self):
        from ..core.LKPatch import verify_files
        if not self._lk_selected():
            print(tagline('warn', "请先选择固件目录并勾选要处理的镜像"), file=self.log)
            return
        verify_files(self.lk_dir_var.get().strip().strip('"'), self.log, self._lk_selected())

    def _lk_restore(self):
        from ..core.LKPatch import restore_files
        sel = self._lk_selected()
        if not sel:
            print(tagline('warn', "请先选择固件目录并勾选要处理的镜像"), file=self.log)
            return
        names = '\n'.join('  ' + Path(p).name for p in sel)
        if not messagebox.askyesno("LK去警告", "将用备份覆盖以下文件：\n\n%s\n\n确认还原？" % names):
            return
        restore_files(self.lk_dir_var.get().strip().strip('"'), self.log, sel)

    def _open_last_outdir(self):
        """打开最近一次移植的输出目录 out/<时间戳>/"""
        outdir = getattr(self, 'last_outdir', None)
        if not outdir or not Path(outdir).is_dir():
            print("尚未完成移植，没有可打开的输出目录", file=self.log)
            return
        try:
            os.startfile(outdir)
        except Exception as e:
            print(tagline('error', f"打开输出目录失败：{e}"), file=self.log)

    def _oppo_browse(self):
        f = _askopenfilename(
            parent=self,
            title='选择 OPPO 系固件',
            filetypes=[('OPPO 系固件', '*.ofp *.ozip *.ops'), ('所有文件', '*.*')])
        if f:
            self.oppo_fw_var.set(f)
            self.oppo_status.set('已选择：' + os.path.basename(f))
            print(f"【OPPO解密】已选择固件：{f}", file=self.log)

    def _oppo_start(self):
        fw = self.oppo_fw_var.get().strip().strip('"')
        if not fw or not Path(fw).is_file():
            print(tagline('warn', "请先选择固件文件（.ofp/.ozip/.ops）"), file=self.log)
            return
        import time
        ts = time.strftime("%Y%m%d-%H：%M：%S")
        outdir = os.path.join(getcwd(), 'out', ts)
        os.makedirs(outdir, exist_ok=True)
        self.last_outdir = outdir
        self.oppo_start_btn.config(state='disabled', text='解密中...')
        self.oppo_status.set('正在解密，请稍候...')
        out_type = 'zip' if self.pack_type.get() == 'zip' else 'img'
        # zip 输出仅对 OZIP / 高通 QC zip 型生效；其余格式为分区镜像流，弹窗提示并回退 img
        if out_type == 'zip':
            try:
                from ..core import oppo_decrypt
                _fmt = oppo_decrypt.detect_format(fw)
            except Exception:
                _fmt = None
            if _fmt not in ('ozip', 'ofp_qc_zip'):
                messagebox.showinfo(
                    "提示",
                    "zip 输出仅对 OZIP 或高通 QC zip 型生效；\n"
                    "MTK OFP / OPS / 加密型 QC OFP 为分区镜像流，本次仍按 img 输出。"
                )
                out_type = 'img'
        print('', file=self.log)
        print("=" * 60, file=self.log)
        print(f"【OPPO解密】开始解密，输出目录：{outdir}，输出类型：{'zip 卡刷包（不展开）' if out_type == 'zip' else 'img 镜像（展开并转换分区镜像）'}", file=self.log)

        def task():
            try:
                from ..core import oppo_decrypt
                ok = oppo_decrypt.decrypt(fw, outdir, self.log, out_type=out_type)
                msg = '解密完成' if ok else '解密失败，请查看日志'
            except Exception as e:
                ok = False
                msg = f'解密异常：{e}'
                print(tagline('error', f"【解密异常】{e}"), file=self.log)

            def restore():
                self.oppo_start_btn.config(state='normal', text='开始解密')
                self.oppo_status.set(msg)
            # 调度回主线程（3.15 起子线程禁止调用 after 等任何 tkinter API）
            self._enqueue_main(restore)
        threading.Thread(target=task, daemon=True).start()

    def __setup_widgets(self):
        """初始化主UI的所有组件"""

        def __scroll_event(event):
            """移植条目滚动事件处理（Windows滚轮）"""
            # 每格滚动 2 行（约44px）；触控板/高精度滚轮 delta 为 120 的倍数，自动放大
            lines = max(1, abs(event.delta) // 120) * 2
            scroll_num = -lines if event.delta > 0 else lines
            actcanvas.yview_scroll(scroll_num, 'units')
        
        def __scroll_up(event):
            actcanvas.yview_scroll(-2, 'units')
        
        def __scroll_down(event):
            actcanvas.yview_scroll(2, 'units')

        def __grab_log_focus(_event=None):
            """指针进入日志区时把焦点交给日志框，保证日志区仍可用触控板/滚轮滚动。

            原生文件对话框打开期间必须让路：Windows 下 focus_set 会激活主窗口，
            把文件对话框压到后面。
            """
            if _native_dialog_depth or getattr(self, '_file_chooser_active', False):
                return
            try:
                cur = self.focus_get()
                if isinstance(cur, ttk.Entry):
                    return
                self.log.focus_set()
            except Exception:
                pass

        def __bind_wheel(widget):
            """递归绑定滚轮事件：修复鼠标悬停在复选框上时滚轮失效的问题"""
            widget.bind("<MouseWheel>", __scroll_event)
            widget.bind("<Button-4>", __scroll_up)   # Linux 滚轮上
            widget.bind("<Button-5>", __scroll_down)  # Linux 滚轮下
            for child in widget.winfo_children():
                __bind_wheel(child)

        def __scroll_func(event=None):
            """更新滚动区域：内容不足视口高度时锁到视口高度，避免滚轮把内容拉上去露白"""
            actcanvas.configure(width=300, height=180)
            bb = actcanvas.bbox("all")
            if bb:
                actcanvas.configure(scrollregion=(bb[0], bb[1], bb[2], max(bb[3], 180)))
        
        def __create_cv_frame():
            """创建移植条目滚动画布内的 frame"""
            self.actcvframe = ttk.Frame(actcanvas)
            self._cv_item = actcanvas.create_window(0, 0, window=self.actcvframe, anchor='nw')
            self.actcvframe.bind("<Configure>", __scroll_func)
            actcanvas.update()
        
        def __sync_select_all():
            """条目勾选变化时同步全选框状态（三态：✓全选 / -部分 / 空全不选）"""
            vals = [v.get() for _, v in self.item]
            if all(vals):
                self.select_all_var.set(True)
                self.select_all_box.state(['!alternate'])
            elif not any(vals):
                self.select_all_var.set(False)
                self.select_all_box.state(['!alternate'])
            else:
                # 部分选中：框内显示 "-"
                self.select_all_var.set(False)
                self.select_all_box.state(['alternate'])
            # #159：gralloc 与 hwcomposer 必须成套替换，单独换一个会黑屏
            _g = _h = None
            for _k, _v in self.item:
                if _k == 'replace_gralloc':
                    _g = _v.get()
                elif _k == 'replace_hwcomposer':
                    _h = _v.get()
            if _g is not None and _h is not None and _g != _h:
                if not getattr(self, '_ghwc_warned', False):
                    print(tagline('warn', "【警告】gralloc 与 hwcomposer 只勾选了一个：二者必须成套替换，"
                          "只换其中一个会导致黑屏！请保持同时勾选或同时取消。"), file=self.log)
                    self._ghwc_warned = True
            else:
                self._ghwc_warned = False
        
        def __render_items():
            """Canvas 自绘移植条目：整个条目区只有 Canvas 一个窗口，无子控件挡事件，
            指针停在任何一行都在 Canvas 上，滚轮/触控板都能滚动。"""
            try:
                _pos = actcanvas.yview()[0]
            except Exception:
                _pos = 0.0
            actcanvas.delete("items")
            _y = 6
            for _i, (_k, _v) in enumerate(self.item):
                _tag = "it_%d" % _i
                actcanvas.create_rectangle(8, _y + 3, 22, _y + 17, outline="#7a7a7a", width=1,
                                           tags=("items", _tag))
                if _v.get():
                    actcanvas.create_text(15, _y + 10, text="✔",
                                          font=("Microsoft YaHei UI", 8), fill="#1a1a1a",
                                          tags=("items", _tag))
                _t = actcanvas.create_text(30, _y + 10, text=ITEM_LABEL.get(_k, _k),
                                           anchor='w', width=258,
                                           font=("Microsoft YaHei UI", 9), fill="#000",
                                           tags=("items", _tag))
                _b = actcanvas.bbox(_t)
                _h = max(22, _b[3] - _y + 4) if _b else 22
                actcanvas.tag_bind(_tag, "<Button-1>", lambda e, i=_i: __toggle_item(i))
                _y += _h
            _tag = "it_fit_base"
            actcanvas.create_rectangle(8, _y + 3, 22, _y + 17, outline="#7a7a7a", width=1,
                                       tags=("items", _tag))
            if self._fit_base_size_var.get():
                actcanvas.create_text(15, _y + 10, text="✔",
                                      font=("Microsoft YaHei UI", 8), fill="#1a1a1a",
                                      tags=("items", _tag))
            actcanvas.create_text(30, _y + 10, text="按照底包镜像大小打包", anchor='w',
                                  width=258, font=("Microsoft YaHei UI", 9), fill="#000",
                                  tags=("items", _tag))
            actcanvas.tag_bind(_tag, "<Button-1>", lambda e: __toggle_fit_base())
            _y += 26
            _tag = "it_ignore"
            actcanvas.create_rectangle(8, _y + 3, 22, _y + 17, outline="#7a7a7a", width=1,
                                       tags=("items", _tag))
            if self._ignore_size_var.get():
                actcanvas.create_text(15, _y + 10, text="✔",
                                      font=("Microsoft YaHei UI", 8), fill="#1a1a1a",
                                      tags=("items", _tag))
            actcanvas.create_text(30, _y + 10, text="忽略底包镜像大小限制", anchor='w',
                                  width=258, font=("Microsoft YaHei UI", 9), fill="#000",
                                  tags=("items", _tag))
            actcanvas.tag_bind(_tag, "<Button-1>", lambda e: __toggle_ignore())
            _y += 26
            actcanvas.configure(scrollregion=(0, 0, 300, max(_y, 180)))
            actcanvas.yview_moveto(_pos)

        def __toggle_item(_i):
            _v = self.item[_i][1]
            _v.set(not _v.get())
            __sync_select_all()

        def __toggle_fit_base():
            self._fit_base_size_var.set(not self._fit_base_size_var.get())
            __render_items()

        def __toggle_ignore():
            self._ignore_size_var.set(not self._ignore_size_var.get())
            __render_items()

        def __toggle_select_all():
            """全选/全不选：空或部分选中时点击 -> 全部勾选(✓)；全选状态下点击 -> 全部取消(空)"""
            vals = [v.get() for _, v in self.item]
            if all(vals):
                for _, v in self.item:
                    v.set(False)
            else:
                for _, v in self.item:
                    v.set(True)
            __sync_select_all()
        
        # 移植条目 key -> 中文显示名（#158：UI 直接显示中文，未收录的 key 回退显示英文 key）
        ITEM_LABEL = {
            'patch_binder_kernel': '内核 Binder 补丁（3.4.5 必开，Android7 epoll 等待项防崩）',
            'patch_module_order': '模块加载顺序重写（ccci→STP→WiFi/蓝牙/FM）',
            'selinux_disabled_cmdline': 'cmdline SELinux 关闭（底包内核无 selinuxfs 时必开）',
            'replace_modules': '内核模块 lib/modules（底包，3.4.5 通常需开）',
            'legacy345_mode': '3.4.5 跨版本标志（GPU 强制底包+勿单关）',
            'replace_kernel': '替换内核 kernel',
            'replace_audiodriver': '音频驱动（底层引擎/功放）',
            'replace_audiohal': '音频HAL primary（设备外放/录音无声可优先尝试此条目）',
            'replace_audioconf': '音频配置/参数',
            'replace_bluetooth': '蓝牙 vendor 库',
            'replace_camera': '相机 HAL/库',
            'replace_camera_ext': '相机 HAL/库·扩展（lib64/vendor）',
            'replace_cameracustom': '相机校准库 libcameracustom.so（仅此一个库，偏绿/偏色可单独试）',
            'replace_firmware': '硬件固件 firmware',
            'replace_firmware_ext': '硬件固件 firmware·扩展（vendor 分区）',
            'replace_fstab': 'fstab 挂载表',
            'align_fstab': 'fstab 名称对齐（按 init.rc 挂载引用对齐挂载表文件名）',
            'replace_gps': 'GPS HAL',
            'replace_gralloc': '显示合成 HAL（gralloc）',
            'replace_gralloc_ext': '显示合成 HAL（gralloc）·扩展（lib64/vendor/extra）',
            'replace_hwcomposer': '显示合成 HAL（hwcomposer）',
            'replace_hwcomposer_ext': '显示合成 HAL（hwcomposer）·扩展（lib64/vendor）',
            'replace_init': 'init 启动脚本',
            'replace_libshowlogo': '开机画面 logo',
            'replace_libshowlogo_ext': '开机画面 logo·扩展（lib64/vendor）',
            'replace_malidriver': 'GPU Mali 驱动',
            'replace_malidriver_ext': 'GPU Mali 驱动·扩展（egl/vulkan/gpu_aux）',
            'replace_mddb': 'mddb 传感器坐标',
            'replace_mddb_ext': 'mddb 传感器坐标·扩展（vendor 分区）',
            'replace_mtk-kpd': '按键布局 mtk-kpd',
            'fix_volume_key': '音量键修复（Generic.kl key2/key4）',
            'replace_power': '电源 HAL',
            'replace_ril': '基带 RIL',
            'replace_ril_ext': '基带 RIL·扩展（vendor 部分）',
            'replace_sensors': '传感器 HAL',
            'replace_thermal': '温控配置 .tp（底包热表，防开机温控崩溃）',
            'replace_vibrator': '震动 HAL',
            'replace_wifi': 'WiFi',
            'selinux_permissive': 'SELinux 宽容模式',
            'enable_adb': '开启 ADB 调试',
            'auto_replace': '自动识别同平台硬件',
            'change_locale': '同步语言区域',
            'set_cn_servers': '国内网络/时间服务器',
            'change_model': '同步设备型号',
            'change_platform': '同步平台/芯片信息',
            'change_timezone': '同步时区',
            'fit_density': '同步屏幕 DPI / 旋转方向',
            'fix_storage': '存储修复·boot侧（收敛外置存储）',
            'fix_storage_system': '存储修复·system侧（仅当boot侧修复失效时可尝试）',
            'generate_script': '生成刷机脚本',
            'single_simcard': '单卡配置',
            'dual_simcard': '双卡配置',
            'use_custom_update-binary': '自定义 update-binary',
        }

        def __load_port_item(select):
            """加载选中芯片类型对应的移植条目"""
            print(f"选中移植方案为{select}...", file=self.log)
            item_dict = {k: v for k, v in support_chipset_portstep[select]['flags'].items()
                         if k not in ('recovery_only_mode', 'kernel_only_mode', 'lk_patch_mode', 'oppo_decrypt_mode', 'legacy345_mode')}
            # 仅移植Recovery / 仅移植内核 方案只输出 img：隐藏无意义的 generate_script 条目
            if ('recovery_only_mode' in support_chipset_portstep[select]['flags']
                    or 'kernel_only_mode' in support_chipset_portstep[select]['flags']):
                item_dict.pop('generate_script', None)
            self.item = []
            self.itembox = []
            
            # 清空旧条目并重建画布内 frame
            if hasattr(self, 'actcvframe'):
                actcanvas.delete(self._cv_item)
                self.actcvframe.destroy()
            __create_cv_frame()

            # OPPO固件解密 模式：左侧整体切换为解密面板（与移植互斥）
            _is_oppo = bool(
                support_chipset_portstep.get(select, {}).get('flags', {}).get('oppo_decrypt_mode', False)
            )
            if _is_oppo:
                self.item = []
                self.itembox = []
                actframe.pack_forget()
                self.port_button.pack_forget()
                # 输出类型复用既有控件（zip 卡刷包 / img 镜像），OPPO 解密直接引用
                buttonlabel.pack(side='top', padx=5, pady=5, fill='x', expand='yes')
                if hasattr(self, '_extra'):
                    self._extra.pack_forget()
                self.lk_panel.pack_forget()
                self.oppo_panel.pack(side='top', fill='both', expand='yes', padx=5, pady=5)
                # 恢复输出类型复选框可见（离开 recovery/ko 方案后可能被 grid_forget）
                self.recovery_hint_label.grid_forget()
                self.buttoncheck1.grid(column=0, row=0, padx=5, pady=5)
                self.buttoncheck2.grid(column=1, row=0, padx=5, pady=5)
                self.pack_type.set('img')
                print("OPPO固件解密模式：已切换为解密界面（OFP/OZIP/OPS）；输出类型由下方控件选择（img=展开并转换分区镜像 / zip=直接输出解密卡刷包）", file=self.log)
                return

            # LK去警告 模式：左侧整体切换为原版 LK 工具面板（去掉"支持的移植条目"框与一键移植）
            _is_lk = bool(
                support_chipset_portstep.get(select, {}).get('flags', {}).get('lk_patch_mode', False)
            )
            if _is_lk:
                self.item = []
                self.itembox = []
                # 隐藏常规左侧控件：支持移植条目框 / 一键移植 / 输出类型与magisk区
                actframe.pack_forget()
                self.port_button.pack_forget()
                buttonlabel.pack_forget()
                if hasattr(self, '_extra'):
                    self._extra.pack_forget()
                # 显示 LK 工具面板（占左侧大部分区域）
                self.oppo_panel.pack_forget()
                self.lk_panel.pack(side='top', fill='both', expand='yes', padx=5, pady=5)
                self.pack_type.set('img')
                print("LK去警告模式：已切换为 LK 工具界面（扫描/打补丁/校验/还原备份/打开输出目录），仅支持 img 输出", file=self.log)
                return

            # 创建移植条目复选框
            # M2 修复：每次切换方案/重建条目时重置大小策略开关为默认值，
            # 避免勾选状态跨方案继承（raw 底包下忽略限制会取消安全上限导致无提示变砖）
            self._fit_base_size_var.set(bool(global_flags.get('fit_base_size', True)))
            self._ignore_size_var.set(bool(global_flags.get('ignore_sysimg_size_limit', False)))
            for index, item_key in enumerate(item_dict):
                self.item.append([item_key, BooleanVar(value=item_dict[item_key])])
                self.itembox.append(
                    ttk.Checkbutton(
                        self.actcvframe,
                        text=ITEM_LABEL.get(item_key, item_key),
                        variable=self.item[index][1],
                        command=__sync_select_all
                    )
                )

            # 移植条目最顶部：按照底包镜像大小打包（默认勾选；让 system 文件系统铺满底包 system 分区）
            ttk.Checkbutton(
                self.actcvframe,
                text='按照底包镜像大小打包',
                variable=self._fit_base_size_var,
            ).pack(side='top', fill='x', padx=5)

            # 其下：忽略底包镜像大小限制（默认不勾；勾选后不按底包大小封顶，直接按内容+64MiB生成）
            ttk.Checkbutton(
                self.actcvframe,
                text='忽略底包镜像大小限制',
                variable=self._ignore_size_var,
            ).pack(side='top', fill='x', padx=5)

            # 布局移植条目复选框
            for checkbox in self.itembox:
                checkbox.pack(side='top', fill='x', padx=5)

            # 滚动区域：严格贴合条目实际包围盒；内容不足视口高度时锁到视口高度，滚不出空白
            _bbox = actcanvas.bbox("all")
            if _bbox:
                actcanvas.configure(scrollregion=(_bbox[0], _bbox[1], _bbox[2], max(_bbox[3], 180)))
            # 递归绑定滚轮，确保鼠标在复选框/全选框上时也能滚动
            __bind_wheel(self.actcvframe)
            __sync_select_all()
        
            # Recovery 模式：隐藏 zip 卡刷包输出选项与修补magisk区（仅支持 img 镜像输出）
            _is_rec = bool(
                support_chipset_portstep.get(select, {}).get('flags', {}).get('recovery_only_mode', False)
            )
            _is_ko = bool(
                support_chipset_portstep.get(select, {}).get('flags', {}).get('kernel_only_mode', False)
            )
            if _is_rec:
                self.output_label.grid_forget()
                self.buttoncheck1.grid_forget()
                self.buttoncheck2.grid_forget()
                self.recovery_hint_label.grid(column=0, row=0, padx=5, pady=5, columnspan=2)
                self.buttonmagisk.grid_forget()
                self.magiskarch.grid_forget()
                self.magiskapkentry.grid_forget()
                self.magiskapkbtn.grid_forget()
                # 强制使用 img 镜像输出
                self.pack_type.set('img')
                print("仅移植Recovery模式：仅支持 img 镜像输出，已隐藏 zip 卡刷包与修补magisk选项", file=self.log)
            elif _is_ko:
                # kernel-only：隐藏 zip 卡刷包输出选项（保留 magisk 修补），仅支持 img
                self.output_label.grid_forget()
                self.buttoncheck1.grid_forget()
                self.buttoncheck2.grid_forget()
                self.recovery_hint_label.grid(column=0, row=0, padx=5, pady=5, columnspan=2)
                # 恢复 magisk 显示（recovery 分支可能已将其隐藏）
                self.buttonmagisk.grid(column=0, row=1, padx=5, pady=5, sticky='w', columnspan=2)
                if self.patch_magisk.get():
                    self.magiskarch.grid(column=0, row=2, padx=5, pady=5, sticky='nsew', columnspan=2)
                    self.magiskapkentry.grid(column=0, row=3, padx=5, pady=5, sticky='ew')
                    self.magiskapkbtn.grid(column=1, row=3, padx=(0, 5), pady=5, sticky='e')
                self.pack_type.set('img')
                print("仅移植内核模式：仅支持 img 镜像输出，已隐藏 zip 卡刷包选项", file=self.log)
            else:
                self.recovery_hint_label.grid_forget()
                self.buttoncheck1.grid(column=0, row=0, padx=5, pady=5)
                self.buttoncheck2.grid(column=1, row=0, padx=5, pady=5)
                self.buttonmagisk.grid(column=0, row=1, padx=5, pady=5, sticky='w', columnspan=2)
                # 恢复 Magisk 展开状态（若已勾选）
                if self.patch_magisk.get():
                    self.magiskarch.grid(column=0, row=2, padx=5, pady=5, sticky='nsew', columnspan=2)
                    self.magiskapkentry.grid(column=0, row=3, padx=5, pady=5, sticky='ew')
                    self.magiskapkbtn.grid(column=1, row=3, padx=(0, 5), pady=5, sticky='e')
            # 非特殊方案：恢复左侧常规布局（隐藏 LK / OPPO 面板）
            self.lk_panel.pack_forget()
            self.oppo_panel.pack_forget()
            actframe.pack(side='top', fill='x', expand='yes')
            self.port_button.pack(side='top', fill='both', padx=5, pady=5, expand='yes')
            buttonlabel.pack(side='top', padx=5, pady=5, fill='x', expand='yes')
            if hasattr(self, '_extra'):
                self._extra.pack(side='top', padx=5, pady=(0, 5), fill='x')

        # ========== 左侧配置区域 ==========
        optframe = ttk.Frame(self)
        
        # 芯片类型选择
        optlabel = ttk.Label(optframe)
        ttk.Label(optlabel, text="芯片类型", anchor='e').pack(side='left', padx=5, pady=5)
        self.chipset_menu = ttk.OptionMenu(
            optlabel, 
            self.chipset_select, 
            support_chipset[0], 
            *support_chipset, 
            command=__load_port_item
        )
        self.chipset_menu.pack(side='left', fill='x', padx=5, pady=5)
        optlabel.pack(side='top', fill='x')
        
        # 移植条目滚动区域（标题右侧带全选复选框）
        actframe = ttk.Labelframe(optframe, height=180)
        actframe_header = ttk.Frame(actframe)
        ttk.Label(actframe_header, text="支持的移植条目").pack(side='left', padx=(0, 6))
        self.select_all_var = BooleanVar(value=False)
        self.select_all_box = ttk.Checkbutton(
            actframe_header,
            text="全选",
            variable=self.select_all_var,
            command=__toggle_select_all
        )
        self.select_all_box.pack(side='left')
        actframe.configure(labelwidget=actframe_header)
        actcanvas = Canvas(actframe, width=300, height=180,
                           yscrollincrement=22, takefocus=1, highlightthickness=0, bd=0)
        actscroll = ttk.Scrollbar(actframe, orient='vertical', command=actcanvas.yview)
        actcanvas.configure(
            yscrollcommand=actscroll.set,
            scrollregion=(0, 0, 300, 180),
        )
        # Text 自带滚轮/触控板滚动，无需额外绑定

        def __in_item_area(event):
            """指针是否落在移植条目区（含动态生成的复选框/标签）"""
            try:
                node = self.winfo_containing(event.x_root, event.y_root)
            except Exception:
                node = None
            while node is not None:
                if node == actcanvas or node == getattr(self, 'actcvframe', None):
                    return True
                node = getattr(node, 'master', None)
            return False

        actcanvas.bind("<MouseWheel>", __scroll_event)  # 鼠标滚轮
        actscroll.pack(side='right', fill='y')
        actcanvas.pack(side='right', fill='x', expand='yes', anchor='e')
        actframe.pack(side='top', fill='x', expand='yes')
        __create_cv_frame()
        
        # 操作按钮区域（与"支持的移植条目"同款 Labelframe，标题=输出类型）
        buttonlabel = ttk.Labelframe(optframe)
        _out_header = ttk.Frame(buttonlabel)
        self.output_label = ttk.Label(_out_header, text="输出类型")
        self.output_label.pack(side='left', padx=(0, 6))
        buttonlabel.configure(labelwidget=_out_header)
        # 输出类型下方的其他选项区（修补magisk / 完成后清除base），与输出类型框明显分隔
        self._extra = ttk.Frame(optframe)
        # 一键移植按钮（保存到self.port_button，用于禁用/启用）
        self.port_button = ttk.Button(
            optframe, 
            text="一键移植", 
            command=self.__start_port
        )
        self.port_button.pack(side='top', fill='both', padx=5, pady=5, expand='yes')

        # 打开输出目录按钮（移植完成后跳转 out/<时间戳>/）
        self.open_out_btn = ttk.Button(
            optframe,
            text="打开输出目录",
            command=self._open_last_outdir
        )
        self.open_out_btn.pack(side='bottom', fill='x', padx=5, pady=(0, 5))
        
        # Recovery 模式下的输出类型提示（仅支持 img 镜像）
        self.recovery_hint_label = ttk.Label(buttonlabel, text="仅支持输出 img 镜像", foreground='#0066cc')
        self.buttoncheck1 = ttk.Checkbutton(
            buttonlabel, 
            text="zip卡刷包", 
            variable=self.pack_type, 
            onvalue='zip', 
            offvalue='img'
        )
        self.buttoncheck2 = ttk.Checkbutton(
            buttonlabel, 
            text="img镜像", 
            variable=self.pack_type, 
            onvalue='img', 
            offvalue='zip'
        )
        self.buttoncheck1.grid(column=0, row=0, padx=5, pady=5)
        self.buttoncheck2.grid(column=1, row=0, padx=5, pady=5)
        
        # Magisk修补配置
        self.magiskarch = ttk.OptionMenu(
            self._extra, 
            self.target_arch, 
            "arm64", 
            *["arm64", "arm", "x86", "x86_64"]
        )
        self.magiskapkentry = ttk.Entry(self._extra, textvariable=self.magisk_apk)
        self.magiskapkentry.bind("<Double-Button-1>", lambda x:self.magisk_apk.set(_askopenfilename(parent=self, filetypes=[("Android APK", "*.apk"), ("All files", "*.*")])))
        self.magiskapkbtn = ttk.Button(self._extra, text="选择", width=6, command=lambda: self.magisk_apk.set(_askopenfilename(parent=self, filetypes=[("Android APK", "*.apk"), ("All files", "*.*")])))

        # Magisk修补复选框（控制架构/APK输入框显示）
        self.buttonmagisk = ttk.Checkbutton(
            self._extra,
            text="修补magisk",
            variable=self.patch_magisk,
            onvalue=True,
            offvalue=False,
            command=lambda: (
                self.magiskapkentry.grid_forget(),
                self.magiskapkbtn.grid_forget(),
                self.magiskarch.grid_forget(),
            ) if not self.patch_magisk.get() else (
                self.magiskarch.grid(column=0, row=2, padx=5, pady=5, sticky='nsew', columnspan=2),
                self.magiskapkentry.grid(column=0, row=3, padx=5, pady=5, sticky='ew'),
                self.magiskapkbtn.grid(column=1, row=3, padx=(0, 5), pady=5, sticky='e')
            )
        )
        self.buttonmagisk.grid(column=0, row=1, padx=5, pady=5, sticky='w', columnspan=2)

        # 完成后清除base缓存目录
        ttk.Checkbutton(
            self._extra,
            text="完成后清除base目录",
            variable=self.clean_base_after,
            onvalue=True,
            offvalue=False
        ).grid(column=0, row=4, padx=5, pady=5, sticky='w', columnspan=2)

        buttonlabel.pack(side='top', padx=5, pady=5, fill='x', expand='yes')
        self._extra.pack(side='top', padx=5, pady=(0, 5), fill='x')


        # ========== LK去警告 面板（选择 LK 方案时替换左侧常规布局，原版 LKTool 界面） ==========
        self.lk_panel = ttk.Labelframe(optframe, text="MTK LK 去警告工具")
        # 固件目录行
        _lkdir = ttk.Frame(self.lk_panel)
        self.lk_dir_var = StringVar()
        ttk.Label(_lkdir, text="固件目录").pack(side='left', padx=(5, 4))
        ttk.Entry(_lkdir, textvariable=self.lk_dir_var).pack(side='left', fill='x', expand='yes')
        ttk.Button(_lkdir, text="浏览...", width=7, command=self._lk_browse).pack(side='left', padx=(4, 2))
        ttk.Button(_lkdir, text="重新检测", width=8, command=self._lk_detect).pack(side='left', padx=(0, 5))
        _lkdir.pack(side='top', fill='x', padx=5, pady=(8, 4))
        # 待处理镜像提示 + 勾选列表（动态重建）
        self.lk_hint = ttk.Label(self.lk_panel, text="未选择目录", foreground='gray')
        self.lk_hint.pack(side='top', anchor='w', padx=8)
        self.lk_filebox = ttk.Frame(self.lk_panel)
        self.lk_filebox.pack(side='top', fill='x', padx=8, pady=(0, 6))
        self.lk_files = []
        # 补丁选项
        _o1 = ttk.Frame(self.lk_panel)
        self.lk_var_a = BooleanVar(value=True)
        self.lk_var_b = BooleanVar(value=True)
        ttk.Checkbutton(_o1, text="补丁A：去橙/红警告+5s延时", variable=self.lk_var_a).pack(side='left', padx=(0, 12))
        ttk.Checkbutton(_o1, text="补丁B：清空警告文本", variable=self.lk_var_b).pack(side='left')
        _o1.pack(side='top', anchor='w', padx=8, pady=(2, 2))
        _o2 = ttk.Frame(self.lk_panel)
        self.lk_var_bak = BooleanVar(value=True)
        self.lk_var_ver = BooleanVar(value=True)
        self.lk_var_inplace = BooleanVar(value=False)
        ttk.Checkbutton(_o2, text="自动备份", variable=self.lk_var_bak).pack(side='left', padx=(0, 12))
        ttk.Checkbutton(_o2, text="生成校验报告", variable=self.lk_var_ver).pack(side='left', padx=(0, 12))
        ttk.Checkbutton(_o2, text="直接覆盖原文件", variable=self.lk_var_inplace).pack(side='left')
        _o2.pack(side='top', anchor='w', padx=8, pady=(2, 6))
        # 功能按钮（原版 LKTool 全功能，除清空日志；左侧较窄分行排布）
        _btns1 = ttk.Frame(self.lk_panel)
        for _t, _c in (("扫描", self._lk_scan), ("打补丁", self._lk_patch),
                       ("校验", self._lk_verify)):
            ttk.Button(_btns1, text=_t, width=8, command=_c).pack(side='left', padx=3, pady=3)
        _btns1.pack(side='top', fill='x', padx=8, pady=(6, 0))
        _btns2 = ttk.Frame(self.lk_panel)
        ttk.Button(_btns2, text="还原备份", width=10, command=self._lk_restore).pack(side='left', padx=3, pady=3)
        _btns2.pack(side='top', fill='x', padx=8)
        # 状态行
        self.lk_status = StringVar(value='就绪：选择固件目录后点击"重新检测"')
        ttk.Label(self.lk_panel, textvariable=self.lk_status, foreground='gray', font=('Microsoft YaHei', 8)
                  ).pack(side='top', anchor='w', padx=8, pady=(6, 6))
        self.lk_panel.pack_forget()  # 默认隐藏，选择 LK 方案时显示

        # ========== OPPO固件解密 面板（选择 OPPO 方案时替换左侧常规布局） ==========
        self.oppo_panel = ttk.Labelframe(optframe, text="OPPO/Realme/OnePlus 固件解密")
        _orow = ttk.Frame(self.oppo_panel)
        self.oppo_fw_var = StringVar()
        ttk.Label(_orow, text="固件文件").pack(side='left', padx=(5, 4))
        ttk.Entry(_orow, textvariable=self.oppo_fw_var).pack(side='left', fill='x', expand='yes')
        ttk.Button(_orow, text="选择", width=7, command=self._oppo_browse).pack(side='left', padx=(4, 5))
        _orow.pack(side='top', fill='x', padx=5, pady=(8, 4))
        ttk.Label(self.oppo_panel,
                  text="支持 OFP（联发科 / 高通 QC）/ OZIP / OPS；输出类型由下方控件选择：\nimg=展开并转换分区镜像 / zip=直接输出解密卡刷包",
                  foreground='gray', justify='left', wraplength=400).pack(side='top', anchor='w', padx=10, pady=(0, 4))
        _obtns = ttk.Frame(self.oppo_panel)
        self.oppo_start_btn = ttk.Button(_obtns, text="开始解密", command=self._oppo_start)
        self.oppo_start_btn.pack(side='left', padx=3, pady=3)
        _obtns.pack(side='top', fill='x', padx=8)
        self.oppo_status = StringVar(value='就绪：选择固件文件后点击“开始解密”')
        ttk.Label(self.oppo_panel, textvariable=self.oppo_status, foreground='gray',
                  font=('Microsoft YaHei', 8)).pack(side='top', anchor='w', padx=10, pady=(6, 6))
        self.oppo_panel.pack_forget()  # 默认隐藏，选择 OPPO 方案时显示

        # 版本号行（左下角，修补面具选项下面）：左侧版本号，右侧 GitHub / Gitee 仓库图标
        # 风险提示行（更靠窗口底）：刷机备份提醒
        warn_row = ttk.Frame(optframe)
        warn_row.pack(side='bottom', fill='x', padx=8, pady=(0, 2))
        ttk.Label(warn_row, text="刷机有风险，操作前务必备份原系统；即使移植后能正常开机，也请保留原厂固件以备恢复。",
                  font=('Microsoft YaHei', 8), foreground='#b06000', wraplength=620).pack(side='left')

        bottom_row = ttk.Frame(optframe)
        bottom_row.pack(side='bottom', fill='x', padx=8, pady=(0, 5))
        ttk.Label(bottom_row, text=f"版本号：{tool_version}", font=('Microsoft YaHei', 8), foreground='gray').pack(side='left')

        # 仓库图标（点击跳转对应仓库，靠右显示）
        _icon_dir = _ASSETS_DIR
        _repos = [
            (_icon_dir / 'icon_github.png', 'https://github.com/LJY-33684/mtk-garbage-porttool-master'),
            (_icon_dir / 'icon_gitee.png', 'https://gitee.com/Q3368436451/mtk-garbage-porttool-master'),
        ]
        for _icon_path, _repo_url in _repos:
            try:
                _img = PhotoImage(file=str(_icon_path))
                _lbl = ttk.Label(bottom_row, image=_img, cursor='hand2')
                _lbl.image = _img  # 防止被垃圾回收
                _lbl.pack(side='right', padx=(0, 3))
                _lbl.bind('<Button-1>', lambda e, url=_repo_url: webbrowser.open(url))
            except Exception:
                pass  # 图标文件缺失时静默跳过，不阻塞启动

        optframe.pack(side='left', padx=5, pady=5, fill='y', expand='no')
        
        # ========== 右侧日志区域 ==========
        logframe = ttk.Labelframe(self, text="日志输出")
        self.log = LogLabel(logframe)
        self.log.bind("<Enter>", __grab_log_focus, add='+')

        _log_toolbar = ttk.Frame(logframe)
        _log_toolbar.pack(side='top', fill='x', padx=4, pady=(2, 0))
        ttk.Button(_log_toolbar, text="清空日志", width=9, command=self.log.clear).pack(side='right')
        # 日志过滤：三个复选框共用一个 IntVar（勾任一项自动取消其余），全不勾=显示全部
        self._log_filter_var = IntVar(value=0)
        ttk.Label(_log_toolbar, text="只看：").pack(side='left', padx=(2, 2))
        for _val, _text in ((1, "设备属性"), (2, "警告"), (3, "错误")):
            ttk.Checkbutton(
                _log_toolbar,
                text=_text,
                variable=self._log_filter_var,
                onvalue=_val,
                offvalue=0,
                command=self._on_log_filter_change,
            ).pack(side='left', padx=(0, 4))
        self.log.pack(side='left', fill='both', expand=True, anchor='center')
        logframe.pack(side='left', padx=5, pady=5, fill='both', expand='yes')

        # 启动日志首行：显示 Python 环境
        import sys, platform
        self.log.write(f"MTK 移植工具已启动 | Python {sys.version.split()[0]} | {platform.system()} {platform.machine()}")

        # 初始加载移植条目
        __load_port_item(self.chipset_select.get())

        # 更新结果事件绑定（后台线程通过 event_generate 通知主线程刷新 UI）
        self.bind('<<UpdateResult>>', self._on_update_result_event)

        # 启动时静默检查更新（仅发现新版本时弹窗，失败/已是最新均不提示）
        # 注意：tkinter 变量须在主线程读取后传入（Python 3.15 起子线程读 Tcl 变量会抛 RuntimeError）
        src = self.update_source.get()
        threading.Thread(target=lambda: self._fetch_update_worker(src, silent=True), daemon=True).start()


    def _on_log_filter_change(self):
        """日志过滤复选框回调：三个复选框共用一个变量，勾选任一项会自动取消另外两项；
        全部取消（值为 0）时恢复显示全部日志。"""
        self.log.set_filter(_LOG_FILTER_MAP.get(self._log_filter_var.get()))

    def _set_window_icon(self):
        """设置窗口图标：Windows 用透明标题栏 ico，其他平台用 png。"""
        try:
            top = self.winfo_toplevel()
            icon_dir = _ASSETS_DIR
            ico_path = icon_dir / 'app_blank.ico'
            png_path = icon_dir / 'app.png'
            if os.name == 'nt':
                if ico_path.exists():
                    top.iconbitmap(default=str(ico_path))
            elif png_path.exists():
                _icon_img = PhotoImage(file=str(png_path))
                top.iconphoto(True, _icon_img)
                self._window_icon = _icon_img  # 防止被垃圾回收
        except Exception:
            pass  # 图标缺失或平台不支持时不影响启动

    # ========== 检查更新功能（网络逻辑见 update.py）==========

    def _on_check_update(self):
        """检查更新按钮点击回调"""
        self._check_update_btn.config(text="检查更新中...", state="disabled")
        # 后台线程请求，避免阻塞 UI（tkinter 变量在主线程读取后传入）
        src = self.update_source.get()
        t = threading.Thread(target=lambda: self._fetch_update_worker(src), daemon=True)
        t.start()

    def _fetch_update_worker(self, source, silent=False):
        """后台线程：请求 latest_version.txt + 更新内容（网络逻辑见 update.py）
        silent=True 时：失败不弹提示、版本相同不弹窗，仅在发现新版本时弹出更新窗口
        source 由主线程读取传入（子线程读 tkinter 变量在 Python 3.15 起会抛 RuntimeError）
        """
        # 互斥锁：静默检查与手动检查串行，避免并发请求导致拉取失败
        with self._update_lock:
            result = fetch_update_info(source)

        # 结果调度回主线程处理（3.15 起子线程禁止调用 event_generate 等任何 tkinter API）
        self._update_result = result
        self._update_silent = silent
        self._enqueue_main(self._on_update_result_event)

    def _on_update_result_event(self, _event=None):
        """主线程处理更新结果（由后台线程 event_generate 触发）"""
        result = getattr(self, '_update_result', None)
        if result is None:
            return
        silent = getattr(self, '_update_silent', False)
        if result.ok:
            status = version_status(result.tag, tool_version)
            # 静默检查只在远端确实更新时弹窗；远端更旧/相同都不打扰用户
            if silent and status != 'newer':
                return
            self._on_update_success(result.tag, result.body, result.download_url, status, result.sha256)
        else:
            if not silent:
                self._on_update_failed(result.reason)

    def _on_update_success(self, tag, body, download_url, status='unknown', sha256=None):
        """检查更新成功（主线程）"""
        self._check_update_btn.config(text="检查更新", state="normal")
        self._show_update_dialog(tag, body, download_url, status, sha256)

    def _on_update_failed(self, reason):
        """检查更新失败（主线程）"""
        self._check_update_btn.config(text="检查更新失败", state="normal")
        # 3秒后恢复按钮文字
        self.after(3000, lambda: self._check_update_btn.config(text="检查更新"))

    def _show_update_dialog(self, tag, body, download_url, status='unknown', sha256=None):
        """显示更新内容弹窗（markdown 格式 + 标题右侧前往下载按钮）"""
        win = Toplevel(self)
        if status == 'older':
            win.title(f"本地版本高于发行版 - {tag}")
        elif status == 'same':
            win.title(f"当前已是最新版本 - {tag}")
        else:
            win.title(f"发现新版本 - {tag}")
        win.geometry("640x480")
        win.transient(self.winfo_toplevel())
        win.grab_set()

        # 标题栏：左侧标题 + 右侧前往下载按钮
        header_frame = ttk.Frame(win)
        header_frame.pack(fill='x', padx=12, pady=(10, 5))
        if status == 'older':
            title_text = f"本地版本高于发行版：{tag}（当前 {tool_version}）"
        elif status == 'same':
            title_text = f"当前已是最新版本：{tag}"
        else:
            title_text = f"发现新版本：{tag}"
        ttk.Label(header_frame, text=title_text, font=('Microsoft YaHei', 12, 'bold')).pack(side='left')

        def open_download():
            if download_url:
                webbrowser.open(download_url)

        # 远端版本更旧时不提供下载入口，避免用户主动降级
        if status != 'older' and download_url:
            ttk.Button(header_frame, text="前往下载", command=open_download).pack(side='right')
            if status == 'newer':
                install_btn = ttk.Button(header_frame, text="下载并安装")
                install_btn.pack(side='right', padx=(0, 6))
                install_btn.config(command=lambda: self._start_self_update(win, install_btn, download_url, sha256))

        # markdown 内容区
        content_frame = ttk.Frame(win)
        content_frame.pack(fill='both', expand=True, padx=12, pady=5)

        text_widget = Text(content_frame, wrap=WORD, font=('Microsoft YaHei', 10), padx=8, pady=8)
        scrollbar = ttk.Scrollbar(content_frame, orient="vertical", command=text_widget.yview)
        text_widget.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side='right', fill='y')
        text_widget.pack(side='left', fill='both', expand=True)

        render_markdown(text_widget, body)
        text_widget.config(state='disabled')  # 只读

    # ========== 程序内自更新（#5）==========

    def _start_self_update(self, win, btn, download_url, sha256=None):
        """主线程：点击“下载并安装”，后台下载/校验/启动替换脚本。"""
        if getattr(self, 'is_running', False):
            messagebox.showwarning(
                "更新暂不可用",
                "移植流程正在执行。请等待当前任务结束，再下载并安装更新，避免文件被占用或任务被中断。",
                parent=win,
            )
            return
        btn.config(text="准备下载...", state="disabled")
        threading.Thread(
            target=self._self_update_worker,
            args=(win, btn, download_url, sha256),
            daemon=True,
        ).start()

    def _self_update_worker(self, win, btn, download_url, sha256=None):
        """后台线程：下载 -> 校验解压 -> 启动替换脚本。"""
        zip_path = os.path.join(tempfile.gettempdir(), "mtk_porttool_update.zip")
        try:
            if os.path.exists(zip_path):
                os.remove(zip_path)

            def on_progress(got, total):
                pct = int(got * 100 / total) if total else 0
                self._enqueue_main(lambda p=pct: self._self_update_progress(btn, p))

            download_update(download_url, zip_path, progress=on_progress, expected_sha256=sha256)
            self._enqueue_main(lambda: self._self_update_progress(btn, 100, "校验中..."))
            stage_root = stage_update(zip_path)
        except Exception as e:
            err = str(e)
            try:
                if os.path.exists(zip_path):
                    os.remove(zip_path)
            except OSError:
                pass
            self._enqueue_main(lambda: self._self_update_failed(win, btn, err))
            return
        # #40：替换脚本改到用户确认之后才启动（原先在后台线程里先启动脚本、再弹提示框，
        # 用户把提示框停留超过约 3 秒时，robocopy 会在程序仍运行时覆盖程序目录）
        self._enqueue_main(lambda: self._self_update_ready(win, btn, stage_root, zip_path))

    def _self_update_progress(self, btn, pct, text=None):
        try:
            if btn.winfo_exists():
                btn.config(text=text or f"下载中 {pct}%")
        except Exception:
            pass

    def _self_update_failed(self, win, btn, err):
        try:
            if btn.winfo_exists():
                btn.config(text="下载并安装", state="normal")
        except Exception:
            pass
        messagebox.showerror("自动更新失败", f"更新失败：{err}\n\n可点击“前往下载”手动下载。", parent=win)

    def _self_update_ready(self, win, btn, stage_root, zip_path):
        """主线程：更新包已就绪。先让用户确认，确认后才启动替换脚本并退出（#40）。"""
        if not messagebox.askyesno(
            "更新已就绪",
            "更新包已下载并校验通过。\n\n"
            "现在退出程序并自动替换文件吗？\n"
            "（选“否”将放弃本次更新，并清理已下载的更新文件）",
            parent=win,
        ):
            # #45：选“否”不再留下几十 MB 的更新包与解压目录
            discard_update_files(stage_root, zip_path)
            try:
                if btn.winfo_exists():
                    btn.config(text="下载并安装", state="normal")
            except Exception:
                pass
            return
        try:
            # 替换脚本会先等本进程（PID）真正退出，再覆盖程序目录
            launch_update_installer(stage_root, zip_path, wait_pid=os.getpid())
        except Exception as e:
            messagebox.showerror("自动更新失败", f"启动更新失败：{e}", parent=win)
            # 替换脚本没起来，这些文件不会再被用到，一并清理
            discard_update_files(stage_root, zip_path)
            try:
                if btn.winfo_exists():
                    btn.config(text="下载并安装", state="normal")
            except Exception:
                pass
            return
        try:
            win.grab_release()
            win.destroy()
        except Exception:
            pass
        try:
            self.destroy()
        except Exception:
            pass
        os._exit(0)
