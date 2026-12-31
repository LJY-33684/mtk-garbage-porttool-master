from sys import stderr
import subprocess
from os import unlink, chmod
from os import name as osname
from os.path import isfile, isdir
import logging
from hashlib import sha1
from shutil import copyfile, rmtree
import zipfile
import platform
import struct

from .archdetect import retTypeAndMachine
from .logtag import tagline

def getsha1(filename):
    with open(filename, 'rb') as f:
        return sha1(f.read()).hexdigest()

def cp(src, dest):
    if isfile(src):
        copyfile(src, dest)

def rm(*files):
    for i in files:
        if isdir(i):
            rmtree(i)
        else:
            if isfile(i):
                unlink(i)

def grep_prop(key, file) -> str:
    with open(file, 'r', encoding='utf-8-sig') as f:
        for i in iter(f.readline, ""):
            if key in i:
                return i.split("=")[1].rstrip("\n")

def parseMagiskApk(apk: str, arch: str = "arm64", log=stderr):
    """
    This function will extract useful file from magisk.apk
    """
    def archconv(a):
        ret = a
        match a:
            case "arm64":
                ret = "arm64-v8a"
            case "arm":
                ret = "armeabi-v7a"
        return ret
    
    def archto32(a):
        ret = a
        match a:
            case "arm64-v8a":
                ret = "armeabi-v7a"
            case "x86_64":
                ret = "x86"
        return ret

    def saveto(bytes, path):
        with open(path, 'wb') as f:
            f.write(bytes)
        # #71：magisk32/64/init 等二进制与 magiskboot 一致设为可执行（zipfile 提取默认 0644，
        # 若 magiskboot 在主机端 spawn 它们会 Permission denied）
        try:
            chmod(path, 0o755)
        except OSError:
            pass

    print("- 开始解压需要的文件...", file=log)
    arch = archconv(arch)
    os, p = retTypeAndMachine()
    pp = "x86_64"
    if p == "aarch64":
        pp = "arm64-v8a"
    elif p == "arm":
        pp = "armeabi-v7a"
    stub_found = False
    with zipfile.ZipFile(apk) as z:
        for l in z.filelist:
            # 26.0+
            if "stub.apk" in l.filename:
                saveto(z.read(l), "stub.apk")
                stub_found = True
            # Save a platform magiskboot into bin if linux
            if os!='win' and osname !='nt':
                if f"lib/{pp}/libmagiskboot.so" in l.filename:
                    saveto(z.read(l), "bin/magiskboot")
                    chmod("bin/magiskboot", 0o755)

            if f"lib/{arch}/libmagiskinit.so" in l.filename:
                magisk32_path = f"lib/{archto32(arch)}/libmagisk32.so"
                if magisk32_path in z.namelist():
                    saveto(z.read(magisk32_path), "magisk32")
                else:
                    print(tagline('warn', f"  - 警告：apk 中未找到 {magisk32_path}，跳过 magisk32（请使用完整版 Magisk apk）"), file=log)
                if arch in ["arm64-v8a", "x86_64"]:
                    magisk64_path = f"lib/{arch}/libmagisk64.so"
                    if magisk64_path in z.namelist():
                        saveto(z.read(magisk64_path), "magisk64")
                    else:
                        print(tagline('warn', f"  - 警告：apk 中未找到 {magisk64_path}，跳过 magisk64"), file=log)
                saveto(z.read(f"lib/{arch}/libmagiskinit.so"), "magiskinit")

    if not stub_found:
        print(tagline('warn', "  - 警告：apk 中未找到 stub.apk，跳过 stub（部分 Magisk 版本可能无法正常启动）"), file=log)

