import streamlit as st
import subprocess
import re
import tempfile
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

def get_video_info(video_path):
    ffmpeg_exe = get_ffmpeg_exe()
    result = subprocess.run(
        [ffmpeg_exe, '-i', video_path],
        capture_output=True, text=True
    )
    return parse_ffmpeg_output(result.stderr)

def run_vmaf(original, processed):
    ffmpeg_exe = get_ffmpeg_exe()
    cmd = [
        ffmpeg_exe,
        '-i', processed,
        '-i', original,
        '-lavfi', '[0:v]scale=1920:1080[ref];[1:v]scale=1920:1080[main];[main][ref]libvmaf',
        '-f', 'null', '-'
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    vmaf_match = re.search(r'VMAF score:\s([\d.]+)', result.stderr)
    return float(vmaf_match.group(1)) if vmaf_match else None

st.set_page_config(page_title="视频质量评估工具", page_icon="🎬", layout="wide")

st.title("🎬 视频质量评估工具")
st.markdown("上传原始视频和处理后视频，自动检测质量指标并生成报告")

col1, col2 = st.columns(2)

with col1:
    st.subheader("📁 上传原始视频")
    original_file = st.file_uploader("选择原始视频文件", type=['mp4', 'avi', 'mov', 'mkv'], key="original")

with col2:
    st.subheader("📁 上传处理后视频")
    processed_file = st.file_uploader("选择处理后视频文件", type=['mp4', 'avi', 'mov', 'mkv'], key="processed")

if original_file and processed_file:
    with tempfile.NamedTemporaryFile(delete=False, suffix='.mp4') as tmp_orig:
        tmp_orig.write(original_file.read())
        orig_path = tmp_orig.name

    with tempfile.NamedTemporaryFile(delete=False, suffix='.mp4') as tmp_proc:
        tmp_proc.write(processed_file.read())
        proc_path = tmp_proc.name

    st.markdown("---")

    if st.button("🔍 开始检测", type="primary", use_container_width=True):
        with st.spinner("正在分析视频，请稍候..."):
            info_orig = get_video_info(orig_path)
            info_proc = get_video_info(proc_path)

            st.subheader("📊 视频信息对比")

            col1, col2 = st.columns(2)

            with col1:
                st.markdown("**原始视频**")
                st.write(f"分辨率: {info_orig.get('width', '?')}x{info_orig.get('height', '?')}")
                st.write(f"帧率: {info_orig.get('fps', '?')} fps")
                st.write(f"时长: {info_orig.get('duration', 0):.2f} 秒")
                st.write(f"码率: {info_orig.get('bitrate', '?')} kb/s")
                st.write(f"编码: {info_orig.get('codec', '?')}")

            with col2:
                st.write(f"**处理后视频**")
                st.write(f"分辨率: {info_proc.get('width', '?')}x{info_proc.get('height', '?')}")
                st.write(f"帧率: {info_proc.get('fps', '?')} fps")
                st.write(f"时长: {info_proc.get('duration', 0):.2f} 秒")
                st.write(f"码率: {info_proc.get('bitrate', '?')} kb/s")
                st.write(f"编码: {info_proc.get('codec', '?')}")

            st.markdown("---")
            st.subheader("✅ 质量检查结果")

            fps_proc = info_proc.get('fps', 0)
            if fps_proc >= 60:
                st.success(f"帧率检查: PASS ({fps_proc} fps >= 60)")
            else:
                st.error(f"帧率检查: FAIL ({fps_proc} fps < 60)")

            res_orig = f"{info_orig.get('width', 0)}x{info_orig.get('height', 0)}"
            res_proc = f"{info_proc.get('width', 0)}x{info_proc.get('height', 0)}"
            if res_proc == res_orig:
                st.success("分辨率检查: PASS (保持原始分辨率)")
            else:
                st.warning(f"分辨率检查: INFO (原始:{res_orig} -> 处理后:{res_proc})")

            bitrate_orig = info_orig.get('bitrate', 0)
            bitrate_proc = info_proc.get('bitrate', 0)
            if bitrate_orig > 0:
                bitrate_ratio = bitrate_proc / bitrate_orig
                if bitrate_ratio >= 0.5:
                    st.success(f"码率检查: PASS (码率保持{bitrate_ratio*100:.1f}%)")
                else:
                    st.error(f"码率检查: FAIL (码率下降到{bitrate_ratio*100:.1f}%)")

            st.markdown("---")
            st.subheader("📈 VMAF质量评分")

            with st.spinner("正在计算VMAF分数..."):
                vmaf_score = run_vmaf(orig_path, proc_path)

            if vmaf_score is not None:
                st.metric("VMAF分数", f"{vmaf_score:.2f}/100")

                if vmaf_score > 90:
                    st.success("质量评级: 优秀 (VMAF > 90)")
                elif vmaf_score > 70:
                    st.warning("质量评级: 良好 (70 < VMAF < 90)")
                else:
                    st.error("质量评级: 较差 (VMAF < 70)")
            else:
                st.error("VMAF计算失败")

    os.unlink(orig_path)
    os.unlink(proc_path)

st.markdown("---")
st.markdown("### 使用说明")
st.markdown("1. 上传原始视频和处理后视频")
st.markdown("2. 点击「开始检测」")
st.markdown("3. 查看检测结果和VMAF评分")
