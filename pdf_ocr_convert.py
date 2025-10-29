#!/usr/bin/env python3
"""
PDF 繁体转简体脚本

使用 OCR 识别 PDF 文档中的繁体文字，然后转换成简体输出为文本文件。

使用方法:
    python pdf_ocr_convert.py input.pdf

功能:
    - 自动检测 PDF 类型（文字版/扫描版）
    - 支持繁体中文 OCR 识别
    - 自动繁简转换
    - 输出简体文本文件
"""

import argparse
import os
import sys
import tempfile
from pathlib import Path

try:
    import base64
    import toml
    import fitz  # PyMuPDF
    from aip import AipOcr
    from opencc import OpenCC
except ImportError as e:
    print(f"错误: 缺少必要的依赖库。请运行: pip install -r requirements.txt")
    print(f"具体错误: {e}")
    sys.exit(1)


def load_baidu_config(config_path):
    try:
        if os.path.exists(config_path):
            with open(config_path, 'r', encoding='utf-8') as f:
                config = toml.load(f)
                return config.get('ocr', {})
        else:
            print(f"警告: 配置文件 {config_path} 不存在")
            return {}
    except Exception as e:
        print(f"警告: 读取配置文件失败: {e}")
        return {}


class PDFConverter:
    """PDF 繁体转简体转换器"""

    def __init__(self, config_path="/etc/baidu.toml"):
        """初始化转换器"""
        self.cc = OpenCC('t2s')  # 繁体转简体
        self.ocr_client = None
        config = load_baidu_config(config_path)
        self.app_id = config.get('APP_ID')
        self.api_key = config.get('API_KEY')
        self.secret_key = config.get('SECRET_KEY')

    def _init_ocr(self):
        """初始化百度 OCR 引擎"""
        if self.ocr_client is None:
            if not all([self.app_id, self.api_key, self.secret_key]):
                print("错误: 请设置百度 OCR 的 App ID、API Key 和 Secret Key")
                print("使用方法:")
                print("  converter = PDFConverter(app_id='your_app_id', api_key='your_api_key', secret_key='your_secret_key')")
                return False

            print("正在初始化百度 OCR 引擎...")
            self.ocr_client = AipOcr(self.app_id, self.api_key, self.secret_key)
            print("百度 OCR 引擎初始化完成")
        return True

    def _image_to_base64_from_path(self, image_path):
        """从文件路径读取图片并转换为 base64 编码"""
        with open(image_path, 'rb') as f:
            return base64.b64encode(f.read()).decode('utf-8')

    def _image_to_base64_from_bytes(self, image_bytes):
        """从字节数据转换为 base64 编码"""
        return base64.b64encode(image_bytes).decode('utf-8')

    def _extract_text_from_pdf(self, pdf_path):
        """从 PDF 中提取文字"""
        try:
            doc = fitz.open(pdf_path)
            text = ""

            for page_num in range(len(doc)):
                try:
                    page = doc[page_num]
                    page_text = page.get_text()
                    if page_text:
                        text += page_text + "\n"
                except Exception as e:
                    print(f"警告: 第 {page_num + 1} 页文字提取失败: {e}")
                    continue

            doc.close()
            return text.strip()
        except Exception as e:
            print(f"错误: PDF 文字提取失败: {e}")
            return ""

    def _is_scanned_pdf(self, pdf_path, threshold=0.1):
        """判断是否为扫描版 PDF"""
        print("正在检测 PDF 类型...")

        # 尝试提取文字
        extracted_text = self._extract_text_from_pdf(pdf_path)

        if not extracted_text:
            print("检测结果: 扫描版 PDF（无法提取文字）")
            return True

        # 获取 PDF 页数
        try:
            doc = fitz.open(pdf_path)
            total_pages = len(doc)
            doc.close()

            # 估算预期文字量（每页约 500-1000 字符）
            expected_chars = total_pages * 500

            # 如果提取的文字量远少于预期，判断为扫描版
            if len(extracted_text) < expected_chars * threshold:
                print(f"检测结果: 扫描版 PDF（提取文字量: {len(extracted_text)} 字符）")
                return True
            else:
                print(f"检测结果: 文字版 PDF（提取文字量: {len(extracted_text)} 字符）")
                return False

        except Exception as e:
            print(f"警告: 无法获取 PDF 页数，假设为扫描版: {e}")
            return True

    def _ocr_pdf_pages(self, pdf_path, is_vertical=False):
        """对 PDF 页面进行百度 OCR 识别"""
        print("正在将 PDF 转换为图片...")

        # 初始化 OCR
        if not self._init_ocr():
            return ""

        # 创建临时目录
        with tempfile.TemporaryDirectory() as temp_dir:
            try:
                # 使用 PyMuPDF 打开 PDF
                doc = fitz.open(pdf_path)

                print(f"PDF 总页数: {len(doc)}")

                # OCR 识别
                all_text = ""
                for i in range(len(doc)):
                    print(f"正在识别第 {i + 1}/{len(doc)} 页...")

                    try:
                        page = doc[i]

                        # 将页面转换为图片 (zoom=2.0 提高分辨率)
                        pix = page.get_pixmap(matrix=fitz.Matrix(2.0, 2.0), dpi=300)

                        # 获取图片字节数据
                        image_bytes = pix.tobytes("png")

                        # 调用百度 OCR API（传入字节数据，API 会自动转为 base64）
                        options = {
                            'detect_direction': 'true',  # 自动检测文字方向
                            'probability': 'true',       # 返回置信度
                        }

                        # 如果是竖版，添加页面方向参数
                        if is_vertical:
                            # 设置角度检测，增加竖排检测的准确性
                            # 百度 OCR 会自动旋转竖排文字为横排输出
                            # 注意：language_type 参数在某些版本中可能不支持，使用默认值
                            pass

                        result = self.ocr_client.basicGeneral(image_bytes, options)

                        # 检查是否有错误
                        if 'error_code' in result:
                            print(f"OCR 错误: {result.get('error_msg', '未知错误')}")
                            continue

                        # 提取文字
                        page_text = ""
                        if 'words_result' in result:
                            for word_info in result['words_result']:
                                if 'words' in word_info:
                                    text = word_info['words']
                                    if 'probability' in word_info:
                                        confidence = word_info['probability']['average']
                                        if confidence > 0.3:  # 降低置信度阈值
                                            page_text += text + " "
                                    else:
                                        page_text += text + " "

                        all_text += page_text + "\n"

                    except Exception as e:
                        print(f"警告: 第 {i + 1} 页 OCR 识别失败: {e}")
                        continue

                doc.close()
                return all_text.strip()

            except Exception as e:
                print(f"错误: PDF 转图片失败: {e}")
                return ""

    def _get_user_input(self, prompt, valid_options=None):
        """获取用户输入"""
        while True:
            user_input = input(prompt).strip()
            if valid_options is None:
                return user_input
            if user_input.lower() in [opt.lower() for opt in valid_options]:
                return user_input.lower()
            print(f"请输入有效的选项: {', '.join(valid_options)}")

    def _get_page_range(self, total_pages):
        """获取用户指定的页数范围"""
        print(f"\nPDF 文件总页数: {total_pages}")

        while True:
            try:
                start_page = self._get_user_input("请输入起始页码 (1-{}): ".format(total_pages))
                if start_page.lower() == 'q':
                    return None
                start_page = int(start_page)
                if 1 <= start_page <= total_pages:
                    break
                else:
                    print(f"页码必须在 1-{total_pages} 范围内")
            except ValueError:
                print("请输入有效的数字")

        while True:
            try:
                end_page = self._get_user_input("请输入结束页码 ({}): ".format(start_page))
                if end_page.lower() == 'q':
                    return None
                end_page = int(end_page)
                if start_page <= end_page <= total_pages:
                    break
                else:
                    print(f"结束页码必须在 {start_page}-{total_pages} 范围内")
            except ValueError:
                print("请输入有效的数字")

        return (start_page, end_page)

    def _get_text_direction(self):
        """获取文字方向设置"""
        print("\n文字方向设置:")
        print("1. 横版（从左到右，从上到下）- 默认")
        print("2. 竖版（从右到左，从上到下）- 传统中文排版")
        print("注意: 百度 OCR 会自动检测竖排文字并旋转为横排输出")

        direction = self._get_user_input("请选择文字方向 (1/2): ", ['1', '2'])

        if direction == '2':
            print("已选择: 竖版（从右到左，从上到下）")
            print("提示: 百度 OCR 会自动检测竖排文字并旋转为横排输出")
            return True  # 竖版
        else:
            print("已选择: 横版（从左到右，从上到下）")
            return False  # 横版

    def _extract_text_from_pdf_range(self, pdf_path, start_page, end_page):
        """从指定页数范围提取文字"""
        try:
            doc = fitz.open(pdf_path)
            text = ""

            for page_num in range(start_page - 1, end_page):  # 转换为 0-based 索引
                if page_num >= len(doc):
                    break
                try:
                    page = doc[page_num]
                    page_text = page.get_text()
                    if page_text:
                        text += page_text + "\n"
                except Exception as e:
                    print(f"警告: 第 {page_num + 1} 页文字提取失败: {e}")
                    continue

            doc.close()
            return text.strip()
        except Exception as e:
            print(f"错误: PDF 文字提取失败: {e}")
            return ""

    def _ocr_pdf_pages_range(self, pdf_path, start_page, end_page, is_vertical=False):
        """对指定页数范围进行百度 OCR 识别"""
        print("正在将 PDF 转换为图片...")

        # 初始化 OCR
        if not self._init_ocr():
            return ""

        # 创建临时目录
        with tempfile.TemporaryDirectory() as temp_dir:
            try:
                # 使用 PyMuPDF 打开 PDF
                doc = fitz.open(pdf_path)

                # 只处理指定范围的页面
                print(f"正在识别第 {start_page}-{end_page} 页...")

                # OCR 识别
                all_text = ""
                for page_num in range(start_page - 1, end_page):  # 转换为 0-based 索引
                    if page_num >= len(doc):
                        break

                    actual_page = page_num + 1
                    print(f"正在识别第 {actual_page}/{len(doc)} 页...")

                    try:
                        page = doc[page_num]

                        # 将页面转换为图片 (zoom=2.0 提高分辨率)
                        pix = page.get_pixmap(matrix=fitz.Matrix(2.0, 2.0), dpi=300)

                        # 获取图片字节数据
                        image_bytes = pix.tobytes("png")

                        # 调用百度 OCR API（传入字节数据，API 会自动转为 base64）
                        options = {
                            'detect_direction': 'true',  # 自动检测文字方向
                            'probability': 'true',       # 返回置信度
                        }

                        # 如果是竖版，添加页面方向参数
                        if is_vertical:
                            # 设置角度检测，增加竖排检测的准确性
                            # 百度 OCR 会自动旋转竖排文字为横排输出
                            # 注意：language_type 参数在某些版本中可能不支持，使用默认值
                            pass

                        result = self.ocr_client.basicGeneral(image_bytes, options)

                        # 检查是否有错误
                        if 'error_code' in result:
                            print(f"OCR 错误: {result.get('error_msg', '未知错误')}")
                            continue

                        # 提取文字
                        page_text = ""
                        if 'words_result' in result:
                            for word_info in result['words_result']:
                                if 'words' in word_info:
                                    text = word_info['words']
                                    if 'probability' in word_info:
                                        confidence = word_info['probability']['average']
                                        if confidence > 0.3:  # 降低置信度阈值
                                            page_text += text + " "
                                    else:
                                        page_text += text + " "

                        all_text += page_text + "\n"

                    except Exception as e:
                        print(f"警告: 第 {actual_page} 页 OCR 识别失败: {e}")
                        continue

                doc.close()
                return all_text.strip()

            except Exception as e:
                print(f"错误: PDF 转图片失败: {e}")
                return ""

    def convert_pdf_interactive(self, pdf_path):
        """交互式转换 PDF 文件"""
        pdf_path = Path(pdf_path)

        if not pdf_path.exists():
            print(f"错误: 文件 '{pdf_path}' 不存在")
            return False

        if not pdf_path.suffix.lower() == '.pdf':
            print(f"错误: '{pdf_path}' 不是 PDF 文件")
            return False

        print(f"开始处理 PDF 文件: {pdf_path.name}")

        # 检查百度 OCR 配置（提前检查，避免后续问题）
        if not all([self.app_id, self.api_key, self.secret_key]):
            print("警告: 百度 OCR 配置不完整")
            print("请检查 /etc/baidu.toml 文件格式:")
            print(f"{self.app_id}, {self.api_key}, {self.secret_key}")

        # 获取 PDF 总页数
        try:
            doc = fitz.open(pdf_path)
            total_pages = len(doc)
            doc.close()
        except Exception as e:
            print(f"错误: 无法读取 PDF 文件: {e}")
            return False

        # 询问用户页数范围
        print(f"\nPDF 文件总页数: {total_pages}")
        page_range = self._get_page_range(total_pages)
        if page_range is None:
            print("用户取消操作")
            return False

        start_page, end_page = page_range
        print(f"将处理第 {start_page}-{end_page} 页")

        # 询问文字方向
        is_vertical = self._get_text_direction()

        # 判断是否需要 OCR
        print("\n正在检测指定页面是否需要 OCR...")
        extracted_text = self._extract_text_from_pdf_range(pdf_path, start_page, end_page)

        if not extracted_text or len(extracted_text) < 50:  # 如果文字很少，可能需要 OCR
            print("检测结果: 指定页面可能需要 OCR 识别")

            # 检查 OCR 配置是否完整
            if not all([self.app_id, self.api_key, self.secret_key]):
                print("错误: 百度 OCR 配置不完整，无法进行 OCR 识别")
                print("请检查 /etc/baidu.toml 文件格式:")
                return False

            use_ocr = self._get_user_input("是否使用百度 OCR 进行识别? (y/n): ", ['y', 'n', 'yes', 'no'])

            if use_ocr in ['n', 'no']:
                print("用户选择不使用 OCR，退出程序")
                return False

            print("使用 OCR 识别指定页面...")
            text = self._ocr_pdf_pages_range(pdf_path, start_page, end_page, is_vertical)
        else:
            print("检测结果: 指定页面可以直接提取文字")
            print("提取文字版 PDF 内容...")
            text = extracted_text

        if not text:
            print("错误: 未能提取到任何文字内容")
            return False

        print(f"提取到文字: {len(text)} 字符")

        # 繁简转换
        print("正在转换繁体为简体...")
        try:
            simplified_text = self.cc.convert(text)
        except Exception as e:
            print(f"错误: 繁简转换失败: {e}")
            return False

        # 输出文件
        direction_suffix = "_vertical" if is_vertical else "_horizontal"
        output_file = pdf_path.parent / f"{pdf_path.stem}_pages_{start_page}-{end_page}{direction_suffix}_simplified.txt"

        try:
            with open(output_file, 'w', encoding='utf-8') as f:
                f.write(simplified_text)

            print(f"转换完成! 输出文件: {output_file}")
            print(f"输出文字: {len(simplified_text)} 字符")
            return True

        except Exception as e:
            print(f"错误: 保存文件失败: {e}")
            return False


def main():
    """主函数"""
    parser = argparse.ArgumentParser(
        description="PDF 繁体转简体转换工具（交互式，使用百度 OCR）",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
    python pdf_ocr_convert.py document.pdf

交互式功能:
    - 自动识别 PDF 页数
    - 用户选择要转换的页数范围
    - 用户选择文字方向（横版/竖版）
    - 自动判断是否需要 OCR
    - 用户确认是否使用百度 OCR

注意:
    - 需要创建 /etc/baidu.toml 配置文件
    - 扫描版 PDF 处理时间较长，请耐心等待
    - 输出文件格式: 原文件名_pages_X-Y_horizontal/vertical_simplified.txt
    - 百度 OCR 有调用频率限制，请合理使用
        """
    )

    parser.add_argument('pdf_file', help='输入的 PDF 文件路径')

    args = parser.parse_args()

    # 创建转换器
    converter = PDFConverter()

    # 使用交互式转换
    success = converter.convert_pdf_interactive(args.pdf_file)

    if not success:
        sys.exit(1)


if __name__ == "__main__":
    main()
