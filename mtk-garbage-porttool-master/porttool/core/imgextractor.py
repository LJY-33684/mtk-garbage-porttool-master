import os
import sys
import string
import struct
import threading
import traceback
import shutil
import re
from concurrent.futures import ThreadPoolExecutor
from . import ext4

SPARSE_HEADER_MAGIC = 0xED26FF3A   # Android sparse image 魔数（位于文件偏移 0）
EXT4_SUPER_MAGIC = 0xEF53          # ext4 文件系统魔数（位于超级块偏移 0x438）
EXT4_SPARSE_HEADER_LEN = 28
EXT4_CHUNK_HEADER_SIZE = 12


class ext4_file_header(object):
    def __init__(self, buf):
        (self.magic,
         self.major,
         self.minor,
         self.file_header_size,
         self.chunk_header_size,
         self.block_size,
         self.total_blocks,
         self.total_chunks,
         self.crc32) = struct.unpack('<I4H4I', buf)


class ext4_chunk_header(object):
    def __init__(self, buf):
        (self.type,
         self.reserved,
         self.chunk_size,
         self.total_size) = struct.unpack('<2H2I', buf)


def is_sparse_image(target):
    """
    严格判断文件是否为 Android sparse image。
    sparse 魔数必须位于文件偏移 0，并校验版本/块大小/头部大小等关键字段，
    避免把内容中偶然出现 0xED26FF3A 字节序列的 raw ext4 镜像误判为 sparse。
    """
    try:
        with open(target, "rb") as f:
            buf = f.read(EXT4_SPARSE_HEADER_LEN)
        if len(buf) < EXT4_SPARSE_HEADER_LEN:
            return False
        hdr = ext4_file_header(buf)
        if hdr.magic != SPARSE_HEADER_MAGIC:
            return False
        if hdr.major != 1:
            return False
        if hdr.file_header_size < EXT4_SPARSE_HEADER_LEN:
            return False
        if hdr.chunk_header_size < EXT4_CHUNK_HEADER_SIZE:
            return False
        bs = hdr.block_size
        # block_size 必须是 512~65536 之间的 2 的幂
        if bs < 512 or bs > 65536 or (bs & (bs - 1)) != 0:
            return False
        if hdr.total_blocks == 0 or hdr.total_chunks == 0:
            return False
        return True
    except Exception:
        return False


