import subprocess
import json
import re
import sys
import os

def get_ffmpeg_exe():
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()

def parse_ffmpeg_output(output):
    info = {}

    duration_match = re.search(r'Duration:\s(\d+):(\d+):(\d+\.\d+)', output)
    if duration_match:
        h, m, s = duration_match.groups()
        info['duration'] = float(h)*3600 + float(m)*60 + float(s)

    fps_match = re.search(r'(\d+(?:\.\d+)?)\s*fps', output)
    if fps_match:
        info['fps'] = float(fps_match.group(1))

    res_match = re.search(r'Video:.*?(\d{2,5})x(\d{2,5})', output)
    if res_match:
        info['width'] = int(res_match.group(1))
        info['height'] = int(res_match.group(2))

    bitrate_match = re.search(r'bitrate:\s*(\d+(?:\.\d+)?)\s*kb/s', output)
    if bitrate_match:
        info['bitrate'] = float(bitrate_match.group(1))

    codec_match = re.search(r'Video:\s(\w+)', output)
    if codec_match:
        info['codec'] = codec_match.group(1)

    return info

def run_vmaf(original, processed, ffmpeg_exe):
    cmd = [
        ffmpeg_exe,
        '-i', processed,
        '-i', original,
        '-lavfi', f'[0:v]scale=1920:1080[ref];[1:v]scale=1920:1080[main];[main][ref]libvmaf',
        '-f', 'null', '-'
    ]

    result = subprocess.run(cmd, capture_output=True, text=True)

    vmaf_match = re.search(r'VMAF score:\s([\d.]+)', result.stderr)
    return float(vmaf_match.group(1)) if vmaf_match else None

def check_video(video_path, name="Video"):
    ffmpeg_exe = get_ffmpeg_exe()

    print(f"\n{'='*50}")
    print(f"检测: {name}")
    print(f"文件: {video_path}")
    print(f"{'='*50}")

    info = parse_ffmpeg_output(subprocess.run(
        [ffmpeg_exe, '-i', video_path],
        capture_output=True, text=True
    ).stderr)

    if not info:
        print("无法读取视频信息")
        return None

    print(f"分辨率: {info.get('width', '?')}x{info.get('height', '?')}")
    print(f"帧率: {info.get('fps', '?')} fps")
    print(f"时长: {info.get('duration', 0):.2f} 秒")
    print(f"码率: {info.get('bitrate', '?')} kb/s")
    print(f"编码: {info.get('codec', '?')}")

    return info

def assess_quality(original, processed):
    ffmpeg_exe = get_ffmpeg_exe()

    print("\n" + "="*50)
    print("视频质量评估报告")
    print("="*50)

    info_orig = check_video(original, "原始视频")
    info_proc = check_video(processed, "处理后视频")

    print("\n" + "-"*50)
    print("质量检查结果")
    print("-"*50)

    results = []

    if info_orig and info_proc:
        fps_orig = info_orig.get('fps', 0)
        fps_proc = info_proc.get('fps', 0)

        if fps_proc >= 60:
            print(f"帧率检查: PASS ({fps_proc} fps >= 60)")
            results.append("PASS")
        else:
            print(f"帧率检查: FAIL ({fps_proc} fps < 60)")
            results.append("FAIL")

        res_orig = f"{info_orig.get('width', 0)}x{info_orig.get('height', 0)}"
        res_proc = f"{info_proc.get('width', 0)}x{info_proc.get('height', 0)}"

        if res_proc == res_orig:
            print(f"分辨率检查: PASS (保持原始分辨率)")
            results.append("PASS")
        else:
            print(f"分辨率检查: INFO (原始:{res_orig} -> 处理后:{res_proc})")
            results.append("INFO")

        bitrate_orig = info_orig.get('bitrate', 0)
        bitrate_proc = info_proc.get('bitrate', 0)

        if bitrate_orig > 0:
            bitrate_ratio = bitrate_proc / bitrate_orig
            if bitrate_ratio >= 0.5:
                print(f"码率检查: PASS (码率保持{bitrate_ratio*100:.1f}%)")
                results.append("PASS")
            else:
                print(f"码率检查: FAIL (码率下降到{bitrate_ratio*100:.1f}%)")
                results.append("FAIL")
        else:
            print(f"码率检查: INFO (原始码率未知)")
            results.append("INFO")

    print("\n计算VMAF分数中...")
    vmaf_score = run_vmaf(original, processed, ffmpeg_exe)

    if vmaf_score is not None:
        print(f"VMAF分数: {vmaf_score:.2f}/100")
        if vmaf_score > 90:
            print("质量评级: 优秀 (VMAF > 90)")
        elif vmaf_score > 70:
            print("质量评级: 良好 (70 < VMAF < 90)")
        else:
            print("质量评级: 较差 (VMAF < 70)")
    else:
        print("VMAF计算失败")

    print("\n" + "="*50)

if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("用法: python video_checker.py <原始视频> <处理后视频>")
        print("示例: python video_checker.py E:/video_test/original.mp4 E:/video_test/compressed.mp4")
        sys.exit(1)

    assess_quality(sys.argv[1], sys.argv[2])