class BootPatcher(object):
    def __init__(
        self,
        magiskboot,
        keep_verity: bool = True,
        keep_forceencrypt: bool = True,
        patchvbmeta_flag: bool = False,
        recovery_mode: bool = False,
        legacysar: bool = False,
        progress=None,
        log=stderr,
    ):
        self.magiskboot = magiskboot

        self.keep_verity = keep_verity
        self.keep_forceencrypt = keep_forceencrypt
        self.patchvbmeta_flag = patchvbmeta_flag
        self.recovery_mode = recovery_mode
        self.legacysar = legacysar
        self.progress = progress

        self.log = log

        self._check_ok = self.__check()
        self.__prepare_env()

    def __check(self):
        if not isfile(self.magiskboot):
            print(tagline('error', "- magiskboot文件不存在，无法完成初始化"), file=self.log)
            return False
        # Linux 下校验 ELF 架构，防止 x86_64 目录误放 aarch64 二进制（#2）
        if osname != 'nt':
            try:
                with open(self.magiskboot, 'rb') as f:
                    header = f.read(20)
                if header[:4] == b'\x7fELF' and len(header) >= 20:
                    machine = struct.unpack('<H', header[18:20])[0]
                    host = platform.machine().lower()
                    expected = {
                        'x86_64': 0x3E, 'amd64': 0x3E,
                        'aarch64': 0xB7, 'arm64': 0xB7,
                        'i386': 0x03, 'i686': 0x03,
                    }.get(host)
                    if expected and machine != expected:
                        print(tagline('error', f"- magiskboot 架构不匹配：当前主机 {host}，二进制 e_machine=0x{machine:X}"),
                              file=self.log)
                        return False
            except OSError as e:
                print(tagline('error', f"- 无法读取 magiskboot 架构信息：{e}"), file=self.log)
                return False
        return True

    def __prepare_env(self):
        bool2str = lambda x: "true" if x else "false"
        self.env = {
            "KEEPVERITY": bool2str(self.keep_verity),
            "KEEPFORCEENCRYPT": bool2str(self.keep_forceencrypt),
            "PATCHVBMETAFLAG": bool2str(self.patchvbmeta_flag),
            "RECOVERYMODE": bool2str(self.recovery_mode),
            "LEGACYSAR": bool2str(self.legacysar),
        }

        # This maybe no need
        #for i in self.env:
        #    putenv(i, self.env[i])
    
    def __execv(self, cmd:list):
        """
        Run magiskboot command, already include magiskboot
        return returncode and output
        """
        full = [
            self.magiskboot,
            *cmd
        ]

        if osname == 'nt':
            creationflags = subprocess.CREATE_NO_WINDOW
        else:
            creationflags = 0
        logging.info("Run command : \n"+ " ".join(full))
        try:
            ret = subprocess.run(full,
                                stderr=subprocess.STDOUT,
                                stdout=subprocess.PIPE,
                                shell=False,
                                env=self.env,
                                creationflags=creationflags,
                                timeout=120,
                                )
        except subprocess.TimeoutExpired:
            msg = "magiskboot 命令超过 120 秒未结束，已终止"
            logging.error(msg)
            return -2, msg
        logging.info(ret.stdout.decode())
        return ret.returncode, ret.stdout.decode()
    
    def patch(self, bootimg:str) -> bool:
        # #37：magiskboot 缺失时直接阻断，避免 subprocess 崩溃
        if not self._check_ok:
            print(tagline('error', "- magiskboot缺失，跳过Magisk修补"), file=self.log)
            return False
        # Check bootimg exist
        if not isfile(bootimg):
            print(tagline('error', "- boot 镜像不存在"), file=self.log)
            return False
        
        # Unpack bootimg
        print("- 解包boot镜像...", file=self.log)
        err, ret = self.__execv(["unpack", bootimg])
        logging.info(ret)

        match err:
            case 0: pass
            case 1:
                print(tagline('error', "! 不支持/未知 镜像格式"), file=self.log)
                return False
            case 2:
                print("- ChromeOS 格式boot镜像", file=self.log)
                print(tagline('error', "- 暂不支持"), file=self.log)
                return False
            case _:
                print(tagline('error', "! 无法解包此boot镜像"), file=self.log)
                return False

        print("- 检查ramdisk状态", file=self.log)
        if isfile("ramdisk.cpio"):
            err, ret = self.__execv(["cpio", "ramdisk.cpio", "test"])
            status = err
            skip_backup = ""
        else:
            status = 0
            skip_backup = "#"

        sha = ""
        match (status & 3):
            case 0: # Stock boot
                print("- 检测到原始未修改的boot镜像", file=self.log)
                sha = getsha1(bootimg)
                cp(bootimg, "stock_boot.img")
                cp("ramdisk.cpio", "ramdisk.cpio.orig")
            case 1: # Magisk patched
                print("- 检测到经过magisk修补过的boot镜像", file=self.log)
                err, ret = self.__execv(["cpio", "ramdisk.cpio", "extract .backup/.magisk config.orig", "restore"])
                cp("ramdisk.cpio", "ramdisk.cpio.orig")
                rm("stock_boot.img")
            case 2: # Unsupported
                print(tagline('error', "- boot镜像被未知的程序修改过"), file=self.log)
                print(tagline('warn', "- 请先将其还原之原始的boot镜像"), file=self.log)
                return False
        
        # Sony device
        init = "init"
        if not (status&4) == 0:
            init = "init.real"
        
        if isfile("config.orig"):
            sha = grep_prop("SHA1", "config.orig")
            rm("config.orig")
        
        print("- 修补ramdisk", file=self.log)

        skip32 = "#"
        skip64 = "#"

        if isfile("magisk64"):
            self.__execv(["compress=xz", "magisk64", "magisk64.xz"])
            skip64 = ""
        if isfile("magisk32"):
            self.__execv(["compress=xz", "magisk32", "magisk32.xz"])
            skip32 = ""
        
        stub = False
        if isfile("stub.apk"):
            stub = True
        
        if stub:
            self.__execv(["compress=xz", "stub.apk", "stub.xz"])
        with open("config", 'w', encoding='utf-8') as config:
            config.write(
                f"KEEPVERITY={self.env['KEEPVERITY']}" + "\n" +
                f"KEEPFORCEENCRYPT={self.env['KEEPFORCEENCRYPT']}" + "\n" +
                f"RECOVERYMODE={self.env['RECOVERYMODE']}" + "\n")
            if sha != "":
                config.write(f"SHA1={sha}\n")
        
        err, _ = self.__execv([
            "cpio", "ramdisk.cpio",
            f"add 0750 {init} magiskinit",
            "mkdir 0750 overlay.d",
            "mkdir 0750 overlay.d/sbin",
            f"{skip32} add 0644 overlay.d/sbin/magisk32.xz magisk32.xz",
            f"{skip64} add 0644 overlay.d/sbin/magisk64.xz magisk64.xz",
            *(["add 0644 overlay.d/sbin/stub.xz stub.xz"] if stub else []),
            "patch",
            f"{skip_backup} backup ramdisk.cpio.orig",
            "mkdir 000 .backup",
            "add 000 .backup/.magisk config",
        ])
        if err != 0:
            print(tagline('error', "- 无法修补ramdisk"), file=self.log)
            return False
        
        rm("ramdisk.cpio.orig", "config", "magisk32.xz", "magisk64.xz", "stub.xz")
        
        for dt in "dtb", "kernel_dtb", "extra":
            if isfile(dt):
                err, _ = self.__execv([
                    "dtb", dt, "test"
                ])
                if err != 0:
                    print(f"- Boot 镜像中的{dt}被旧的magisk修补过", file=self.log)
                    print("- 请使用没有修改过的boot镜像再试一次", file=self.log)
                    return False
                err, _ = self.__execv([
                    "dtb", dt, "patch"
                ])
                if err == 0:
                    print(f"- 修补boot镜像中{dt}的fstab")
        
        if isfile("kernel"):
            patchedkernel = False
            err, _ = self.__execv([
                "hexpatch", "kernel",
                "49010054011440B93FA00F71E9000054010840B93FA00F7189000054001840B91FA00F7188010054",
                "A1020054011440B93FA00F7140020054010840B93FA00F71E0010054001840B91FA00F7181010054"
            ])
            if err == 0: patchedkernel = True
            err, _ = self.__execv([
                "hexpatch", "kernel", "821B8012", "E2FF8F12"
            ])
            if err == 0: patchedkernel = True
            if self.legacysar:
                err, _ = self.__execv([
                    "hexpatch", "kernel",
                    "736B69705F696E697472616D667300",
                    "77616E745F696E697472616D667300"
                ])
                if err == 0: patchedkernel = True
            if not patchedkernel: rm("kernel")

        print("- 打包boot镜像", file=self.log)
        err, _ = self.__execv([
            "repack", bootimg
        ])
        if err != 0:
            print(tagline('error', "- 打包boot镜像失败"), file=self.log)
            return False

        self.cleanup()
        print("- 完成！", file=self.log)
        return True

    def cleanup(self):
        rmlist = [
        "magisk32", "magisk32.xz", "magisk64", "magisk64.xz", "magiskinit", "stub.apk"
        ]
        rm(*rmlist)
        print("- 清理文件", file=self.log)
        self.__execv(["cleanup"])

if __name__ == "__main__":
    print(grep_prop("B", "config"))
