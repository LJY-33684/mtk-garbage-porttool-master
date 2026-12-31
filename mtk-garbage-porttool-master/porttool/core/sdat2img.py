#!/usr/bin/env python
#====================================================
#          FILE: sdat2img.py
#       AUTHORS: xpirt - luxi78 - howellzhu
#          DATE: 2018-10-27 10:33:21 CEST
#====================================================

from __future__ import print_function
import sys, os, errno


class Sdat2imgError(Exception):
    """转换失败（清单格式错误 / 命令非法 / 无命令 / 输出文件冲突等）。

    旧实现直接 sys.exit(1)：在 GUI 线程里 except Exception 抓不到 SystemExit，
    表现为"流程静默结束、按钮恢复可用"，失败原因只进 stderr。改为抛异常后，
    调用方（utils / CLI / GUI）都能拿到原因并显示出来。
    """


def main(TRANSFER_LIST_FILE, NEW_DATA_FILE, OUTPUT_IMAGE_FILE, log=None):
    """log：可选日志对象（有 .write）或回调函数（直接调用）；None 时输出到 stdout。"""
    def out(s, err=False):
        if log:
            if hasattr(log, 'write'):
                log.write(s)
            else:
                log(s)
        else:
            print(s, end='', file=sys.stderr if err else sys.stdout)
    __version__ = '1.2'

    out('sdat2img binary - version: {}\n'.format(__version__))

    def rangeset(src):
        src_set = src.split(',')
        try:
            num_set = [int(item) for item in src_set]
        except ValueError:
            raise Sdat2imgError('Error on parsing following data to rangeset:\n{}'.format(src))
        if len(num_set) != num_set[0] + 1:
            raise Sdat2imgError('Error on parsing following data to rangeset:\n{}'.format(src))

        return tuple([(num_set[i], num_set[i + 1]) for i in range(1, len(num_set), 2)])

    def parse_transfer_list_file(path):
        try:
            trans_list = open(path, 'r', encoding='utf-8-sig')
        except OSError as e:
            raise Sdat2imgError('无法打开 transfer list：{}（{}）'.format(path, e))
        try:
            # First line in transfer list is the version number
            _line = trans_list.readline()
            try:
                version = int(_line)
            except ValueError:
                raise Sdat2imgError('transfer list 首行不是版本号：{!r}'.format(_line))

            # Second line in transfer list is the total number of blocks we expect to write
            _line = trans_list.readline()
            try:
                new_blocks = int(_line)
            except ValueError:
                raise Sdat2imgError('transfer list 第二行不是块数：{!r}'.format(_line))

            if version >= 2:
                # Third line is how many stash entries are needed simultaneously
                trans_list.readline()
                # Fourth line is the maximum number of blocks that will be stashed simultaneously
                trans_list.readline()

            # Subsequent lines are all individual transfer commands
            commands = []
            for raw in trans_list:
                line = raw.split(' ')
                cmd = line[0].strip()
                if not cmd:
                    continue  # 空行跳过（旧实现会把空行当成非法命令直接退出）
                if cmd in ['erase', 'new', 'zero']:
                    if len(line) < 2 or not line[1].strip():
                        raise Sdat2imgError('命令 "{}" 缺少区间参数'.format(cmd))
                    commands.append([cmd, rangeset(line[1].strip())])
                else:
                    # Skip lines starting with numbers, they are not commands anyway
                    if not cmd[0].isdigit():
                        raise Sdat2imgError('Command "{}" is not valid.'.format(cmd))
        finally:
            trans_list.close()
        return version, new_blocks, commands

    BLOCK_SIZE = 4096

    version, new_blocks, commands = parse_transfer_list_file(TRANSFER_LIST_FILE)

    if not commands:
        raise Sdat2imgError('transfer list 中没有任何命令（erase/new/zero），无法转换')

    if version == 1:
        out('Android Lollipop 5.0 detected!\n')
    elif version == 2:
        out('Android Lollipop 5.1 detected!\n')
    elif version == 3:
        out('Android Marshmallow 6.x detected!\n')
    elif version == 4:
        out('Android Nougat 7.x / Oreo 8.x detected!\n')
    else:
        out('Unknown Android version!\n')

    # 输出镜像是工具生成的中间产物，直接覆盖写入
    # （旧版 "Don't clobber" 注释与 'wb' 覆盖行为矛盾，且 EEXIST 分支实际不可达，已修正）
    try:
        output_img = open(OUTPUT_IMAGE_FILE, 'wb')
    except IOError as e:
        if e.errno == errno.EEXIST:
            raise Sdat2imgError('Error: the output file "{}" already exists. '
                               'Remove it, rename it, or choose a different file name.'
                               .format(e.filename))
        raise

    new_data_file = None
    try:
        new_data_file = open(NEW_DATA_FILE, 'rb')
        all_block_sets = [i for command in commands for i in command[1]]
        max_file_size = max(pair[1] for pair in all_block_sets) * BLOCK_SIZE

        for command in commands:
            if command[0] == 'new':
                for block in command[1]:
                    begin = block[0]
                    end = block[1]
                    block_count = end - begin
                    out('Copying {} blocks into position {}...\n'.format(block_count, begin))

                    # Position output file
                    output_img.seek(begin * BLOCK_SIZE)

                    # Copy one block at a time
                    while(block_count > 0):
                        output_img.write(new_data_file.read(BLOCK_SIZE))
                        block_count -= 1
            else:
                out('Skipping command {}...\n'.format(command[0]))

        # Make file larger if necessary
        if(output_img.tell() < max_file_size):
            output_img.truncate(max_file_size)
    except BaseException:
        # 失败时清理半成品，避免后续流程误用不完整的 system.img
        try:
            output_img.close()
        except Exception:
            pass
        if new_data_file is not None:
            try:
                new_data_file.close()
            except Exception:
                pass
        try:
            if os.path.exists(OUTPUT_IMAGE_FILE):
                os.remove(OUTPUT_IMAGE_FILE)
        except OSError:
            pass
        raise

    output_img.close()
    new_data_file.close()
    out('Done! Output image: {}\n'.format(os.path.realpath(OUTPUT_IMAGE_FILE)))


if __name__ == '__main__':
    try:
        TRANSFER_LIST_FILE = str(sys.argv[1])
        NEW_DATA_FILE = str(sys.argv[2])
    except IndexError:
        print('\nUsage: sdat2img.py <transfer_list> <system_new_file> [system_img]\n')
        print('    <transfer_list>: transfer list file\n')
        print('    <system_new_file>: system new dat file\n')
        print('    [system_img]: output system image\n\n')
        print('Visit xda thread for more information.\n')
        input('Press ENTER to exit...')
        sys.exit()

    try:
        OUTPUT_IMAGE_FILE = str(sys.argv[3])
    except IndexError:
        OUTPUT_IMAGE_FILE = 'system.img'

    try:
        main(TRANSFER_LIST_FILE, NEW_DATA_FILE, OUTPUT_IMAGE_FILE)
    except Sdat2imgError as e:
        print('sdat2img failed: {}'.format(e), file=sys.stderr)
        sys.exit(1)