class Extractor(object):
    # 小于该阈值的小文件继续在主线程按原顺序复制，避免线程调度开销；
    # 大文件（通常占体积 90% 以上）交给线程池并行读取写出。
    PARALLEL_MIN_SIZE = 1024 * 1024

    def __init__(self, progress_cb=None, workers=None):
        self.FileName = ""
        self.BASE_DIR = ""
        self.OUTPUT_IMAGE_FILE = ""
        self.EXTRACT_DIR = ""
        self.BLOCK_SIZE = 4096
        self.TYPE_IMG = 'system'
        self.context = []
        self.fsconfig = []
        self.warnings = []   # 记录解包过程中跳过/异常的目录，供上层展示
        self.progress_cb = progress_cb
        self.workers = workers
        self._progress_lock = threading.Lock()

    def _report_progress(self, path, done, total):
        """向上层报告单文件解包进度；回调异常不能影响解包本身。

        并行解包时多个工作线程会同时回调，这里加锁避免日志/进度状态并发写乱。
        """
        cb = self.progress_cb
        if cb is None:
            return
        try:
            with self._progress_lock:
                cb(path, done, total)
        except Exception:
            pass

    def __remove(self, path):
        if os.path.isfile(path):
            os.remove(path)  # remove the file
        elif os.path.isdir(path):
            shutil.rmtree(path)  # remove dir and all contains
        else:
            raise ValueError("file {} is not a file or dir.".format(path))

    def __logtb(self, ex, ex_traceback=None):
        if ex_traceback is None:
            ex_traceback = ex.__traceback__
        tb_lines = [line.rstrip('\n') for line in
                    traceback.format_exception(ex.__class__, ex, ex_traceback)]
        return '\n'.join(tb_lines)

    def __file_name(self,file_path):
        name = os.path.basename(file_path).split('.')[0]
        name = name.split('-')[0]
       # name = name.split('_')[0]
        name = name.split(' ')[0]
        name = name.split('+')[0]
        name = name.split('{')[0]
        name = name.split('(')[0]
        return name

    def __appendf(self, msg, log_file):
        with open(log_file, 'a', newline='\n', encoding='utf-8') as file:
            print(msg, file=file)

    def __getperm(self, arg):
        if len(arg) < 9 or len(arg) > 10:
            return
        if len(arg) > 8:
            arg = arg[1:]
        oor, ow, ox, gr, gw, gx, wr, ww, wx = list(arg)
        o, g, w, s = 0, 0, 0, 0
        if oor == 'r': o += 4
        if ow == 'w': o += 2
        if ox == 'x': o += 1
        if ox == 'S': s += 4
        if ox == 's': s += 4; o += 1
        if gr == 'r': g += 4
        if gw == 'w': g += 2
        if gx == 'x': g += 1
        if gx == 'S': s += 2
        if gx == 's': s += 2; g += 1
        if wr == 'r': w += 4
        if ww == 'w': w += 2
        if wx == 'x': w += 1
        if wx == 'T': s += 1
        if wx == 't': s += 1; w += 1
        return str(s) + str(o) + str(g) + str(w)

    def __ext4extractor(self):
        fs_config_file = self.FileName + '_fs_config'
        fuking_symbols='\\^$.|?*+(){}[]'
        contexts = self.CONFING_DIR + os.sep + self.FileName + "_file_contexts" #08.05.18
        try:
            cpu = os.cpu_count() or 2
        except Exception:
            cpu = 2
        worker_count = self.workers
        if worker_count is None:
            # 解包主要瓶颈是磁盘写；实测 2 线程即可吃满写入带宽，
            # 线程再多反而因争抢 I/O 变慢（SP-S200 raw system.img 基准）。
            worker_count = 2 if cpu >= 2 else 1
        try:
            worker_count = int(worker_count)
        except (TypeError, ValueError):
            worker_count = 1
        worker_count = max(1, worker_count)
        use_parallel = worker_count > 1
        executor = ThreadPoolExecutor(max_workers=worker_count) if use_parallel else None
        futures = []
        _tls = threading.local()
        _opened = []
        _opened_lock = threading.Lock()

        def _worker_volume():
            # 每个工作线程单独打开镜像并构造 Volume，避免共享 Volume.stream 的
            # tell/seek/read 竞态（ext4.Volume 的流指针不是线程安全的）。
            vol = getattr(_tls, 'volume', None)
            if vol is None:
                fh = open(self.OUTPUT_IMAGE_FILE, 'rb')
                try:
                    vol = ext4.Volume(fh)
                except BaseException:
                    fh.close()
                    raise
                _tls.fh = fh
                _tls.volume = vol
                with _opened_lock:
                    _opened.append(fh)
            return vol

        def _copy_large_file(job):
            inode_idx, file_type, entry_path, file_target, total_size, mode, uid, gid = job
            vol = _worker_volume()
            inode = vol.get_inode(inode_idx, file_type)
            src = inode.open_read()
            written = 0
            last_report = 0
            self._report_progress(entry_path, 0, total_size)
            with open(file_target, 'wb') as out:
                while True:
                    chunk = src.read(1024 * 1024)
                    if not chunk:
                        break
                    out.write(chunk)
                    written += len(chunk)
                    if written - last_report >= 8 * 1024 * 1024:
                        self._report_progress(entry_path, written, total_size)
                        last_report = written
            if os.name == 'posix':
                os.chmod(file_target, int(mode, 8))
                try:
                    os.chown(file_target, uid, gid)
                except (PermissionError, OSError):
                    pass
            self._report_progress(entry_path, written, total_size)

        def scan_dir(root_inode, root_path=""):
            try:
                entries = list(root_inode.open_dir())
            except Exception as e:
                # 单个目录读不出来不应该中断整个移植
                self.warnings.append(
                    f"跳过无法读取的目录 {root_path or '/'}：{type(e).__name__}: {e}")
                return
            # ext4 目录至少包含 '.' 和 '..'；i_size > 0 却解析不出任何条目，
            # 说明该目录的数据块已损坏（例如整块为随机数据）
            if not entries and root_inode.inode.i_size > 0:
                self.warnings.append(
                    f"跳过已损坏的目录 {root_path or '/'}"
                    f"（数据块无法解析，原大小 {root_inode.inode.i_size} 字节）")
                return
            for entry_name, entry_inode_idx, entry_type in entries:
                if entry_name in ['.', '..'] or entry_name.endswith(' (2)'):
                    continue
                entry_inode_path = root_path + '/' + entry_name
                try:
                    entry_inode = root_inode.volume.get_inode(entry_inode_idx, entry_type)
                except Exception as e:
                    # inode 号越界等异常条目：跳过该条目，不中断整个解包
                    # #60：ext4 的 /lost+found 等空目录常带 inode 0 的越界条目，属已知噪音，
                    # 有兜底不崩——提示用户可忽略，避免误判为移植失败
                    self.warnings.append(
                        f"跳过无效目录项 {entry_inode_path}"
                        f"（inode {entry_inode_idx}）：{type(e).__name__}: {e}"
                        f"【提示】该报错多为 /lost+found 等目录的无效条目（inode 0 越界），"
                        f"属解包已知噪音，不影响移植结果，可忽略")
                    continue
                mode = self.__getperm(entry_inode.mode_str)
                uid = entry_inode.inode.i_uid
                gid = entry_inode.inode.i_gid
                con = ''
                cap = ''
                for i in list(entry_inode.xattrs()):
                    if i[0] == 'security.selinux':
                        con = i[1].decode('utf8')[:-1]
                    elif i[0] == 'security.capability':
                        raw_cap = struct.unpack("<5I", i[1])
                        if raw_cap[1] > 65535:
                            cap = '' + str(hex(int('%04x%04x' % (raw_cap[3], raw_cap[1]), 16)))
                        else:
                            cap = '' + str(hex(int('%04x%04x%04x' % (raw_cap[3], raw_cap[2], raw_cap[1]), 16)))
                        cap = ' capabilities={cap}'.format(cap=cap)
                if entry_inode.is_dir:
                    dir_target = self.EXTRACT_DIR + entry_inode_path.replace(' ','_').replace('"','')
                    if not os.path.isdir(dir_target):
                        os.makedirs(dir_target)
                    scan_dir(entry_inode, entry_inode_path)
                    if os.name == 'posix':
                        # 目录权限必须在递归写完子项后再设置：若原目录为 0555 等
                        # 无写权限目录，先 chmod 会导致非 root 无法在其下创建文件。
                        try:
                            os.chown(dir_target, uid, gid)
                        except (PermissionError, OSError):
                            pass
                        os.chmod(dir_target, int(mode, 8))
                    if cap == '' and con == '':
                        tmppath=self.DIR + entry_inode_path
                        if (tmppath).find(' ',1,len(tmppath))>0:
                            spaces_file=self.BASE_MYDIR + 'config' + os.sep + self.FileName + '_space.txt'
                            if not os.path.isfile(spaces_file):
                                f = open(spaces_file, 'tw', encoding='utf-8')
                                self.__appendf(tmppath, spaces_file)
                                f.close()
                            else:
                                self.__appendf(tmppath, spaces_file)
                            tmppath=tmppath.replace(' ', '_')
                            self.fsconfig.append('%s %s %s %s' % (tmppath, uid, gid, mode))
                        else:    
                            self.fsconfig.append('%s %s %s %s' % (self.DIR + entry_inode_path, uid, gid, mode))
                    else:
                        if cap == '':
                            tmppath=self.DIR + entry_inode_path
                            if (tmppath).find(' ',1,len(tmppath))>0:
                                spaces_file=self.BASE_MYDIR + 'config' + os.sep + self.FileName + '_space.txt'
                                if not os.path.isfile(spaces_file):
                                    f = open(spaces_file, 'tw', encoding='utf-8')
                                    self.__appendf(tmppath, spaces_file)
                                    f.close()
                                else:
                                    self.__appendf(tmppath, spaces_file)
                                tmppath=tmppath.replace(' ', '_')
                                self.fsconfig.append('%s %s %s %s' % (tmppath, uid, gid, mode))
                            else:    
                                self.fsconfig.append('%s %s %s %s' % (self.DIR + entry_inode_path, uid, gid, mode))
                            for fuk_symb in fuking_symbols:
                                tmppath=tmppath.replace(fuk_symb, '\\'+fuk_symb)
                            self.context.append('/%s %s' % (tmppath, con))
                        else:
                            if con == '':
                                tmppath=self.DIR + entry_inode_path
                                if (tmppath).find(' ',1,len(tmppath))>0:
                                    spaces_file=self.BASE_MYDIR + 'config' + os.sep + self.FileName + '_space.txt'
                                    if not os.path.isfile(spaces_file):
                                        f = open(spaces_file, 'tw', encoding='utf-8')
                                        self.__appendf(tmppath, spaces_file)
                                        f.close()
                                    else:
                                        self.__appendf(tmppath, spaces_file)
                                    tmppath=tmppath.replace(' ', '_')
                                    self.fsconfig.append('%s %s %s %s' % (tmppath, uid, gid, mode + cap))
                                else:    
                                    self.fsconfig.append('%s %s %s %s' % (self.DIR + entry_inode_path, uid, gid, mode + cap))
                            else:
                                tmppath=self.DIR + entry_inode_path
                                if (tmppath).find(' ',1,len(tmppath))>0:
                                    spaces_file=self.BASE_MYDIR + 'config' + os.sep + self.FileName + '_space.txt'
                                    if not os.path.isfile(spaces_file):
                                        f = open(spaces_file, 'tw', encoding='utf-8')
                                        self.__appendf(tmppath, spaces_file)
                                        f.close()
                                    else:
                                        self.__appendf(tmppath, spaces_file)
                                    tmppath=tmppath.replace(' ', '_')
                                    self.fsconfig.append('%s %s %s %s' % (tmppath, uid, gid, mode + cap))
                                else:    
                                    self.fsconfig.append('%s %s %s %s' % (self.DIR + entry_inode_path, uid, gid, mode + cap))
                                for fuk_symb in fuking_symbols:
                                    tmppath=tmppath.replace(fuk_symb, '\\'+fuk_symb)
                                self.context.append('/%s %s' % (tmppath, con))
                elif entry_inode.is_file:
                    total_size = int(getattr(entry_inode.inode, 'i_size', 0) or 0)
                    if os.name == 'nt':
                        if entry_name.endswith('/'):
                            entry_name = entry_name[:-1]
                        file_target = self.EXTRACT_DIR + entry_inode_path.replace('/', os.sep).replace(' ','_').replace('"','')
                    else:
                        file_target = self.EXTRACT_DIR + entry_inode_path.replace(' ','_').replace('"','')
                    if not os.path.isdir(os.path.dirname(file_target)):
                        os.makedirs(os.path.dirname(file_target))
                    if executor is not None and total_size >= self.PARALLEL_MIN_SIZE:
                        # 大文件交给线程池：每个线程用自己的 Volume 文件句柄读取，
                        # 主线程继续扫描目录和收集 fs_config/context。
                        futures.append(executor.submit(
                            _copy_large_file,
                            (entry_inode_idx, entry_type, entry_inode_path, file_target,
                             total_size, mode, uid, gid)))
                    else:
                        src = entry_inode.open_read()
                        written = 0
                        last_report = 0
                        self._report_progress(entry_inode_path, 0, total_size)
                        with open(file_target, 'wb') as out:
                            while True:
                                chunk = src.read(1024 * 1024)
                                if not chunk:
                                    break
                                out.write(chunk)
                                written += len(chunk)
                                if written - last_report >= 8 * 1024 * 1024:
                                    self._report_progress(entry_inode_path, written, total_size)
                                    last_report = written
                        if os.name == 'posix':
                            os.chmod(file_target, int(mode, 8))
                            try:
                                os.chown(file_target, uid, gid)
                            except (PermissionError, OSError):
                                pass
                        self._report_progress(entry_inode_path, written, total_size)
                    if cap == '' and con == '':
                        tmppath=self.DIR + entry_inode_path
                        if (tmppath).find(' ',1,len(tmppath))>0:
                            spaces_file=self.BASE_MYDIR + 'config' + os.sep + self.FileName + '_space.txt'
                            if not os.path.isfile(spaces_file):
                                f = open(spaces_file, 'tw', encoding='utf-8')
                                self.__appendf(tmppath, spaces_file)
                                f.close()
                            else:
                                self.__appendf(tmppath, spaces_file)
                            tmppath=tmppath.replace(' ', '_')
                            self.fsconfig.append('%s %s %s %s' % (tmppath, uid, gid, mode))
                        else:    
                            self.fsconfig.append('%s %s %s %s' % (self.DIR + entry_inode_path, uid, gid, mode))
                    else:
                        if cap == '':
                            tmppath=self.DIR + entry_inode_path
                            if (tmppath).find(' ',1,len(tmppath))>0:
                                spaces_file=self.BASE_MYDIR + 'config' + os.sep + self.FileName + '_space.txt'
                                if not os.path.isfile(spaces_file):
                                    f = open(spaces_file, 'tw', encoding='utf-8')
                                    self.__appendf(tmppath, spaces_file)
                                    f.close()
                                else:
                                    self.__appendf(tmppath, spaces_file)
                                tmppath=tmppath.replace(' ', '_')
                                self.fsconfig.append('%s %s %s %s' % (tmppath, uid, gid, mode))
                            else:    
                                self.fsconfig.append('%s %s %s %s' % (self.DIR + entry_inode_path, uid, gid, mode))
                            for fuk_symb in fuking_symbols:
                                tmppath=tmppath.replace(fuk_symb, '\\'+fuk_symb)
                            self.context.append('/%s %s' % (tmppath, con))
                        else:
                            if con == '':
                                tmppath=self.DIR + entry_inode_path
                                if (tmppath).find(' ',1,len(tmppath))>0:
                                    spaces_file=self.BASE_MYDIR + 'config' + os.sep + self.FileName + '_space.txt'
                                    if not os.path.isfile(spaces_file):
                                        f = open(spaces_file, 'tw', encoding='utf-8')
                                        self.__appendf(tmppath, spaces_file)
                                        f.close()
                                    else:
                                        self.__appendf(tmppath, spaces_file)
                                    tmppath=tmppath.replace(' ', '_')
                                    self.fsconfig.append('%s %s %s %s' % (tmppath, uid, gid, mode + cap))
                                else:    
                                    self.fsconfig.append('%s %s %s %s' % (self.DIR + entry_inode_path, uid, gid, mode + cap))
                            else:
                                tmppath=self.DIR + entry_inode_path
                                if (tmppath).find(' ',1,len(tmppath))>0:
                                    spaces_file=self.BASE_MYDIR + 'config' + os.sep + self.FileName + '_space.txt'
                                    if not os.path.isfile(spaces_file):
                                        f = open(spaces_file, 'tw', encoding='utf-8')
                                        self.__appendf(tmppath, spaces_file)
                                        f.close()
                                    else:
                                        self.__appendf(tmppath, spaces_file)
                                    tmppath=tmppath.replace(' ', '_')
                                    self.fsconfig.append('%s %s %s %s' % (tmppath, uid, gid, mode + cap))
                                else:    
                                    self.fsconfig.append('%s %s %s %s' % (self.DIR + entry_inode_path, uid, gid, mode + cap))
                                for fuk_symb in fuking_symbols:
                                    tmppath=tmppath.replace(fuk_symb, '\\'+fuk_symb)
                                self.context.append('/%s %s' % (tmppath, con))
                elif entry_inode.is_symlink:
                    try:
                        link_target = entry_inode.open_read().read().decode("utf8")
                        target = self.EXTRACT_DIR + entry_inode_path.replace(' ', '_').replace('"','')
                        if cap == '' and con == '':
                            tmppath=self.DIR + entry_inode_path
                            if (tmppath).find(' ',1,len(tmppath))>0:
                                spaces_file=self.BASE_MYDIR + 'config' + os.sep + self.FileName + '_space.txt'
                                if not os.path.isfile(spaces_file):
                                    f = open(spaces_file, 'tw', encoding='utf-8')
                                    self.__appendf(tmppath, spaces_file)
                                    f.close()
                                else:
                                    self.__appendf(tmppath, spaces_file)
                                tmppath=tmppath.replace(' ', '_')
                                self.fsconfig.append('%s %s %s %s %s' % (tmppath, uid, gid, mode, link_target))
                            else:    
                                self.fsconfig.append('%s %s %s %s %s' % (self.DIR + entry_inode_path, uid, gid, mode, link_target))
                        else:
                            if cap == '':
                                tmppath=self.DIR + entry_inode_path
                                if (tmppath).find(' ',1,len(tmppath))>0:
                                    spaces_file=self.BASE_MYDIR + 'config' + os.sep + self.FileName + '_space.txt'
                                    if not os.path.isfile(spaces_file):
                                        f = open(spaces_file, 'tw', encoding='utf-8')
                                        self.__appendf(tmppath, spaces_file)
                                        f.close()
                                    else:
                                        self.__appendf(tmppath, spaces_file)
                                    tmppath=tmppath.replace(' ', '_')
                                    self.fsconfig.append('%s %s %s %s %s' % (tmppath, uid, gid, mode, link_target))
                                else:    
                                    self.fsconfig.append('%s %s %s %s %s' % (self.DIR + entry_inode_path, uid, gid, mode, link_target))
                                for fuk_symb in fuking_symbols:
                                    tmppath=tmppath.replace(fuk_symb, '\\'+fuk_symb)
                                self.context.append('/%s %s' % (tmppath, con))
                            else:
                                if con == '':
                                    tmppath=self.DIR + entry_inode_path
                                    if (tmppath).find(' ',1,len(tmppath))>0:
                                        spaces_file=self.BASE_MYDIR + 'config' + os.sep + self.FileName + '_space.txt'
                                        if not os.path.isfile(spaces_file):
                                            f = open(spaces_file, 'tw', encoding='utf-8')
                                            self.__appendf(tmppath, spaces_file)
                                            f.close()
                                        else:
                                            self.__appendf(tmppath, spaces_file)
                                        tmppath=tmppath.replace(' ', '_')
                                        self.fsconfig.append('%s %s %s %s %s' % (tmppath, uid, gid, mode + cap, link_target))
                                    else:    
                                        self.fsconfig.append('%s %s %s %s %s' % (self.DIR + entry_inode_path, uid, gid, mode + cap, link_target))
                                else:
                                    tmppath=self.DIR + entry_inode_path
                                    if (tmppath).find(' ',1,len(tmppath))>0:
                                        spaces_file=self.BASE_MYDIR + 'config' + os.sep + self.FileName + '_space.txt'
                                        if not os.path.isfile(spaces_file):
                                            f = open(spaces_file, 'tw', encoding='utf-8')
                                            self.__appendf(tmppath, spaces_file)
                                            f.close()
                                        else:
                                            self.__appendf(tmppath, spaces_file)
                                        tmppath=tmppath.replace(' ', '_')
                                        self.fsconfig.append('%s %s %s %s %s' % (tmppath, uid, gid, mode + cap, link_target))
                                    else:    
                                        self.fsconfig.append('%s %s %s %s %s' % (self.DIR + entry_inode_path, uid, gid, mode + cap, link_target))
                                    for fuk_symb in fuking_symbols:
                                        tmppath=tmppath.replace(fuk_symb, '\\'+fuk_symb)
                                    self.context.append('/%s %s' % (tmppath, con))
                        if os.path.islink(target):
                            try:
                                os.remove(target)
                            except:
                                pass
                        if os.path.isfile(target):
                            try:
                                os.remove(target)
                            except:
                                pass
                        if os.name == 'posix':
                            os.symlink(link_target, target)
                        if os.name == 'nt':
                            with open(target.replace('/', os.sep), 'wb') as out:
                                tmp = bytes.fromhex('213C73796D6C696E6B3EFFFE')
                                for index in list(link_target):
                                    tmp = tmp + struct.pack('>sx', index.encode('utf-8'))
                                out.write(tmp + struct.pack('xx'))
                        if not all(c in string.printable for c in link_target):
                            pass
                        if entry_inode_path[1:] == entry_name or link_target[1:] == entry_name:
                            self.symlinks.append('%s %s' % (link_target, entry_inode_path[1:]))
                        else:
                            self.symlinks.append('%s %s' % (link_target, self.DIR + entry_inode_path))
                    except:
                        try:
                            link_target_block = int.from_bytes(entry_inode.open_read().read(), "little")
                            link_target = root_inode.volume.read(link_target_block * root_inode.volume.block_size, entry_inode.inode.i_size).decode("utf8")
                            target = self.EXTRACT_DIR + entry_inode_path.replace(' ', '_').replace('"','')
                            if link_target and all(c in string.printable for c in link_target):
                                if cap == '' and con == '':
                                    tmppath=self.DIR + entry_inode_path
                                    if (tmppath).find(' ',1,len(tmppath))>0:
                                        spaces_file=self.BASE_MYDIR + 'config' + os.sep + self.FileName + '_space.txt'
                                        if not os.path.isfile(spaces_file):
                                            f = open(spaces_file, 'tw', encoding='utf-8')
                                            self.__appendf(tmppath, spaces_file)
                                            f.close()
                                        else:
                                            self.__appendf(tmppath, spaces_file)
                                        tmppath=tmppath.replace(' ', '_')
                                        self.fsconfig.append('%s %s %s %s %s' % (tmppath, uid, gid, mode, link_target))
                                    else:    
                                        self.fsconfig.append('%s %s %s %s %s' % (self.DIR + entry_inode_path, uid, gid, mode, link_target))
                                else:
                                    if cap == '':
                                        tmppath=self.DIR + entry_inode_path
                                        if (tmppath).find(' ',1,len(tmppath))>0:
                                            spaces_file=self.BASE_MYDIR + 'config' + os.sep + self.FileName + '_space.txt'
                                            if not os.path.isfile(spaces_file):
                                                f = open(spaces_file, 'tw', encoding='utf-8')
                                                self.__appendf(tmppath, spaces_file)
                                                f.close()
                                            else:
                                                self.__appendf(tmppath, spaces_file)
                                            tmppath=tmppath.replace(' ', '_')
                                            self.fsconfig.append('%s %s %s %s %s' % (tmppath, uid, gid, mode, link_target))
                                        else:    
                                            self.fsconfig.append('%s %s %s %s %s' % (self.DIR + entry_inode_path, uid, gid, mode, link_target))
                                        for fuk_symb in fuking_symbols:
                                            tmppath=tmppath.replace(fuk_symb, '\\'+fuk_symb)
                                        self.context.append('/%s %s' % (tmppath, con))
                                    else:
                                        if con == '':
                                            tmppath=self.DIR + entry_inode_path
                                            if (tmppath).find(' ',1,len(tmppath))>0:
                                                spaces_file=self.BASE_MYDIR + 'config' + os.sep + self.FileName + '_space.txt'
                                                if not os.path.isfile(spaces_file):
                                                    f = open(spaces_file, 'tw', encoding='utf-8')
                                                    self.__appendf(tmppath, spaces_file)
                                                    f.close()
                                                else:
                                                    self.__appendf(tmppath, spaces_file)
                                                tmppath=tmppath.replace(' ', '_')
                                                self.fsconfig.append('%s %s %s %s %s' % (tmppath, uid, gid, mode + cap, link_target))
                                            else:    
                                                self.fsconfig.append('%s %s %s %s %s' % (self.DIR + entry_inode_path, uid, gid, mode + cap, link_target))
                                        else:
                                            tmppath=self.DIR + entry_inode_path
                                            if (tmppath).find(' ',1,len(tmppath))>0:
                                                spaces_file=self.BASE_MYDIR + 'config' + os.sep + self.FileName + '_space.txt'
                                                if not os.path.isfile(spaces_file):
                                                    f = open(spaces_file, 'tw', encoding='utf-8')
                                                    self.__appendf(tmppath, spaces_file)
                                                    f.close()
                                                else:
                                                    self.__appendf(tmppath, spaces_file)
                                                tmppath=tmppath.replace(' ', '_')
                                                self.fsconfig.append('%s %s %s %s %s' % (tmppath, uid, gid, mode + cap, link_target))
                                            else:    
                                                self.fsconfig.append('%s %s %s %s %s' % (self.DIR + entry_inode_path, uid, gid, mode + cap, link_target))
                                            for fuk_symb in fuking_symbols:
                                                tmppath=tmppath.replace(fuk_symb, '\\'+fuk_symb)
                                            self.context.append('/%s %s' % (tmppath, con))
                                if os.name == 'posix':
                                    os.symlink(link_target, target)
                                if os.name == 'nt':
                                    with open(target.replace('/', os.sep), 'wb') as out:
                                        tmp = bytes.fromhex('213C73796D6C696E6B3EFFFE')
                                        for index in list(link_target):
                                            tmp = tmp + struct.pack('>sx', index.encode('utf-8'))
                                        out.write(tmp + struct.pack('xx'))
                            else:
                                pass
                        except:
                            pass
                            
        dir_my = self.CONFING_DIR + os.sep
        if not os.path.isdir(dir_my):
            os.makedirs(dir_my)
       # f = open(dir_my + self.FileName + '_pack.sh', 'tw', encoding='utf-8')
       # self.__appendf('make_ext4fs -T -1 -S ./file_contexts -C ./fs_config -l ' +str(os.path.getsize(self.OUTPUT_IMAGE_FILE))+ ' -a /'+self.FileName+' "$outdir"/'+self.FileName+'.new.img '+self.FileName+'', dir_my + self.FileName + '_pack.sh')
       # f.close()
       # f = open(dir_my + self.FileName + '_pack_sparse.sh', 'tw', encoding='utf-8')
       # self.__appendf('make_ext4fs -s -T -1 -S ./file_contexts -C ./fs_config -l ' +str(os.path.getsize(self.OUTPUT_IMAGE_FILE))+ ' -a /'+self.FileName+' "$outdir"/'+self.FileName+'.new.img '+self.FileName+'', dir_my + self.FileName + '_pack_sparse.sh')
       # f.close()
        f = open(dir_my + self.FileName + '_size.txt', 'tw', encoding='utf-8')
        self.__appendf(os.path.getsize(self.OUTPUT_IMAGE_FILE), dir_my + self.FileName + '_size.txt')
        f.close()
       # f = open(dir_my + self.FileName + '_name.txt', 'tw', encoding='utf-8')
       # self.__appendf(os.path.basename(self.OUTPUT_IMAGE_FILE).replace(".img", ""), dir_my + self.FileName + '_name.txt')
       # f.close()
        with open(self.OUTPUT_IMAGE_FILE, 'rb') as file:
            root = ext4.Volume(file).root
            dirlist = []
            for file_name, inode_idx, file_type in root.open_dir():
                dirlist.append(file_name)
            dirr = self.__file_name(os.path.basename(self.OUTPUT_IMAGE_FILE).split('.')[0]) #11.05.18
            setattr(self, 'DIR', dirr)
            completed = False
            try:
                scan_dir(root)
                if executor is not None:
                    for fut in futures:
                        fut.result()
                completed = True
            finally:
                if executor is not None:
                    if not completed:
                        for fut in futures:
                            fut.cancel()
                    executor.shutdown(wait=True)
                for fh in _opened:
                    try:
                        fh.close()
                    except Exception:
                        pass
            for c in self.fsconfig:
                if dirr == 'vendor':
                    self.fsconfig.insert(0, '/' + ' 0 2000 0755')
                    self.fsconfig.insert(1, dirr + ' 0 2000 0755')
                elif dirr == 'system':
                    self.fsconfig.insert(0, '/' + ' 0 0 0755')
                    self.fsconfig.insert(1, '/' + 'lost+found' + ' 0 0 0700')
                    self.fsconfig.insert(2, dirr + ' 0 0 0755')
                else:
                    self.fsconfig.insert(0, '/' + ' 0 0 0755')
                    self.fsconfig.insert(1, dirr + ' 0 0 0755')
                break 

            self.__appendf('\n'.join(self.fsconfig), self.CONFING_DIR + os.sep + fs_config_file)
            if self.context: #11.05.18
                self.context.sort() #11.05.18
                for c in self.context:
                    if re.search('lost..found', c):
                        self.context.insert(0, '/' + ' ' + c.split(" ")[1])                    
                        self.context.insert(1, '/' + dirr +'(/.*)? ' + c.split(" ")[1])
                        self.context.insert(2, '/' + dirr + ' ' + c.split(" ")[1])
                        self.context.insert(3, '/' + dirr + '/lost+found' + ' ' + c.split(" ")[1])
                        break

                for c in self.context:
                    if re.search('/system/system/build..prop ', c):
                        self.context.insert(3, '/lost+found' + ' u:object_r:rootfs:s0')
                        self.context.insert(4, '/' + dirr + '/' + dirr + '(/.*)? ' + c.split(" ")[1])
                        break
                self.__appendf('\n'.join(self.context), contexts) #11.05.18

    def __converSimgToImg(self, target):
        """将 Android sparse image 转换为 raw ext4 image"""
        out_target = target.replace(".img", ".raw.img")
        with open(target, "rb") as img_file:
            header = ext4_file_header(img_file.read(EXT4_SPARSE_HEADER_LEN))
            # 文件头大小非标准时，跳过多余的头部字节
            if header.file_header_size > EXT4_SPARSE_HEADER_LEN:
                img_file.seek(header.file_header_size - EXT4_SPARSE_HEADER_LEN, 1)
            with open(out_target, "wb") as raw_out:
                while header.total_chunks > 0:
                    chunk = ext4_chunk_header(img_file.read(EXT4_CHUNK_HEADER_SIZE))
                    chunk_data_size = chunk.total_size - header.chunk_header_size
                    out_bytes = chunk.chunk_size * header.block_size
                    if chunk.type == 0xCAC1:      # CHUNK_TYPE_RAW：原样复制数据
                        if header.chunk_header_size > EXT4_CHUNK_HEADER_SIZE:
                            img_file.seek(header.chunk_header_size - EXT4_CHUNK_HEADER_SIZE, 1)
                        raw_out.write(img_file.read(chunk_data_size))
                    elif chunk.type == 0xCAC2:    # CHUNK_TYPE_FILL：用 4 字节填充值重复填满
                        if header.chunk_header_size > EXT4_CHUNK_HEADER_SIZE:
                            img_file.seek(header.chunk_header_size - EXT4_CHUNK_HEADER_SIZE, 1)
                        fill = img_file.read(4)
                        if chunk_data_size > 4:
                            img_file.read(chunk_data_size - 4)
                        repeats = out_bytes // 4
                        raw_out.write(fill * repeats)
                        rem = out_bytes % 4
                        if rem:
                            raw_out.write(fill[:rem])
                    elif chunk.type == 0xCAC3:    # CHUNK_TYPE_DONT_CARE：输出 0
                        if header.chunk_header_size > EXT4_CHUNK_HEADER_SIZE:
                            img_file.seek(header.chunk_header_size - EXT4_CHUNK_HEADER_SIZE, 1)
                        if chunk_data_size:
                            img_file.read(chunk_data_size)
                        raw_out.write(b'\x00' * out_bytes)
                    else:                        # CHUNK_TYPE_CRC32 / 未知类型：跳过输入数据，输出 0
                        if header.chunk_header_size > EXT4_CHUNK_HEADER_SIZE:
                            img_file.seek(header.chunk_header_size - EXT4_CHUNK_HEADER_SIZE, 1)
                        if chunk_data_size:
                            img_file.read(chunk_data_size)
                        raw_out.write(b'\x00' * out_bytes)
                    header.total_chunks -= 1
        self.OUTPUT_IMAGE_FILE = out_target
    
    def fixmoto(self, input_file):
        """MOTO 结构修复（#39）：只在**副本**上操作，绝不删除/覆盖用户原镜像。

        返回实际用于解包的镜像路径：
          - 未检测到 MOTO 结构，或未定位到有效特征 → 原样返回 input_file（不做任何改动）；
          - 命中特征 → 生成 ``<input_file>.motofix``（从特征偏移到文件末尾）并返回该路径，
            用户原镜像保持不动。

        旧实现无论是否找到特征都会 ``os.remove(input_file)``，失败还被 ``except: pass``
        静默吞掉，导致底包镜像被删除或被替换成 15360 字节截断文件；本实现彻底去掉
        删除与重命名，并对负索引/越界做了保护。
        """
        if not os.path.exists(input_file):
            return input_file
        try:
            with open(input_file, 'rb') as f:
                data = f.read(500000)
        except OSError as e:
            print(".....MOTO check skipped (%s)" % e)
            return input_file
        if not re.search(b'\x4d\x4f\x54\x4f', data):     # 'MOTO'
            return input_file
        offset = 0
        for m in re.finditer(b'\x53\xEF', data):
            i = m.start() - 1080
            # 越界保护：特征过于靠前（i<0）或超出已读数据（i>=len）时跳过，不再抛 IndexError
            if i < 0 or i >= len(data):
                continue
            if data[i] == 0:
                offset = i
                break
        if offset <= 0:
            print(".....MOTO structure found but no valid offset, keep original image")
            return input_file
        output_file = input_file + ".motofix"
        try:
            with open(input_file, 'rb') as f, open(output_file, 'wb') as o:
                f.seek(offset)
                # 旧实现只写 15360 字节（必然得到无法解包的残缺镜像），这里写完整剩余内容
                while True:
                    chunk = f.read(4 * 1024 * 1024)
                    if not chunk:
                        break
                    o.write(chunk)
        except OSError as e:
            print(".....MOTO fix failed (%s), keep original image" % e)
            try:
                if os.path.exists(output_file):
                    os.remove(output_file)
            except OSError:
                pass
            return input_file
        print(".....MOTO structure fixed -> %s (original image untouched)"
              % os.path.basename(output_file))
        return output_file

    def __getTypeTarget(self, target):
        """
        检测镜像类型：
          'simg' -> Android sparse image（解包前需先转 raw）
          'img'  -> raw ext4 image
        """
        _, file_extension = os.path.splitext(target)
        if file_extension == '.img' and is_sparse_image(target):
            return 'simg'
        return 'img'

    def main(self, target, output_dir, config_dir=None, progress_cb=None):
        if progress_cb is not None:
            self.progress_cb = progress_cb
        self.BASE_DIR = (os.path.realpath(os.path.dirname(target)) + os.sep)
        self.BASE_MYDIR = output_dir + os.sep
        self.EXTRACT_DIR = os.path.realpath(os.path.dirname(output_dir)) + os.sep + self.__file_name(os.path.basename(output_dir)) #output_dir
        self.OUTPUT_IMAGE_FILE = self.BASE_DIR + os.path.basename(target)
        self.OUTPUT_MYIMAGE_FILE = os.path.basename(target)
        self.MYFileName = os.path.basename(self.OUTPUT_IMAGE_FILE).replace(".img", "")
        self.FileName = self.__file_name(os.path.basename(target))
        target_type = self.__getTypeTarget(target)
        # #229：CONFIG_DIR 参数化传入（库调用不再耦合 sys.argv）；
        # 命令行模式（python imgextractor.py img out config）仍保留 sys.argv 兼容
        if config_dir is not None:
            self.CONFING_DIR = config_dir + os.sep + 'config'
        elif sys.argv.__len__() == 3:
            self.CONFING_DIR = sys.argv[2] + os.sep + 'config'
        else:
            self.CONFING_DIR = output_dir + os.sep + ".." + os.sep + 'config'        
        _cleanup = []          # 需要在解包后清理的中间文件（绝不含用户原镜像）
        if target_type == 'simg':
            print(".....Convert %s to %s" % (os.path.basename(target), os.path.basename(target).replace(".img", ".raw.img")))
            self.__converSimgToImg(target)
            _simg_tmp = os.path.abspath(self.OUTPUT_IMAGE_FILE)
            _cleanup.append(_simg_tmp)
            with open(_simg_tmp, 'rb') as f:
                data = f.read(500000)
            if re.search(b'\x4d\x4f\x54\x4f', data):
                print(".....Finding MOTO structure! Fixing.....")
                _fixed = self.fixmoto(_simg_tmp)
                if _fixed != _simg_tmp:
                    self.OUTPUT_IMAGE_FILE = _fixed
                    _cleanup.append(_fixed)
            print(".....Extraction from %s to %s" % (os.path.basename(target), os.path.basename(self.EXTRACT_DIR)))
            try:
                self.__ext4extractor()
                print(".....Done! All extraction in %s" % (os.path.basename(self.EXTRACT_DIR)))
            finally:
                # 清理 sparse 转换产物与 MOTO 修复副本（与源镜像同级，避免残留）；用户原镜像不动
                for _tmp in _cleanup:
                    if _tmp == os.path.abspath(target) or not os.path.exists(_tmp):
                        continue
                    try:
                        os.remove(_tmp)
                    except OSError:
                        pass
        if target_type == 'img':
            _src = os.path.abspath(self.OUTPUT_IMAGE_FILE)
            with open(_src, 'rb') as f:
                data = f.read(500000)
            if re.search(b'\x4d\x4f\x54\x4f', data):
                print(".....Finding MOTO structure! Fixing.....")
                _fixed = self.fixmoto(_src)
                if _fixed != _src:
                    self.OUTPUT_IMAGE_FILE = _fixed
                    _cleanup.append(_fixed)
            print(".....Extraction from %s to %s" % (os.path.basename(target), os.path.basename(self.EXTRACT_DIR)))
            try:
                self.__ext4extractor()
                print(".....Done! All extraction in %s" % (os.path.basename(self.EXTRACT_DIR)))
            finally:
                # 仅清理 MOTO 修复副本；用户原镜像（OUTPUT_IMAGE_FILE 初值即 target）绝不动
                for _tmp in _cleanup:
                    if _tmp == os.path.abspath(target) or not os.path.exists(_tmp):
                        continue
                    try:
                        os.remove(_tmp)
                    except OSError:
                        pass

if __name__ == '__main__':
    if sys.argv.__len__() == 3:
        Extractor().main(sys.argv[1], (sys.argv[2] + os.sep + os.path.basename(sys.argv[1]).split('.')[0]))
    else:
        if sys.argv.__len__() == 2:
            if not os.path.isdir("out"):
                os.makedirs("out")
            Extractor().main(sys.argv[1], "out" + os.sep + os.path.basename(sys.argv[1]).split('.')[0])