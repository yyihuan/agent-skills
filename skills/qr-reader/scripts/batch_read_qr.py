#!/usr/bin/env python3
"""
批量二维码/条形码识别脚本
支持处理多张图片，输出汇总结果
"""

import argparse
import json
import sys
from pathlib import Path
from typing import List, Dict

try:
    import cv2
    from _zbar import pyzbar
except (ImportError, OSError) as e:
    print(f"错误：缺少依赖库 - {e}")
    print("请从 Skill 目录运行 scripts/setup.sh，并核对 ZBar 架构")
    sys.exit(1)


def read_qr_from_image(image_path: Path) -> List[Dict]:
    """从单张图片中读取所有二维码/条形码"""
    image = cv2.imread(str(image_path))
    if image is None:
        return []

    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

    # 多种预处理方法
    preprocessed = [
        gray,
        cv2.GaussianBlur(gray, (5, 5), 0),
        cv2.threshold(gray, 127, 255, cv2.THRESH_BINARY)[1],
    ]

    results = []
    seen_data = set()

    for proc_img in preprocessed:
        barcodes = pyzbar.decode(proc_img)
        for barcode in barcodes:
            data = barcode.data.decode('utf-8')
            if data not in seen_data:
                seen_data.add(data)
                results.append({
                    'data': data,
                    'type': barcode.type
                })

    return results


def process_images(image_paths: List[Path], output_file: Path = None) -> Dict:
    """
    批量处理图片

    Args:
        image_paths: 图片路径列表
        output_file: 可选的输出 JSON 文件路径

    Returns:
        Dict: 汇总结果
    """
    all_results = {
        'total_images': len(image_paths),
        'successful': 0,
        'failed': 0,
        'total_codes': 0,
        'results': []
    }

    for img_path in image_paths:
        item = {
            'file': str(img_path),
            'filename': img_path.name,
            'codes': [],
            'error': None
        }

        try:
            codes = read_qr_from_image(img_path)
            item['codes'] = codes
            all_results['total_codes'] += len(codes)
            if codes:
                all_results['successful'] += 1
            else:
                all_results['failed'] += 1
        except Exception as e:
            item['error'] = str(e)
            all_results['failed'] += 1

        all_results['results'].append(item)

    # 保存到文件
    if output_file:
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(all_results, f, ensure_ascii=False, indent=2)
        print(f"结果已保存到: {output_file}")

    return all_results


def main():
    parser = argparse.ArgumentParser(
        description='批量识别图片中的二维码/条形码'
    )
    parser.add_argument('images', nargs='+', help='图片文件路径（支持多个）')
    parser.add_argument('-o', '--output', help='输出 JSON 文件路径')
    parser.add_argument('--summary', action='store_true',
                        help='仅显示汇总信息')

    args = parser.parse_args()

    image_paths = [Path(p) for p in args.images]

    # 验证文件存在
    for p in image_paths:
        if not p.exists():
            print(f"错误: 文件不存在 - {p}")
            sys.exit(1)

    results = process_images(image_paths, Path(args.output) if args.output else None)

    # 打印结果
    print(f"\n{'='*50}")
    print(f"处理完成!")
    print(f"  总图片数: {results['total_images']}")
    print(f"  识别成功: {results['successful']}")
    print(f"  识别失败: {results['failed']}")
    print(f"  总码数: {results['total_codes']}")
    print(f"{'='*50}\n")

    if not args.summary:
        for item in results['results']:
            print(f"📄 {item['filename']}")
            if item['error']:
                print(f"   ❌ 错误: {item['error']}")
            elif item['codes']:
                for code in item['codes']:
                    print(f"   ✅ [{code['type']}] {code['data']}")
            else:
                print(f"   ⚠️ 未识别到码")
            print()


if __name__ == '__main__':
    main()
