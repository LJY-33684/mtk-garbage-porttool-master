import os
import sys
import traceback


def _report_startup_error(tb):
    """无控制台启动（pythonw）时记录启动异常并弹出提示，避免静默闪退。"""
    try:
        root = os.path.dirname(os.path.abspath(__file__))
        tmp = os.path.join(root, 'tmp')
        os.makedirs(tmp, exist_ok=True)
        with open(os.path.join(tmp, 'startup_error.log'), 'a', encoding='utf-8') as f:
            f.write(tb + '\n')
    except Exception:
        pass
    try:
        if os.name == 'nt':
            import ctypes
            ctypes.windll.user32.MessageBoxW(
                None,
                '启动失败，错误日志已写入 tmp\\startup_error.log：\n\n' + tb[-1500:],
                'MTK 移植工具', 0x10)
    except Exception:
        pass
    try:
        if sys.stderr is not None:
            sys.stderr.write(tb)
    except Exception:
        pass


def _run():
    try:
        from porttool.__main__ import main
        main()
    except Exception:
        _report_startup_error(traceback.format_exc())
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(_run())