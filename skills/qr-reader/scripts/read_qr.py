#!/usr/bin/env python3
"""
二维码/条形码识别脚本
支持读取图片中的 QR Code、DataMatrix、Code128、Code39 等常见码型
"""

import argparse
import sys
from pathlib import Path

try:
    import cv2
    from _zbar import pyzbar
    from PIL import Image
except (ImportError, OSError) as e:
    print(f"错误：缺少依赖库 - {e}")
    print("请从 Skill 目录运行 scripts/setup.sh，并核对 ZBar 架构")
    sys.exit(1)


def read_qr_from_image(image_path: str) -> list:
    """
    从图片中读取所有二维码/条形码

    Args:
        image_path: 图片文件路径

    Returns:
        list: 识别到的码信息列表，每项包含 data 和 type
    """
    image_path = Path(image_path)

    if not image_path.exists():
        raise FileNotFoundError(f"图片不存在: {image_path}")

    # 读取图片
    image = cv2.imread(str(image_path))
    if image is None:
        raise ValueError(f"无法读取图片: {image_path}")

    # 转换为灰度图提高识别率
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

    # 尝试多种预处理方法提高识别率
    preprocessed = [
        gray,  # 原灰度
        cv2.GaussianBlur(gray, (5, 5), 0),  # 高斯模糊去噪
        cv2.threshold(gray, 127, 255, cv2.THRESH_BINARY)[1],  # 二值化
        cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
                              cv2.THRESH_BINARY, 11, 2),  # 自适应阈值
    ]

    results = []
    seen_data = set()

    for proc_img in preprocessed:
        barcodes = pyzbar.decode(proc_img)

        for barcode in barcodes:
            data = barcode.data.decode('utf-8')
            barcode_type = barcode.type

            # 去重
            if data not in seen_data:
                seen_data.add(data)
                results.append({
                    'data': data,
                    'type': barcode_type,
                    'rect': barcode.rect
                })

    return results


def main():
    parser = argparse.ArgumentParser(
        description='从图片中识别二维码/条形码',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python read_qr.py -i image.jpg
  python read_qr.py -i /path/to/photo.png --json
        """
    )
    parser.add_argument('-i', '--image', required=True,
                        help='输入图片路径')
    parser.add_argument('--json', action='store_true',
                        help='以 JSON 格式输出')

    args = parser.parse_args()

    try:
        results = read_qr_from_image(args.image)

        if not results:
            print("未识别到任何二维码或条形码")
            sys.exit(0)

        if args.json:
            import json
            print(json.dumps(results, ensure_ascii=False, indent=2))
        else:
            print(f"共识别到 {len(results)} 个码:\n")
            for i, item in enumerate(results, 1):
                print(f"[{i}] 类型: {item['type']}")
                print(f"    内容: {item['data']}")
                print()

    except FileNotFoundError as e:
        print(f"错误: {e}")
        sys.exit(1)
    except ValueError as e:
        print(f"错误: {e}")
        sys.exit(1)
    except Exception as e:
        print(f"识别失败: {e}")
        sys.exit(1)


if __name__ == '__main__':
    main()
