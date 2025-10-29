#!/usr/bin/env python3
"""
PDF 平均分割脚本

使用 pypdf 库将 PDF 文件平均分割成 n 个文件。

使用方法:
    python split_pdf.py input.pdf 3

参数:
    input_file: 输入的 PDF 文件路径
    n: 分割的文件数量
"""

import argparse
import os
import sys
from pathlib import Path

try:
    from pypdf import PdfReader, PdfWriter
except ImportError:
    print("错误: 未找到 pypdf 库。请运行: pip install pypdf")
    sys.exit(1)


def validate_inputs(input_file, n):
    """验证输入参数"""
    # 检查文件是否存在
    if not os.path.exists(input_file):
        print(f"错误: 文件 '{input_file}' 不存在")
        return False

    # 检查是否为 PDF 文件
    if not input_file.lower().endswith('.pdf'):
        print(f"错误: '{input_file}' 不是 PDF 文件")
        return False

    # 检查分割数量
    try:
        n = int(n)
        if n <= 0:
            print("错误: 分割数量必须为正整数")
            return False
    except ValueError:
        print("错误: 分割数量必须是整数")
        return False

    return True


def split_pdf(input_file, n):
    """分割 PDF 文件"""
    try:
        # 读取 PDF 文件
        reader = PdfReader(input_file)
        total_pages = len(reader.pages)

        print(f"PDF 文件总页数: {total_pages}")

        # 检查分割数量是否超过总页数
        if n > total_pages:
            print(f"错误: 分割数量 ({n}) 不能超过 PDF 总页数 ({total_pages})")
            return False

        # 计算每个文件的页数
        pages_per_file = total_pages // n
        remainder = total_pages % n

        print(f"将分割成 {n} 个文件")
        print(f"每个文件约 {pages_per_file} 页，最后一个文件包含 {pages_per_file + remainder} 页")

        # 获取输出文件的基础名称
        input_path = Path(input_file)
        base_name = input_path.stem
        output_dir = input_path.parent

        # 分割 PDF
        start_page = 0
        for i in range(n):
            # 计算当前文件的页数
            if i == n - 1:  # 最后一个文件包含剩余页
                current_pages = pages_per_file + remainder
            else:
                current_pages = pages_per_file

            # 创建新的 PDF writer
            writer = PdfWriter()

            # 添加页面
            for page_num in range(start_page, start_page + current_pages):
                writer.add_page(reader.pages[page_num])

            # 生成输出文件名
            output_file = output_dir / f"{base_name}_part{i+1}.pdf"

            # 写入文件
            with open(output_file, 'wb') as output_pdf:
                writer.write(output_pdf)

            print(f"已生成: {output_file} (第 {start_page+1}-{start_page+current_pages} 页)")

            start_page += current_pages

        print(f"\n分割完成! 共生成 {n} 个文件")
        return True

    except Exception as e:
        print(f"错误: 处理 PDF 文件时发生错误: {str(e)}")
        return False


def main():
    """主函数"""
    parser = argparse.ArgumentParser(
        description="将 PDF 文件平均分割成 n 个文件",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
    python split_pdf.py document.pdf 3
    python split_pdf.py /path/to/file.pdf 5
        """
    )

    parser.add_argument('input_file', help='输入的 PDF 文件路径')
    parser.add_argument('n', help='分割的文件数量')

    args = parser.parse_args()

    # 验证输入
    if not validate_inputs(args.input_file, args.n):
        sys.exit(1)

    # 分割 PDF
    success = split_pdf(args.input_file, int(args.n))

    if not success:
        sys.exit(1)


if __name__ == "__main__":
    main()
